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


# ------------------------------------------------------------------ phase 2
#
# The writer (§3, §5). Everything is computed in memory and verified
# before anything is written: the plan picks cut points only between
# entry blocks, the builder emits chunk blobs whose strip-and-concat is
# the original bytes exactly, and the merge reverses that arithmetic
# against the recorded `split_of` digest. Entry text is copied, never
# re-serialized (§4), so ids, keys, and sealed content hashes travel
# with the bytes.


class SplitError(Exception):
    """A refused split/merge; the message is the whole refusal."""


@dataclass
class EntrySpan:
    """One entry's location in a file's lines: [line, end) with the id and
    date the triggers count, and `force` set when a manual split marker
    sits directly above it (§2 markers)."""

    line: int
    end: int
    item_id: str = ""
    date: object = None
    force: bool = False
    # The entry's own opening fence when `line` was moved up to a manual
    # marker sharing that fence (entry_spans_md); -1 means `line` itself.
    # The entry's own region (`entry_region_texts`) starts here, so a
    # marker typed above an entry never counts as an edit OF that entry.
    entry_line: int = -1


@dataclass
class SplitPlan:
    spans: list[EntrySpan]
    cuts: list[int]  # entry indices that open chunks 2..N
    head_lines: int
    manifest_lines: int
    preamble_lines: int


@dataclass
class ChunkBlob:
    rel: str
    part: int
    text: str
    manifest_bytes: int
    preamble_bytes: int
    first_id: str
    last_id: str
    lines: int


def _is_yaml(rel: str) -> bool:
    return rel.endswith((".yaml", ".yml"))


def _entry_date(project: Project, raw: object):
    if not raw:
        return None
    try:
        return dates_mod.parse_date(raw, project.date_format)
    except (ValueError, TypeError):
        return None  # malformed dates are the build's to report


def _md_head_block(parsed: dict) -> bool:
    keys = {k for k in parsed if k != "__line__"}
    return keys in ({"defaults"}, {"section"})


def entry_spans_md(
    project: Project, st: textio.SourceText, markers_on: bool
) -> list[EntrySpan]:
    """Entry spans of a .md file: every front-matter block that builds an
    item (a head manifest, `defaults:`, `section:`, and honored
    `split: true` markers are not entries). An entry's region runs to the
    next block's opening fence -- so a marker line travels with the chunk
    above it -- and the last entry's region runs to EOF."""
    from .parse import (
        md_front_matter_blocks,
        split_manifest_block,
        split_marker_block,
    )

    lines = st.lines
    blocks, _errs, _dup, _warn = md_front_matter_blocks(lines)
    n = len(lines)
    entries: list[EntrySpan] = []
    force = False
    marker_open = marker_close = -1
    for index, (open_i, close_i, parsed) in enumerate(blocks):
        if index == 0 and split_manifest_block(parsed) is not None:
            continue
        if split_marker_block(parsed):
            if markers_on:
                force = True
                marker_open, marker_close = open_i, close_i
            continue
        if _md_head_block(parsed):
            force = False
            continue
        end = blocks[index + 1][0] if index + 1 < len(blocks) else n
        raw_id = parsed.get("id")
        start = open_i
        if force and marker_close == open_i:
            # The marker's closing fence doubles as this entry's opener
            # (`---` / `split: true` / `---` / `id: ...`): the cut must
            # land at the marker's OPENING fence, or the chunk above ends
            # on an unterminated `---` / `split: true` and the entry below
            # loses its opener. The marker then travels with the chunk it
            # opens -- still a pure redistribution of lines (§5).
            start = marker_open
        entries.append(
            EntrySpan(
                line=start,
                entry_line=open_i if start != open_i else -1,
                end=end,
                item_id=str(raw_id) if raw_id is not None else "",
                date=_entry_date(project, parsed.get("date")),
                force=force,
            )
        )
        force = False
    return entries


def entry_spans_yaml(
    project: Project, items: list[Item], lines: list[str], markers_on: bool
) -> list[EntrySpan]:
    """Entry spans of a .yaml list file: every item's entry block, from its
    `- id:` line to the next entry's (an entry carries its trailing
    comments with it). With markers on, a `- split: true` line forces a
    break on the entry below it (§2)."""
    nlines = len(lines)
    ordered = sorted(items, key=lambda it: it.source_line or 0)
    spans: list[EntrySpan] = []
    for i, item in enumerate(ordered):
        start = max((item.source_line or 1) - 1, 0)
        end = (
            max((ordered[i + 1].source_line or 1) - 1, 0)
            if i + 1 < len(ordered)
            else nlines
        )
        spans.append(
            EntrySpan(
                line=start,
                end=end,
                item_id=item.id,
                date=_entry_date(project, item.fields.get("date")),
            )
        )
    if markers_on:
        for index, line in enumerate(lines):
            if line.strip() == "- split: true":
                for span in spans:
                    if span.line > index:
                        span.force = True
                        break
    return spans


def _prospective_breach(
    triggers: SplitTriggers, entries: list[EntrySpan], lines: int
) -> bool:
    """Does this prospective chunk (entries, line count) exceed a trigger?
    -- the planning twin of `_trigger_breaches`."""
    if triggers.max_lines is not None and lines > triggers.max_lines:
        return True
    if triggers.max_entries is not None and len(entries) > triggers.max_entries:
        return True
    if triggers.date_span is not None:
        days = dates_mod.parse_span(triggers.date_span)
        dates = [e.date for e in entries if e.date is not None]
        if (
            days is not None
            and len(dates) > 1
            and (max(dates) - min(dates)).days > days
        ):
            return True
    if triggers.number_range is not None:
        by_prefix: dict[str, list[int]] = {}
        for entry in entries:
            split = ids_mod.split_id(entry.item_id) if entry.item_id else None
            if split is not None:
                by_prefix.setdefault(split[0], []).append(split[1])
        for numbers in by_prefix.values():
            if max(numbers) - min(numbers) + 1 > triggers.number_range:
                return True
    return False


def plan_cuts(
    triggers: SplitTriggers,
    spans: list[EntrySpan],
    *,
    head_lines: int,
    manifest_lines: int,
    preamble_lines: int,
) -> list[int]:
    """Entry indices that open chunks 2..N, greedy per the trigger union
    (§2: any trigger exceeded plans a break; the flags are a union too).
    `head_lines` is what chunk 1 carries before its first entry,
    `manifest_lines` the manifest region every chunk file gains,
    `preamble_lines` the copied head every list-file chunk 2..N carries.
    A forced entry (a manual marker directly above it) always cuts; an
    entry that exceeds a trigger on its own keeps its chunk -- check
    names it, §2's enforcement is report + command."""
    cuts: list[int] = []
    cur: list[EntrySpan] = []
    cur_lines = 0
    first = True
    for index, span in enumerate(spans):
        if cur:
            lines = (
                cur_lines
                + (span.end - span.line)
                + manifest_lines
                + (head_lines if first else preamble_lines)
            )
            if span.force or _prospective_breach(triggers, cur + [span], lines):
                cuts.append(index)
                cur = []
                cur_lines = 0
                first = False
        cur.append(span)
        cur_lines += span.end - span.line
    return cuts


def _manifest_text(
    base: str,
    part: int,
    of: int,
    digest: str,
    is_yaml: bool,
    ending: str,
    preamble_bytes: int | None,
) -> str:
    """The manifest region, self-measured: `manifest:` records the byte
    length of the region itself (§5). Build, measure, rebuild while the
    digit count moves; it settles in one pass."""

    def render(manifest_len: int) -> str:
        fields = [
            f"file: {base}",
            f"part: {part}",
            f"of: {of}",
            f"split_of: {digest}",
            f"manifest: {manifest_len}",
        ]
        if preamble_bytes is not None:
            fields.append(f"preamble: {preamble_bytes}")
        line = ", ".join(fields)
        if is_yaml:
            return f"# refdes-split: {{{line}}}{ending}"
        return f"---{ending}split: {{{line}}}{ending}---{ending}"

    text = render(0)
    for _ in range(4):
        measured = len(text.encode("utf-8"))
        rebuilt = render(measured)
        if rebuilt == text:
            break
        text = rebuilt
    return text


def plan_split(
    project: Project,
    logical_rel: str,
    text: str,
    triggers: SplitTriggers,
    markers_on: bool,
    yaml_items: list[Item] | None = None,
) -> SplitPlan | None:
    """Locate the entries and choose the cut points. `yaml_items` are the
    parsed items of this file (list files need them for entry lines); a
    .md file scans its own blocks."""
    st = textio.SourceText(text)
    is_yaml = _is_yaml(logical_rel)
    if is_yaml:
        if yaml_items is None:
            raise ValueError("plan_split needs the parsed items of a list file")
        spans = entry_spans_yaml(project, yaml_items, st.lines, markers_on)
    else:
        spans = entry_spans_md(project, st, markers_on)
    if not spans:
        return None
    head_lines = spans[0].line
    manifest_lines = 1 if is_yaml else 3
    preamble_lines = head_lines if is_yaml else 0
    cuts = plan_cuts(
        triggers,
        spans,
        head_lines=head_lines,
        manifest_lines=manifest_lines,
        preamble_lines=preamble_lines,
    )
    return SplitPlan(
        spans=spans,
        cuts=cuts,
        head_lines=head_lines,
        manifest_lines=manifest_lines,
        preamble_lines=preamble_lines,
    )


def build_chunks(
    logical_rel: str,
    original_text: str,
    plan: SplitPlan,
    digest: str,
) -> list[ChunkBlob]:
    """The chunk blobs in part order, chunk 1 first. Chunk 1 is the
    original text with the manifest inserted at its head -- every
    original byte below it untouched (§1). Chunks 2..N open with the
    manifest; list-file chunks 2..N also carry a verbatim copy of chunk
    1's preamble (§1). Cut points are entry-block starts; entry text is
    copied, never re-serialized (§4)."""
    pieces = original_text.splitlines(keepends=True)
    nlines = len(pieces)
    starts = [plan.spans[cut].line for cut in plan.cuts]
    bounds: list[tuple[int, int]] = []
    prev = 0
    for start in starts:
        bounds.append((prev, start))
        prev = start
    bounds.append((prev, nlines))
    count = len(bounds)
    is_yaml = _is_yaml(logical_rel)
    base = posixpath.basename(logical_rel)
    st = textio.SourceText(original_text)
    head = "".join(pieces[: plan.spans[0].line])
    head_bytes = len(head.encode("utf-8"))

    out: list[ChunkBlob] = []
    for k, (start_line, end_line) in enumerate(bounds, start=1):
        region = "".join(pieces[start_line:end_line])
        part_spans = [s for s in plan.spans if start_line <= s.line < end_line]
        ending = st.ending_at(max(start_line, 0))
        manifest = _manifest_text(
            base,
            k,
            count,
            digest,
            is_yaml,
            ending,
            head_bytes if (is_yaml and k > 1) else None,
        )
        blob_text = manifest + (head if (is_yaml and k > 1) else "") + region
        out.append(
            ChunkBlob(
                rel=chunk_path_for(logical_rel, k),
                part=k,
                text=blob_text,
                manifest_bytes=len(manifest.encode("utf-8")),
                preamble_bytes=head_bytes if (is_yaml and k > 1) else 0,
                first_id=part_spans[0].item_id if part_spans else "",
                last_id=part_spans[-1].item_id if part_spans else "",
                lines=len(textio.SourceText(blob_text)),
            )
        )
    return out


def strip_blob(blob: ChunkBlob) -> bytes:
    """A chunk's bytes minus the regions the tool inserted (§5's byte
    arithmetic)."""
    return blob.text.encode("utf-8")[blob.manifest_bytes + blob.preamble_bytes :]


def recut_preserving_membership(
    project: Project,
    logical_rel: str,
    text: str,
    part_by_id: dict[str, int],
    markers_on: bool,
    digest: str,
    yaml_items: list[Item] | None = None,
) -> list[ChunkBlob]:
    """Phase 3 (§4, §7.3): re-cut a NEW logical text into chunk blobs,
    assigning every entry to the chunk its id/key lived in (the editor's
    logical save carries `part_by_id` from the items on disk). A new entry
    inherits the part of the entry above it; a manual marker opens a chunk
    (§4's membership rules). Chunks are contiguous runs of the logical
    text (build_chunks cuts on entry starts), so an entry the author moved
    above entries of an earlier chunk folds into the chunk of the entry
    above it -- forward-clamped, never sent backwards across chunks.
    The caller threads `digest` (the split_of of the new logical bytes:
    §5's arithmetic stays true for what a save rewrote)."""
    st = textio.SourceText(text)
    is_yaml = _is_yaml(logical_rel)
    if is_yaml:
        if yaml_items is None:
            raise ValueError(
                "recut_preserving_membership needs the parsed items of a list file"
            )
        spans = entry_spans_yaml(project, yaml_items, st.lines, markers_on)
    else:
        spans = entry_spans_md(project, st, markers_on)
    if not spans:
        return []
    parts: list[int] = []
    cur = 1
    shift = 0  # chunks the author's typed markers opened above this entry
    for span in spans:
        if span.force and parts:
            # A manual marker opens a chunk (§4) -- and every entry below
            # it moves down one part with it, so the marker never folds
            # the rest of its old chunk into the next one.
            shift += 1
            cur += 1
        if span.item_id and span.item_id in part_by_id:
            cur = max(cur, part_by_id[span.item_id] + shift)
        parts.append(cur)
    cuts = [i for i in range(1, len(spans)) if parts[i] != parts[i - 1]]
    plan = SplitPlan(
        spans=spans,
        cuts=cuts,
        head_lines=spans[0].line,
        manifest_lines=1 if is_yaml else 3,
        preamble_lines=spans[0].line if is_yaml else 0,
    )
    return build_chunks(logical_rel, text, plan, digest)


def entry_region_texts(st: textio.SourceText, spans: list[EntrySpan]) -> dict[str, str]:
    """Each entry's verbatim region text keyed by id (untouched/touched
    detection for the logical save: an entry whose region text did not
    change was not touched, §4's per-entry sealed guard). Entries with no
    id are not keyed; a marker's region travels with the chunk above, as
    in `entry_spans_md`."""
    lines = st.lines
    return {
        span.item_id: "".join(
            lines[(span.entry_line if span.entry_line >= 0 else span.line) : span.end]
        )
        for span in spans
        if span.item_id
    }


def _strip_head(data: bytes, manifest_bytes: int, preamble_bytes: int, rel: str) -> bytes:
    span = manifest_bytes + preamble_bytes
    if span > len(data):
        raise SplitError(
            f"{rel} is shorter than the regions its manifest says the "
            f"tool inserted ({span} bytes) -- the file no longer matches "
            "its manifest"
        )
    marker = b"# refdes-split:" if _is_yaml(rel) else b"---"
    if not data[:manifest_bytes].startswith(marker):
        raise SplitError(
            f"{rel} does not open with the region its manifest describes "
            f"(expected {marker.decode()!r} at byte 0) -- the file no "
            "longer matches its manifest"
        )
    return data[span:]


def merge_chunks(project: Project, logical_rel: str) -> bytes:
    """The merge: strip each chunk's recorded spans, concatenate in part
    order, verify against the recorded `split_of:` -- all in memory,
    before anything is written (§5). Every refusal is a SplitError naming
    what disagrees: a hand-edited manifest lands here, never in a corrupt
    merge."""
    group = {
        rel: chunk
        for rel, chunk in project.split_chunks.items()
        if logical_file_of(project, rel) == logical_rel
    }
    if not group:
        raise SplitError(f"{logical_rel} is not a split file")
    by_part: dict[int, tuple[str, SplitChunk]] = {}
    for rel, chunk in group.items():
        if chunk.part in by_part:
            raise SplitError(
                f"two chunks of {logical_rel} declare part {chunk.part} "
                "-- the merge refuses to guess the order"
            )
        by_part[chunk.part] = (rel, chunk)
    want = max(chunk.of for chunk in group.values())
    missing = [
        chunk_path_for(logical_rel, part)
        for part in range(1, want + 1)
        if part not in by_part
    ]
    if missing:
        raise SplitError(
            f"split of {logical_rel} claims {want} parts; "
            f"{', '.join(missing)} missing -- 'refdes split --undo' "
            "merges only the complete set"
        )
    digests = {chunk.split_of for chunk in group.values()}
    if len(digests) > 1:
        raise SplitError(
            f"the chunks of {logical_rel} disagree on split_of -- restore "
            "a manifest from version control; the merge will not guess "
            "which is live"
        )
    digest = digests.pop()

    rel1, chunk1 = by_part[1]
    path1 = os.path.join(project.root, *rel1.split("/"))
    if not os.path.isfile(path1):
        raise SplitError(f"{rel1} (split part 1) is missing on disk")
    with open(path1, "rb") as fh:
        data1 = fh.read()
    stripped1 = _strip_head(data1, chunk1.manifest, 0, rel1)

    merged = bytearray(stripped1)
    for part in range(2, want + 1):
        rel, chunk = by_part[part]
        path = os.path.join(project.root, *rel.split("/"))
        if not os.path.isfile(path):
            raise SplitError(f"{rel} (split part {part}) is missing on disk")
        with open(path, "rb") as fh:
            data = fh.read()
        if chunk.preamble:
            copied = data[chunk.manifest : chunk.manifest + chunk.preamble]
            if copied != stripped1[: chunk.preamble]:
                raise SplitError(
                    f"{rel}'s preamble copy no longer matches chunk 1's "
                    "head byte for byte -- the merge's arithmetic needs "
                    "the verbatim copy §5 promises; restore it from "
                    "version control"
                )
        merged += _strip_head(data, chunk.manifest, chunk.preamble, rel)

    merged_bytes = bytes(merged)
    if split_of_bytes(merged_bytes) != digest:
        raise SplitError(
            f"the merge of {logical_rel} does not reproduce the recorded "
            f"split_of digest ({digest[:12]}...) -- the bytes the chunks "
            "carry are not the bytes the split recorded; restore a chunk "
            "from version control, finish the merge by hand, or re-split "
            "from what remains"
        )
    return merged_bytes


def item_fingerprint(item: Item) -> tuple:
    """Everything reparse equality cares about (§3's verification, §4's
    sealed-entry rule): type, fields, links, body -- the parts of
    `build._hash_payload` that a verbatim byte move preserves (and it has
    no file path, so chunks compare clean against the original). The body
    is normalized exactly as the hash normalizes it (build.py:2394):
    splitting a file hands its trailing newline to the last body of the
    chunk it lands in, a whitespace difference the hash -- the thing §4
    protects -- never sees."""
    return (
        item.type,
        tuple(sorted((k, repr(v)) for k, v in item.fields.items())),
        tuple(sorted((k, repr(v)) for k, v in item.links.items())),
        re.sub(r"\s+", " ", item.body).strip(),
    )


def staged_project(project: Project, files: dict[str, str]) -> tuple[Project, str]:
    """A throwaway project in a temp dir: the real config files and `files`
    (rel -> text) as its only item sources, parse-loaded. The verify
    ground for plan/apply (no build, no writes, no key minting); the
    caller removes the returned temp dir."""
    import shutil
    import tempfile

    from .parse import load_items
    from .schema import PROJECT_SETTINGS_NAME, SCHEMA_NAME, load_project

    tmp = tempfile.mkdtemp(prefix="refdes-split-")
    for name in (PROJECT_SETTINGS_NAME, SCHEMA_NAME):
        src = os.path.join(project.root, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(tmp, name))
    for rel, text in files.items():
        dest = os.path.join(tmp, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
    staged = load_project(config_path=os.path.join(tmp, PROJECT_SETTINGS_NAME))
    load_items(staged)
    return staged, tmp
