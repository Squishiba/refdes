"""The editor's logical-file view (docs/design/file-splitting.md §4, §7.3).

A split file is many chunk files on disk and one logical file in the
editor: the chunks' entry regions concatenated in manifest `part:` order
(the logical text -- every tool-inserted region stripped: the manifest
block and, for list files, the copied preamble), one source identity (the
logical path), and one revision.

The revision contract (§4), as shipped:

* `chunk_revisions(group)` maps every chunk's project-relative path to
  its content revision -- the same sha256-of-bytes spelling as
  `edit.file_revision` ("" for a chunk missing on disk).
* `logical_revision(revisions)` is sha256 over the sorted (path,
  revision) pairs -- the single value the item APIs hand the client in
  place of `file_revision` for split items.
* A save carries `expected_revisions: {path: revision}` covering every
  chunk; a mismatch on any chunk is that chunk's Conflict, naming the
  chunk -- never a merge.

The re-cut, verification and atomic multi-chunk replace live in
`serve/edit.py` (the one write path), on top of `split.py`'s engine; this
module is the read side it shares with the item APIs.
"""

from __future__ import annotations

import hashlib
import os

from .. import split as split_mod
from ..model import Project


class LogicalError(Exception):
    """A chunk that no longer matches the regions its manifest records;
    the message names the chunk."""


def split_group(project: Project, source_rel: str) -> list:
    """The chunks `(rel, SplitChunk)` of the logical file `source_rel`
    belongs to, in manifest part order (§4: part order, then path).
    Empty when the file is not part of a split -- the caller then keeps
    the plain per-file contract, byte for byte."""
    rel = (source_rel or "").replace("\\", "/")
    if not rel:
        return []
    logical = split_mod.logical_file_of(project, rel)
    group = [
        (chunk_rel, chunk)
        for chunk_rel, chunk in project.split_chunks.items()
        if split_mod.logical_file_of(project, chunk_rel) == logical
    ]
    return sorted(group, key=lambda m: (m[1].part, m[0]))


def logical_rel_of(project: Project, source_rel: str) -> str:
    """The logical (chunk-1) path a source file belongs to."""
    return split_mod.logical_file_of(project, (source_rel or "").replace("\\", "/"))


def chunk_revisions(project: Project, group: list) -> dict[str, str]:
    """Every chunk's content revision -- sha256 of its bytes, "" when
    missing (the `file_revision` spelling, so a client can compare a
    revision it read from any of the three sources)."""
    return {
        rel: _revision(os.path.join(project.root, *rel.split("/")))
        for rel, _chunk in group
    }


def _revision(path: str) -> str:
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    except OSError:
        return ""


def logical_revision(revisions: dict[str, str]) -> str:
    """The logical file's single revision: sha256 over the sorted
    (path, revision) pairs (§4). One string pins the whole chunk set:
    any chunk a writer moved moves this value too, and the save names
    the chunk it moved."""
    payload = "\n".join(f"{rel}\t{revisions[rel]}" for rel in sorted(revisions))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def read_chunk_texts(project: Project, group: list) -> tuple[dict[str, str], dict[str, bytes]]:
    """(rel -> logical region text, rel -> raw bytes) for the group, each
    chunk minus the regions its manifest records (§5's byte arithmetic --
    the same strip `split.merge_chunks` runs). The decode is strict:
    binary garbage in a chunk is a refusal, never a silent loss. Raises
    `LogicalError` naming the chunk whose bytes no longer fit its
    recorded regions."""
    texts: dict[str, str] = {}
    raws: dict[str, bytes] = {}
    for rel, chunk in group:
        path = os.path.join(project.root, *rel.split("/"))
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError as exc:
            raise LogicalError(f"{rel} could not be read: {exc}") from exc
        try:
            stripped = split_mod._strip_head(data, chunk.manifest, chunk.preamble, rel)
        except split_mod.SplitError as exc:
            raise LogicalError(str(exc)) from exc
        try:
            texts[rel] = stripped.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise LogicalError(f"{rel} is not UTF-8 text") from exc
        raws[rel] = data
    return texts, raws


def logical_text_of(texts: dict[str, str], group: list) -> str:
    """The logical text: the chunks' regions concatenated in part order
    (§4) -- exactly the pre-split file, manifests and preamble copies
    invisible."""
    return "".join(texts[rel] for rel, _chunk in group)
