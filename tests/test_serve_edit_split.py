"""Phase 3 of file splitting (docs/design/file-splitting.md §4, §7.3): the
editor's logical-file save. One logical file = one textarea; the save
carries `expected_revisions` for EVERY chunk, a moved chunk is that chunk's
Conflict (never a merge), the new logical text is re-cut at entry
boundaries preserving chunk membership, all chunks land as one journaled
unit, and a sealed entry's span is refused per entry.

Byte fixtures go through `write_bytes`/`read_bytes` so the line endings are
the fixture's own (tests/test_crossplatform_lint.py R1).
"""

from __future__ import annotations

import pytest
from conftest import write_project_config
from helpers import _build_at

from refdes import build as build_mod
from refdes import editor_journal
from refdes import keys as keys_mod
from refdes.cli import main
from refdes.patcher import SetField
from refdes.serve import edit as edit_mod
from refdes.serve import logical as logical_mod
from refdes.serve.edit import (
    Applied,
    Conflict,
    EditRequest,
    Refused,
    SetLogicalText,
)

CONFIG = """\
site: {title: "Split edit", out: _site}
id: {width: 3}
types:
  log:
    prefix: LOG
    append_only: true
    fields:
      summary: { type: text }
  note:
    prefix: NOTE
    fields:
      summary: { type: text }
split:
  files:
    items/notes.md:
      markers: true
"""


def md_entries(count, prefix="NOTE", typ="note", start=1):
    return "".join(
        f"---\nid: {prefix}{n:03d}\nkey: {keys_mod.mint()}\n"
        f"type: {typ}\nsummary: entry {n}\n---\nbody {n}\n"
        for n in range(start, start + count)
    )


def yaml_entries(count):
    return "# head comment\ndefaults: { type: note, prefix: NOTE }\nitems:\n" + "".join(
        f"  - id: NOTE-{n:03d}\n    key: {keys_mod.mint()}\n    summary: entry {n}\n"
        for n in range(1, count + 1)
    )


def split(root, rel, entries=2):
    assert main(
        ["-c", str(root / "refdes-project.yaml"), "split", f"items/{rel}", "--by", f"entries={entries}"]
    ) == 0


def tree(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted((root / "items").rglob("*"))
        if p.is_file()
    }


@pytest.fixture
def md_root(tmp_path):
    write_project_config(tmp_path, CONFIG)
    (tmp_path / "items").mkdir()
    original = md_entries(5).encode("utf-8")
    (tmp_path / "items" / "notes.md").write_bytes(original)
    split(tmp_path, "notes.md")
    return tmp_path


def state(root, ref="NOTE001"):
    project = _build_at(root)
    item = next(it for it in project.local_items if it.id == ref)
    group = logical_mod.split_group(project, item.source_file)
    texts, _ = logical_mod.read_chunk_texts(project, group)
    revisions = logical_mod.chunk_revisions(project, group)
    return logical_mod.logical_text_of(texts, group), revisions


def save(root, text, revisions, ref="NOTE001"):
    return edit_mod.apply_edit(
        str(root),
        EditRequest(
            "local",
            ref,
            SetLogicalText(text),
            logical_mod.logical_revision(revisions),
            expected_revisions=dict(revisions),
        ),
    )


def merged(root, rel):
    assert main(["-c", str(root / "refdes-project.yaml"), "merge", f"items/{rel}"]) == 0
    return (root / "items" / rel).read_bytes()


# ------------------------------------------------------------------ revisions


def test_logical_revision_is_sha_over_sorted_pairs():
    import hashlib

    revs = {"items/b.md": "2", "items/a.md": "1"}
    want = hashlib.sha256(b"items/a.md\t1\nitems/b.md\t2").hexdigest()
    assert logical_mod.logical_revision(revs) == want


def test_edit_state_hands_out_logical_view(md_root):
    from types import SimpleNamespace

    from refdes.serve.api import edit_state

    project = _build_at(md_root)
    item = next(it for it in project.local_items if it.id == "NOTE003")
    app = SimpleNamespace(state=SimpleNamespace(snapshot=SimpleNamespace(hashes={})))
    st = edit_state(app, project, item)
    chunks = st["split"]["chunks"]
    assert [c["path"] for c in chunks] == ["items/notes.md", "items/notes.02.md", "items/notes.03.md"]
    assert [c["start_line"] for c in chunks] == [0, 14, 28]
    revs = {c["path"]: c["revision"] for c in chunks}
    assert st["logical_revision"] == logical_mod.logical_revision(revs)
    assert st["file_revision"] == st["logical_revision"]
    assert "split:" not in st["split"]["logical_text"]
    assert st["split"]["logical_text"].count("\n---\nbody") == 5


# ---------------------------------------------------------------- happy saves


def test_save_lands_all_chunks_and_stays_reversible(md_root):
    text, revs = state(md_root)
    new = text.replace("body 1\n", "body one\n").replace("body 5\n", "body five\n")
    result = save(md_root, new, revs)
    assert isinstance(result, Applied), result.message
    assert set(result.chunk_revisions) == set(revs)
    assert result.revision == logical_mod.logical_revision(result.chunk_revisions)
    assert b"body one" in (md_root / "items" / "notes.md").read_bytes()
    assert b"body five" in (md_root / "items" / "notes.03.md").read_bytes()
    assert not editor_journal.pending(str(md_root))
    # §5 survives the save: the merge reproduces the saved logical text.
    assert merged(md_root, "notes.md") == new.encode("utf-8")


def test_membership_preserved_new_entry_inherits_part_above(md_root):
    text, revs = state(md_root)
    extra = f"---\nid: NOTE009\nkey: {keys_mod.mint()}\ntype: note\nsummary: new\n---\nnew body\n"
    marker = "---\nid: NOTE004\n"
    assert marker in text
    new = text.replace(marker, extra + marker)  # NOTE009 lands right after NOTE003
    result = save(md_root, new, revs)
    assert isinstance(result, Applied), result.message
    chunk2 = (md_root / "items" / "notes.02.md").read_text("utf-8")
    assert "NOTE003" in chunk2 and "NOTE009" in chunk2 and "NOTE004" in chunk2
    assert "NOTE009" not in (md_root / "items" / "notes.03.md").read_text("utf-8")


def test_patch_op_on_split_item_lands_in_its_chunk(md_root):
    _text, revs = state(md_root)
    result = edit_mod.apply_edit(
        str(md_root),
        EditRequest(
            "local",
            "NOTE005",
            SetField("summary", "renamed"),
            logical_mod.logical_revision(revs),
            expected_revisions=dict(revs),
        ),
    )
    assert isinstance(result, Applied), result.message
    assert b"summary: renamed" in (md_root / "items" / "notes.03.md").read_bytes()
    assert b"summary: renamed" not in (md_root / "items" / "notes.md").read_bytes()


def test_manual_marker_opens_a_new_chunk_file(md_root):
    text, revs = state(md_root)
    # The double-duty spelling: the marker's closing fence opens NOTE004.
    new = text.replace("---\nid: NOTE004\n", "---\nsplit: true\n---\nid: NOTE004\n")
    assert new != text
    result = save(md_root, new, revs)
    assert isinstance(result, Applied), result.message
    items = md_root / "items"
    assert "NOTE003" in (items / "notes.02.md").read_text("utf-8")
    chunk3 = (items / "notes.03.md").read_text("utf-8")
    assert "NOTE004" in chunk3 and "split: true" in chunk3
    assert "NOTE005" in (items / "notes.04.md").read_text("utf-8")
    assert merged(md_root, "notes.md") == new.encode("utf-8")


def test_emptied_tail_chunk_is_removed(md_root):
    text, revs = state(md_root)
    cut = text.index("---\nid: NOTE005\n")
    new = text[:cut]
    result = save(md_root, new, revs)
    assert isinstance(result, Applied), result.message
    assert not (md_root / "items" / "notes.03.md").exists()
    assert set(result.chunk_revisions) == {"items/notes.md", "items/notes.02.md"}
    assert merged(md_root, "notes.md") == new.encode("utf-8")


# ---------------------------------------------------------------- refusals


def test_stale_chunk_is_its_own_conflict_and_nothing_lands(md_root):
    text, revs = state(md_root)
    chunk3 = md_root / "items" / "notes.03.md"
    chunk3.write_bytes(chunk3.read_bytes() + b"tail edit\n")
    before = tree(md_root)
    result = save(md_root, text.replace("body 1\n", "body one\n"), revs)
    assert isinstance(result, Conflict), result.message
    assert result.path.replace("\\", "/").endswith("items/notes.03.md")
    assert result.diff
    assert tree(md_root) == before
    assert not editor_journal.pending(str(md_root))


def test_expected_revisions_must_cover_every_chunk(md_root):
    text, revs = state(md_root)
    partial = {k: v for k, v in revs.items() if not k.endswith("notes.02.md")}
    before = tree(md_root)
    result = save(md_root, text.replace("body 1\n", "body one\n"), partial)
    assert isinstance(result, Conflict)
    assert result.path.replace("\\", "/").endswith("items/notes.02.md")
    assert tree(md_root) == before


def test_missing_map_is_refused(md_root):
    text, revs = state(md_root)
    before = tree(md_root)
    result = edit_mod.apply_edit(
        str(md_root),
        EditRequest("local", "NOTE001", SetLogicalText(text), logical_mod.logical_revision(revs)),
    )
    assert isinstance(result, Refused)
    assert "expected_revisions" in result.message
    assert tree(md_root) == before


def test_mid_write_failure_rolls_back_every_chunk(md_root, monkeypatch):
    text, revs = state(md_root)
    before = tree(md_root)
    real = edit_mod._atomic_replace
    calls = []

    def flaky(path, payload, expected=None):
        calls.append(path)
        if path.replace("\\", "/").endswith("items/notes.md"):  # chunk 1 lands last
            return "simulated disk failure"
        return real(path, payload, expected)

    monkeypatch.setattr(edit_mod, "_atomic_replace", flaky)
    new = text.replace("body", "BODY")  # every chunk changes
    result = save(md_root, new, revs)
    assert isinstance(result, Refused), result.message
    assert "simulated disk failure" in result.message
    assert len(calls) == 3
    assert tree(md_root) == before
    assert not editor_journal.pending(str(md_root))


def test_sealed_entry_span_is_refused(tmp_path):
    write_project_config(tmp_path, CONFIG)
    (tmp_path / "items").mkdir()
    (tmp_path / "items" / "log.md").write_bytes(md_entries(4, "LOG", "log").encode("utf-8"))
    split(tmp_path, "log.md")
    build_mod.build(_build_at(tmp_path), seal_write=True)
    assert list((tmp_path / ".refdes").glob("log-seal*.yaml"))
    text, revs = state(tmp_path, "LOG001")
    before = tree(tmp_path)
    result = save(tmp_path, text.replace("body 3\n", "body three\n"), revs, ref="LOG001")
    assert isinstance(result, Refused), result.message
    assert "sealed" in result.message and "LOG003" in result.message
    assert tree(tmp_path) == before


def test_non_split_file_refuses_logical_op(tmp_path):
    write_project_config(tmp_path, CONFIG)
    (tmp_path / "items").mkdir()
    path = tmp_path / "items" / "plain.md"
    path.write_bytes(md_entries(2).encode("utf-8"))
    result = edit_mod.apply_edit(
        str(tmp_path),
        EditRequest("local", "NOTE001", SetLogicalText("x"), edit_mod.file_revision(str(path))),
    )
    assert isinstance(result, Refused)
    assert "not a split file" in result.message


# ------------------------------------------------------------------- yaml


def test_yaml_split_save_is_byte_reversible(tmp_path):
    write_project_config(tmp_path, CONFIG)
    (tmp_path / "items").mkdir()
    (tmp_path / "items" / "notes.yaml").write_bytes(yaml_entries(5).encode("utf-8"))
    split(tmp_path, "notes.yaml")
    text, revs = state(tmp_path, "NOTE-001")
    assert text.startswith("# head comment\n")
    assert text.count("defaults:") == 1  # the preamble copies are invisible
    new = text.replace("summary: entry 4\n", "summary: four\n")
    result = save(tmp_path, new, revs, ref="NOTE-001")
    assert isinstance(result, Applied), result.message
    chunk = next(
        p for p in (tmp_path / "items").glob("notes*.yaml") if b"summary: four" in p.read_bytes()
    )
    assert chunk.name != "notes.yaml"
    assert merged(tmp_path, "notes.yaml") == new.encode("utf-8")


def test_crlf_md_split_save_keeps_crlf(tmp_path):
    write_project_config(tmp_path, CONFIG)
    (tmp_path / "items").mkdir()
    (tmp_path / "items" / "notes.md").write_bytes(md_entries(4).replace("\n", "\r\n").encode("utf-8"))
    split(tmp_path, "notes.md")
    text, revs = state(tmp_path)
    new = text.replace("body 4\r\n", "body four\r\n")
    result = save(tmp_path, new, revs)
    assert isinstance(result, Applied), result.message
    assert merged(tmp_path, "notes.md") == new.encode("utf-8")


def test_marker_typed_above_a_sealed_entry_is_not_an_edit_of_it(tmp_path):
    write_project_config(tmp_path, CONFIG.replace("items/notes.md", "items/log.md"))
    (tmp_path / "items").mkdir()
    (tmp_path / "items" / "log.md").write_bytes(md_entries(4, "LOG", "log").encode("utf-8"))
    split(tmp_path, "log.md")
    build_mod.build(_build_at(tmp_path), seal_write=True)
    text, revs = state(tmp_path, "LOG001")
    new = text.replace("---\nid: LOG002\n", "---\nsplit: true\n---\nid: LOG002\n")
    assert new != text
    result = save(tmp_path, new, revs, ref="LOG001")
    assert isinstance(result, Applied), result.message
    assert "LOG002" in (tmp_path / "items" / "log.02.md").read_text("utf-8")


def test_cli_split_honours_a_double_duty_marker(tmp_path):
    """Phase 2's engine, fixed alongside phase 3: a marker whose closing
    fence is the next entry's opener used to be refused by the verify step
    (the chunk above ended on an unterminated `---`/`split: true`)."""
    write_project_config(tmp_path, CONFIG)
    (tmp_path / "items").mkdir()
    body = md_entries(2) + "---\nsplit: true\n" + md_entries(2, start=3)
    (tmp_path / "items" / "notes.md").write_bytes(body.encode("utf-8"))
    assert main(["-c", str(tmp_path / "refdes-project.yaml"), "split", "items/notes.md", "--at-markers"]) == 0
    assert "NOTE003" in (tmp_path / "items" / "notes.02.md").read_text("utf-8")
    assert merged(tmp_path, "notes.md") == body.encode("utf-8")


# ------------------------------------------------------------------- http


def test_http_logical_save_round_trip(md_root):
    from serve_support import Client

    from refdes.serve.server import EditorApp

    app = EditorApp(str(md_root / "refdes-project.yaml"), poll_interval=60)
    app.start()
    try:
        client = Client(app)
        status, item = client.api_get("/api/item/NOTE003")
        assert status == 200
        split_view = item["edit"]["split"]
        revs = {c["path"]: c["revision"] for c in split_view["chunks"]}
        text = split_view["logical_text"]

        status, bad = client.api_post(
            "/api/item/NOTE003/edit",
            {"op": "set_logical_text", "text": text, "expected_revision": "x",
             "expected_revisions": ["not", "a", "map"]},
        )
        assert status == 400 and "expected_revisions" in bad["error"]

        status, body = client.api_post(
            "/api/item/NOTE003/edit",
            {"op": "set_logical_text", "text": text.replace("body 3\n", "body three\n"),
             "expected_revision": item["edit"]["logical_revision"],
             "expected_revisions": revs},
        )
        assert status == 200, body
        assert set(body["chunk_revisions"]) == set(revs)
        assert body["revision"] == logical_mod.logical_revision(body["chunk_revisions"])

        # The same (now stale) map again. Every chunk moved (each manifest
        # records the new split_of), so the conflict names a moved chunk --
        # never a merge.
        status, body = client.api_post(
            "/api/item/NOTE003/edit",
            {"op": "set_logical_text", "text": text, "expected_revision": "x",
             "expected_revisions": revs},
        )
        assert status == 409
        assert body["path"] in revs and body["diff"]
    finally:
        app.stop()
