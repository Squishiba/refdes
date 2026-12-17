"""The file-splitting engine (docs/design/file-splitting.md).

A *logical file* is an ordered set of chunk files plus the manifest each
chunk carries in its own front matter (Markdown) or tool-comment line
(YAML list files) -- §1. The parser recognizes the manifest
(`parse.split_manifest_block`, `parse.split_manifest_comment`) and
registers every chunk on `Project.split_chunks`; the `split:` settings
block (`model.SplitSettings`) carries the per-type defaults and per-file
overrides that decide *when* a file wants splitting (§2).

This module is the engine:

* `check_project` (phase 1, read-only): the `refdes check` half -- an
  over-limit warning for every file past one of its configured triggers
  (max_lines / max_entries / date_span / number_range), permanently a
  plain warning and never a gate (§7.2), and the manifest cross-check:
  a missing/duplicate `part:` or a chunk missing its `split_of:` digest
  is an error, an `of:` count that disagrees with the chunks on disk is
  the warn-only cross-check §1 says it is.
* `plan` / `apply` (phase 2): the `refdes split` writer -- plan cut
  points, verify the whole result in memory (reparse equality, sealed
  hashes, the `split_of` digest), then write atomically; `--undo` is
  the merge, pure byte arithmetic over the spans the manifests record
  (§5), verified against the recorded digest before anything is
  written.

Entry text is *copied, never re-serialized* (§4): split points land
only between entry blocks, so a sealed entry's bytes -- and therefore
its content hash, `build._hash_payload` (build.py:2318-2396, type/fields/
links/body, no file path) -- cannot move. The post-write verification
re-hashes every item and refuses on any move.
"""

from __future__ import annotations

import hashlib
import os
import posixpath
import re
from dataclasses import dataclass, field

from . import dates as dates_mod
from . import ids as ids_mod
from . import textio
from .model import Item, Project, SplitChunk, SplitTriggers

# The chunk-file name pattern: the chunk-1 basename with `.NN` spliced in
# before the extension (`logs.md` -> `logs.02.md`, §1). Two-digit zero-padded,
# which is also the sort order.
_CHUNK_SUFFIX_RE = re.compile(r"\.(0[1-9]|[1-9]\d{1,})\Z")


def chunk_path_for(logical_rel: str, part: int) -> str:
    """Chunk `part`'s project-relative path for a logical file's chunk-1 path.
    Part 1 *is* the logical file."""
    if part <= 1:
        return logical_rel
    base, ext = posixpath.splitext(logical_rel)
    return f"{base}.{part:02d}{ext}"


def logical_of(chunk_rel: str) -> str | None:
    """The chunk-1 path a `.NN` chunk path belongs to (pure naming, no
    manifest reading), or None when the name is not chunk-shaped."""
    stem, ext = posixpath.splitext(chunk_rel)
    match = _CHUNK_SUFFIX_RE.search(stem)
    if match is None:
        return None
    return f"{stem[: match.start()]}{ext}"


def logical_file_of(project: Project, rel: str) -> str:
    """The logical (chunk-1) path a file belongs to: its manifest's
    `file:` resolved against its own directory (§1) when it is a chunk,
    itself otherwise."""
    chunk = project.split_chunks.get(rel)
    if chunk is None:
        return rel
    return posixpath.join(posixpath.dirname(rel), chunk.file)


def split_of_bytes(data: bytes) -> str:
    """The `split_of:` digest of a pre-split file's bytes (§5)."""
    return hashlib.sha256(data).hexdigest()


# ------------------------------------------------------------------ triggers
#
# What one chunk "contains" is uniform over the two serializations: a
# `ChunkEntry` carries the display id (`ids.split_id` for number_range)
# and the entry's date (date_span, §2), and one chunk is a line count
# (max_lines) and an entry count (max_entries). The md and yaml front
# ends build the same shape from their own scans.


@dataclass
class ChunkEntry:
    item_id: str = ""
    date: object = None  # datetime.date or None (undated entries travel along, §2)


@dataclass
class ChunkView:
    """One chunk's counted facts for trigger evaluation: path, its line
    count, and its entries in file order."""

    rel: str
    lines: int
    entries: list[ChunkEntry] = field(default_factory=list)


def _trigger_breaches(
    triggers: SplitTriggers, view: ChunkView
) -> list[str]:
    """Every trigger this chunk exceeds, as one clause each (empty = fine)."""
    breaches: list[str] = []
    if triggers.max_lines is not None and view.lines > triggers.max_lines:
        breaches.append(
            f"{view.lines} lines over max_lines {triggers.max_lines}"
        )
    if triggers.max_entries is not None and len(view.entries) > triggers.max_entries:
        breaches.append(
            f"{len(view.entries)} entries over max_entries {triggers.max_entries}"
        )
    if triggers.date_span is not None:
        days = dates_mod.parse_span(triggers.date_span)
        dates = [e.date for e in view.entries if e.date is not None]
        if days is not None and len(dates) > 1:
            span = (max(dates) - min(dates)).days
            if span > days:
                breaches.append(
                    f"date span {span}d over date_span {triggers.date_span}"
                )
    if triggers.number_range is not None:
        by_prefix: dict[str, list[int]] = {}
        for entry in view.entries:
            split = ids_mod.split_id(entry.item_id) if entry.item_id else None
            if split is not None:
                by_prefix.setdefault(split[0], []).append(split[1])
        for prefix, numbers in sorted(by_prefix.items()):
            width = max(numbers) - min(numbers) + 1
            if width > triggers.number_range:
                breaches.append(
                    f"{prefix} id range {width} over number_range "
                    f"{triggers.number_range}"
                )
    return breaches


def _chunk_views(project: Project, items: list[Item]) -> list[ChunkView]:
    """Chunk views for one logical file's items, ordered by manifest part
    (§4: part order, then file order within a chunk)."""
    by_rel: dict[str, list[Item]] = {}
    for item in items:
        by_rel.setdefault(item.source_file, []).append(item)
    views: list[ChunkView] = []
    for rel in sorted(
        by_rel,
        key=lambda r: (
            project.split_chunks[r].part if r in project.split_chunks else 1,
            r,
        ),
    ):
        path = os.path.join(project.root, rel)
        lines = len(textio.SourceText.of(path)) if os.path.isfile(path) else 0
        entries = []
        for item in by_rel[rel]:
            raw_date = item.fields.get("date")
            the_date = None
            if raw_date:
                try:
                    the_date = dates_mod.parse_date(
                        raw_date, project.date_format
                    )
                except (ValueError, TypeError):
                    the_date = None  # malformed dates are build's to report
            entries.append(ChunkEntry(item_id=item.id, date=the_date))
        views.append(ChunkView(rel=rel, lines=lines, entries=entries))
    return views


def check_project(project: Project) -> None:
    """The `refdes check` split section (§2 enforcement, §6 phase 1):
    over-limit warnings and manifest cross-checks. Diagnostics land on
    the project like every other check finding -- never a release gate
    (§7.2)."""
    check_manifests(project)
    if not (project.split.by_default or project.split.files):
        return

    # Group this project's items by logical file; a file's effective
    # triggers come from `files.<path>` over `by_default.<type>` over the
    # no-splitting default (§2's precedence).
    groups: dict[str, list[Item]] = {}
    for item in project.local_items:
        if not item.source_file:
            continue  # an import, not a file on disk
        groups.setdefault(logical_file_of(project, item.source_file), []).append(item)

    # Configured files with no (parsed) items still get the line-based
    # warning: a configured path is a statement of intent about that file.
    for rel in project.split.files:
        groups.setdefault(rel, [])

    for logical_rel in sorted(groups):
        items = groups[logical_rel]
        types = {item.type for item in items}
        triggers = project.split.triggers_for(logical_rel, types)
        if not triggers.active():
            continue
        views = _chunk_views(project, items)
        if not views:
            continue
        hint = (
            f"run 'refdes split {logical_rel}'"
            if len(views) == 1
            else f"run 'refdes split {logical_rel}' to re-cut the split"
        )
        for view in views:
            for breach in _trigger_breaches(triggers, view):
                project.warn(
                    f"{view.rel} is over its split limit: {breach} -- {hint}",
                    file=view.rel,
                    line=1,
                )


def check_manifests(project: Project) -> None:
    """The manifest cross-check (§6 phase 1): what the chunks' own
    manifests claim against what is on disk.

    * every chunk of one split must carry the same `split_of:` digest --
      a divergence is a hand-edited manifest, and it is what the merge
      would refuse to write over (§5): reported as an error.
    * parts must cover 1..of with no gap and no duplicate: a missing
      chunk is an error (§3's git story: `of:` is what tells `check` a
      chunk was renamed or deleted behind the tool's back).
    * `of:` disagreeing with the chunk count is the warn-only cross-check
      §1 names it.
    """
    groups: dict[str, list[tuple[str, SplitChunk]]] = {}
    for rel, chunk in project.split_chunks.items():
        groups.setdefault(
            posixpath.join(posixpath.dirname(rel), chunk.file), []
        ).append((rel, chunk))

    for logical_rel in sorted(groups):
        members = sorted(groups[logical_rel], key=lambda m: (m[1].part, m[0]))
        digests = {chunk.split_of for _, chunk in members}
        if len(digests) > 1:
            project.error(
                f"the chunks of {logical_rel} disagree on split_of: "
                f"({', '.join(sorted(digests))}) -- a manifest was edited "
                "by hand; 'refdes split --undo' verifies against it and "
                "will refuse while it disagrees",
                file=logical_rel,
                line=1,
            )
        of_values = {chunk.of for _, chunk in members}
        parts = [chunk.part for _, chunk in members]
        if len(parts) != len(set(parts)):
            seen = set()
            for rel, chunk in members:
                if chunk.part in seen:
                    project.error(
                        f"{rel} declares split part {chunk.part} of "
                        f"{logical_rel}, which another chunk already "
                        "claims",
                        file=rel,
                        line=1,
                    )
                seen.add(chunk.part)
        claimed = of_values or {len(parts)}
        if len(claimed) > 1:
            project.warn(
                f"the chunks of {logical_rel} disagree on of: "
                f"({', '.join(str(n) for n in sorted(claimed))}) -- the "
                "cross-check is warn-only; re-running 'refdes split' "
                "rewrites it",
                file=logical_rel,
                line=1,
            )
        want = max(claimed)
        have = set(parts)
        for part in range(1, want + 1):
            if part not in have:
                project.error(
                    f"split of {logical_rel} claims {want} parts; "
                    f"{chunk_path_for(logical_rel, part)} is missing -- "
                    "restore it, finish the merge by hand, or re-split "
                    "from the chunks that remain",
                    file=logical_rel,
                    line=1,
                )
