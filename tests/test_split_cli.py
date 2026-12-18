"""Phase 2 of file splitting (docs/design/file-splitting.md §3, §5): the
`refdes split` / `refdes merge` commands -- plan, verify in memory, write
nothing until every file is proven; the merge is pure byte arithmetic
refused on any digest disagreement.

Byte-level fixtures are written with `write_bytes` (read back with
`read_bytes`) so the fixture's line endings are the fixture's own
(tests/test_crossplatform_lint.py R1), and the round-trip assertions
compare bytes, not text.
"""

from __future__ import annotations

import re

import pytest
from conftest import write_project_config

from refdes import keys as keys_mod
from refdes.cli import main

CONFIG = """\
site: {title: "Split cli", out: _site}
id: {width: 3}
types:
  log:
    prefix: LOG
    fields:
      summary: { type: text }
      date: { type: date }
split:
  by_default:
    log:
      max_entries: 3
"""

CONFIG_NO_SPLIT = """\
site: {title: "Split cli", out: _site}
id: {width: 3}
types:
  log:
    prefix: LOG
    fields:
      summary: { type: text }
      date: { type: date }
"""


def run(root, *argv):
    return main(["-c", str(root / "refdes-project.yaml"), *argv])


def write_file(root, rel, text):
    path = root / "items" / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def md_entries(count, start=1):
    """Entries carry declared keys so the write-load mints nothing and the
    fixture bytes stay stable through every `refdes` invocation."""
    return "".join(
        f"---\nid: LOG{n:03d}\nkey: {keys_mod.mint()}\n"
        f"type: log\nsummary: entry {n}\n---\nbody {n}\n"
        for n in range(start, start + count)
    )


def yaml_entries(count):
    return (
        "defaults: { type: log, prefix: LOG }\n"
        "items:\n"
        + "".join(
            f"  - id: LOG-{n:03d}\n    key: {keys_mod.mint()}\n"
            f"    summary: entry {n}\n"
            for n in range(1, count + 1)
        )
    )


def stripped_concat(root, rels):
    """The expected merge: each chunk file minus its recorded manifest (and
    preamble copy) spans, concatenated in part order."""
    parts = []
    for rel in rels:
        data = (root / "items" / rel).read_bytes()
        manifest = int(re.search(rb"manifest: (\d+)", data).group(1))
        preamble = re.search(rb"preamble: (\d+)", data)
        cut = manifest + (int(preamble.group(1)) if preamble else 0)
        parts.append(data[cut:])
    return b"".join(parts)


MD_TEXT = md_entries(7)
PRISTINE = MD_TEXT.encode("utf-8")


@pytest.fixture
def project(tmp_path):
    write_project_config(tmp_path, CONFIG)
    write_file(tmp_path, "logs.md", MD_TEXT)
    return tmp_path


def test_split_writes_chunks_then_merges_byte_exact(project, capsys):
    assert run(project, "split", "items/logs.md") == 0
    names = sorted(p.name for p in (project / "items").iterdir())
    assert names == ["logs.02.md", "logs.03.md", "logs.md"]
    head = (project / "items" / "logs.md").read_text()
    assert head.startswith("---\nsplit: {file: logs.md, part: 1, of: 3,")
    expected = stripped_concat(project, ["logs.md", "logs.02.md", "logs.03.md"])
    assert run(project, "merge", "items/logs.md") == 0
    assert (project / "items" / "logs.md").read_bytes() == expected
    assert sorted(p.name for p in (project / "items").iterdir()) == ["logs.md"]


def test_split_survives_check_and_reloads(project):
    assert run(project, "split", "items/logs.md") == 0
    assert run(project, "check") == 0
    from refdes import parse
    from refdes.schema import load_project

    project_obj = load_project(config_path=str(project / "refdes-project.yaml"))
    parse.load_items(project_obj)
    assert not project_obj.errors, project_obj.errors
    assert {i.id for i in project_obj.local_items} == {
        f"LOG{n:03d}" for n in range(1, 8)
    }
    assert project_obj.item_by_id("LOG005").logical_file == "items/logs.md"


def test_dry_run_writes_nothing(project):
    before = (project / "items" / "logs.md").read_bytes()
    out = capsys_read(project, "split", "items/logs.md", "--dry-run")
    assert "3 chunks" in out
    assert (project / "items" / "logs.md").read_bytes() == before
    assert sorted(p.name for p in (project / "items").iterdir()) == ["logs.md"]


def capsys_read(project, *argv):
    import contextlib
    import io

    from refdes.cli import main as cli_main

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli_main(["-c", str(project / "refdes-project.yaml"), *argv])
    assert rc == 0
    return buf.getvalue()


def test_plain_split_of_an_already_split_file_is_refused(project):
    assert run(project, "split", "items/logs.md") == 0
    assert run(project, "split", "items/logs.md") == 2


def test_replan_recuts_and_carries_the_digest(project):
    assert run(project, "split", "items/logs.md") == 0
    digest = re.search(
        rb"split_of: ([0-9a-z]+)", (project / "items" / "logs.02.md").read_bytes()
    ).group(1)
    write_project_config(
        project,
        CONFIG.replace("max_entries: 3", "max_entries: 2"),
    )
    assert run(project, "split", "items/logs.md", "--replan") == 0
    names = sorted(p.name for p in (project / "items").iterdir())
    assert names == ["logs.02.md", "logs.03.md", "logs.04.md", "logs.md"]
    for rel in names:
        assert digest in (project / "items" / rel).read_bytes()
    expected = stripped_concat(
        project, ["logs.md", "logs.02.md", "logs.03.md", "logs.04.md"]
    )
    assert run(project, "merge", "items/logs.md") == 0
    assert (project / "items" / "logs.md").read_bytes() == expected


def test_replan_needs_an_existing_split(project):
    assert run(project, "split", "items/logs.md", "--replan") == 2


def test_undo_on_an_unsplit_file_is_refused(project):
    assert run(project, "split", "items/logs.md", "--undo") == 2
    assert run(project, "merge", "items/logs.md") == 2
    assert (project / "items" / "logs.md").read_bytes() == PRISTINE


def test_by_flag_overrides_a_missing_config(tmp_path):
    write_project_config(tmp_path, CONFIG_NO_SPLIT)
    text = md_entries(7)
    write_file(tmp_path, "logs.md", text)
    assert run(tmp_path, "split", "items/logs.md", "--by", "entries=2") == 0
    assert sorted(p.name for p in (tmp_path / "items").iterdir()) == [
        "logs.02.md",
        "logs.03.md",
        "logs.04.md",
        "logs.md",
    ]
    assert run(tmp_path, "merge", "items/logs.md") == 0
    assert (tmp_path / "items" / "logs.md").read_bytes() == text.encode("utf-8")


def test_bad_by_flags_exit_2(project):
    assert run(project, "split", "items/logs.md", "--by", "entries") == 2
    assert run(project, "split", "items/logs.md", "--by", "entries=0") == 2
    assert run(project, "split", "items/logs.md", "--by", "pages=4") == 2
    assert run(project, "split", "items/logs.md", "--by", "date-span=nope") == 2
    assert (project / "items" / "logs.md").read_bytes() == PRISTINE


def test_no_write_refuses_a_split(project):
    before = (project / "items" / "logs.md").read_bytes()
    assert run(project, "--no-write", "split", "items/logs.md") == 2
    assert (project / "items" / "logs.md").read_bytes() == before


def test_split_markers_flag_cuts_at_the_markers(tmp_path):
    write_project_config(tmp_path, CONFIG_NO_SPLIT)
    body = md_entries(2) + "---\nsplit: true\n---\n" + md_entries(2, start=3)
    write_file(tmp_path, "logs.md", body)
    assert run(tmp_path, "split", "items/logs.md", "--at-markers") == 0
    names = sorted(p.name for p in (tmp_path / "items").iterdir())
    assert names == ["logs.02.md", "logs.md"]
    assert run(tmp_path, "merge", "items/logs.md") == 0
    assert (tmp_path / "items" / "logs.md").read_bytes() == body.encode()


def test_yaml_list_roundtrip(tmp_path):
    write_project_config(
        tmp_path,
        CONFIG.replace("items/logs.md", "items/reqs.yaml").replace(
            "  by_default:\n    log:\n      max_entries: 3\n",
            "  by_default:\n    log:\n      max_entries: 2\n",
        ),
    )
    write_file(tmp_path, "reqs.yaml", yaml_entries(5))
    assert run(tmp_path, "split", "items/reqs.yaml") == 0
    names = sorted(p.name for p in (tmp_path / "items").iterdir())
    assert names == ["reqs.02.yaml", "reqs.03.yaml", "reqs.yaml"]
    chunk2 = (tmp_path / "items" / "reqs.02.yaml").read_text()
    assert chunk2.startswith("# refdes-split: {file: reqs.yaml, part: 2, of: 3,")
    assert "defaults: { type: log, prefix: LOG }" in chunk2  # the preamble copy
    expected = stripped_concat(tmp_path, ["reqs.yaml", "reqs.02.yaml", "reqs.03.yaml"])
    assert run(tmp_path, "merge", "items/reqs.yaml") == 0
    assert (tmp_path / "items" / "reqs.yaml").read_bytes() == expected


def test_crlf_without_trailing_newline_is_byte_exact(tmp_path):
    write_project_config(tmp_path, CONFIG)
    text = md_entries(7).replace("\n", "\r\n").rstrip("\r\n")
    write_file(tmp_path, "logs.md", text)
    assert run(tmp_path, "split", "items/logs.md") == 0
    assert run(tmp_path, "merge", "items/logs.md") == 0
    assert (tmp_path / "items" / "logs.md").read_bytes() == text.encode()


def test_tampered_chunk_digest_refuses_the_merge(project):
    assert run(project, "split", "items/logs.md") == 0
    path = project / "items" / "logs.02.md"
    chunk1_before = (project / "items" / "logs.md").read_bytes()
    path.write_bytes(path.read_bytes() + b"x\n")
    assert run(project, "merge", "items/logs.md") == 2
    assert (project / "items" / "logs.md").read_bytes() == chunk1_before
    assert path.read_bytes().endswith(b"x\n")  # nothing was cleaned up either
