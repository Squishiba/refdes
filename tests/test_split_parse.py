"""Phase 1 of file splitting (docs/design/file-splitting.md §6): the parser
recognizes the `split:` marker block in .md files and the
`# refdes-split:` tool-comment manifest in .yaml list files, the config
`split:` block validates, and `refdes check` gains the over-limit warning
plus the manifest cross-check.

Byte-level fixtures are written with `write_bytes` (and read back with
`read_bytes`) so the file's line endings are the fixture's own, never the
platform's -- see tests/test_crossplatform_lint.py R1.
"""

from __future__ import annotations

import pytest
from conftest import write_project_config

from refdes import parse
from refdes import split as split_mod
from refdes.model import SplitTriggers
from refdes.schema import SchemaError, load_project

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64

CONFIG = """\
site: {title: "Split parse", out: _site}
id: {width: 3}
types:
  log:
    prefix: LOG
    fields:
      summary: { type: text }
      date: { type: date }
"""

SPLIT_CONFIG = CONFIG + """\
split:
  by_default:
    log:
      max_entries: 50
      max_lines: 400
  files:
    items/logs.md:
      max_entries: 25
      markers: true
"""


def write_file(root, rel, text):
    """Write `text` verbatim (LF as authored) as bytes, so the fixture's
    line endings survive on every platform."""
    path = root / "items" / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def load(root):
    project = load_project(config_path=str(root / "refdes-project.yaml"))
    parse.load_items(project)
    return project


def manifest_block(part, of, digest=DIGEST_A, file="logs.md", **extra):
    fields = [f"file: {file}", f"part: {part}", f"of: {of}", f"split_of: {digest}"]
    fields += [f"{key}: {value}" for key, value in extra.items()]
    return "---\nsplit: {" + ", ".join(fields) + "}\n---\n"


ENTRY = "---\nid: {cid}\ntype: log\nsummary: entry {n}\n---\nbody {n}\n"


def entry(cid, n):
    return ENTRY.format(cid=cid, n=n)


def md_split_file(entries, part=1, of=1, digest=DIGEST_A, defaults=False, **manifest_extra):
    blocks = [manifest_block(part, of, digest, **manifest_extra)]
    if defaults:
        blocks.append("---\ndefaults:\n  type: log\n---\n")
    return "".join(blocks) + "".join(entries)


# ---------------------------------------------------------------- the parser


def test_manifest_block_is_not_an_item_and_registers_the_chunk(tmp_path):
    write_project_config(tmp_path, CONFIG)
    write_file(
        tmp_path,
        "logs.md",
        md_split_file([entry("LOG-001", 1)], defaults=True, manifest=100),
    )
    project = load(tmp_path)
    assert not [d for d in project.diagnostics if d.level == "error"], project.diagnostics
    chunk = project.split_chunks["items/logs.md"]
    assert (chunk.file, chunk.part, chunk.of, chunk.split_of) == (
        "logs.md", 1, 1, DIGEST_A,
    )
    assert chunk.manifest == 100
    item = project.item_by_id("LOG-001")
    assert item.logical_file == "items/logs.md"
    assert item.split_part == 1


def test_defaults_block_follows_the_manifest(tmp_path):
    """§1: a recognized split block counts as block 0 -- the chunk's
    `defaults:` follows it and still applies."""
    write_project_config(tmp_path, CONFIG)
    write_file(
        tmp_path,
        "logs.md",
        md_split_file([entry("LOG-001", 1)], defaults=True),
    )
    project = load(tmp_path)
    item = project.item_by_id("LOG-001")
    assert item is not None and item.type == "log"  # inherited from defaults:
    assert not project.errors


def test_manifest_mid_file_is_an_error(tmp_path):
    write_project_config(tmp_path, CONFIG)
    text = (
        entry("LOG-001", 1)
        + manifest_block(2, 2)
        + entry("LOG-002", 2)
    )
    write_file(tmp_path, "logs.md", text)
    project = load(tmp_path)
    errors = [d.message for d in project.errors]
    assert any("only valid as the very first block" in m for m in errors), errors


def test_mid_file_defaults_after_a_manifest_still_errors(tmp_path):
    """The `defaults:`-must-be-first rule keeps biting after the manifest
    consumes block 0."""
    write_project_config(tmp_path, CONFIG)
    text = (
        manifest_block(1, 1)
        + "---\ndefaults:\n  type: log\n---\n"
        + entry("LOG-001", 1)
        + "---\ndefaults:\n  type: log\n---\n"
        + entry("LOG-002", 2)
    )
    write_file(tmp_path, "logs.md", text)
    project = load(tmp_path)
    assert any("only applies as the very first block" in d.message for d in project.errors)


def test_manifest_malformed_is_an_error_not_an_item(tmp_path):
    """A `split:` block with a mapping value is never built as an item,
    even when the tool's facts are mangled -- the error names the manifest."""
    write_project_config(tmp_path, CONFIG)
    text = (
        "---\nsplit: {file: logs.md, part: 2}\n---\n"
        + entry("LOG-001", 1)
    )
    write_file(tmp_path, "logs.md", text)
    project = load(tmp_path)
    messages = [d.message for d in project.errors]
    assert any("split: manifest is malformed" in m for m in messages), messages
    assert not any("no 'type'" in m for m in messages), messages


def test_manual_marker_recognized_only_where_markers_are_on(tmp_path):
    """§7.4 + §2: `split: true` between entries is a marker where
    files.<path>.markers is on; elsewhere it is what an unknown block has
    always been (an item without a type), so prose `---` rules stay literal."""
    text = (
        entry("LOG-001", 1)
        + "---\nsplit: true\n---\n"
        + entry("LOG-002", 2)
    )

    write_project_config(tmp_path, CONFIG)
    write_file(tmp_path, "logs.md", text)
    project = load(tmp_path)
    assert not project.split_chunks  # not a split file: markers default off
    assert any("no 'type'" in d.message for d in project.errors)

    on = tmp_path / "items" / "logs.md"
    on.unlink()
    write_project_config(
        tmp_path,
        CONFIG + "split:\n  files:\n    items/logs.md:\n      markers: true\n",
    )
    write_file(tmp_path, "logs.md", text)
    project = load(tmp_path)
    assert not project.errors, project.errors
    assert {i.id for i in project.local_items} == {"LOG-001", "LOG-002"}


def test_manifest_survives_crlf(tmp_path):
    path = write_file(tmp_path, "logs.md", md_split_file([entry("LOG-001", 1)]))
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    write_project_config(tmp_path, CONFIG)
    project = load(tmp_path)
    assert project.split_chunks["items/logs.md"].part == 1
    assert project.item_by_id("LOG-001").split_part == 1
    assert not project.errors


def test_yaml_tool_comment_manifest(tmp_path):
    write_project_config(tmp_path, CONFIG)
    write_file(
        tmp_path,
        "reqs.yaml",
        f"# refdes-split: {{file: reqs.yaml, part: 1, of: 2, split_of: {DIGEST_B}, "
        "manifest: 120, preamble: 0}\n"
        "defaults: { type: log, prefix: LOG }\n"
        "items:\n"
        "  - id: LOG-001\n    summary: one\n",
    )
    write_file(
        tmp_path,
        "reqs.02.yaml",
        f"# refdes-split: {{file: reqs.yaml, part: 2, of: 2, split_of: {DIGEST_B}, "
        "manifest: 120, preamble: 60}\n"
        "defaults: { type: log, prefix: LOG }\n"
        "items:\n"
        "  - id: LOG-002\n    summary: two\n",
    )
    project = load(tmp_path)
    assert not project.errors, project.errors
    assert {c.part for c in project.split_chunks.values()} == {1, 2}
    for item_id in ("LOG-001", "LOG-002"):
        item = project.item_by_id(item_id)
        assert item.logical_file == "items/reqs.yaml"
    assert project.item_by_id("LOG-002").split_part == 2


def test_yaml_marker_entry_recognized_where_markers_are_on(tmp_path):
    body = (
        "defaults: { type: log, prefix: LOG }\n"
        "items:\n"
        "  - id: LOG-001\n    summary: one\n"
        "  - split: true\n"
        "  - id: LOG-002\n    summary: two\n"
    )
    write_project_config(tmp_path, CONFIG)
    write_file(tmp_path, "reqs.yaml", body)
    project = load(tmp_path)
    assert project.errors  # the marker entry was built as an item: no id, no type

    (tmp_path / "items" / "reqs.yaml").unlink()
    write_project_config(
        tmp_path,
        CONFIG + "split:\n  files:\n    items/reqs.yaml:\n      markers: true\n",
    )
    write_file(tmp_path, "reqs.yaml", body)
    project = load(tmp_path)
    assert not project.errors, project.errors
    assert {i.id for i in project.local_items} == {"LOG-001", "LOG-002"}


def test_split_chunks_cleared_between_parse_passes(tmp_path):
    """The loader reparses after minting; a fact registered once must not
    double-register or survive as a ghost."""
    write_project_config(tmp_path, CONFIG)
    write_file(tmp_path, "logs.md", md_split_file([entry("LOG-001", 1)]))
    project = load(tmp_path)
    assert len(project.split_chunks) == 1
    parse.load_items(project)  # the loader's reparse posture
    assert len(project.split_chunks) == 1


# ------------------------------------------------------------------- config


def test_split_config_loads_into_the_project(tmp_path):
    write_project_config(tmp_path, SPLIT_CONFIG)
    project = load(tmp_path)
    assert project.split.by_default["log"].max_entries == 50
    assert project.split.by_default["log"].max_lines == 400
    assert project.split.files["items/logs.md"] == SplitTriggers(
        max_entries=25, markers=True
    )
    # precedence (§2): files beats by_default per key
    triggers = project.split.triggers_for("items/logs.md", {"log"})
    assert triggers.max_entries == 25
    assert triggers.max_lines == 400  # not overridden, inherited from the type
    assert triggers_for_missing(tmp_path) is None


def triggers_for_missing(tmp_path):
    project = load(tmp_path)
    triggers = project.split.triggers_for("items/other.md", set())
    return triggers if triggers.active() else None


@pytest.mark.parametrize(
    ("block", "needle"),
    [
        ("split:\n  by_defult:\n    log: {max_entries: 2}\n", "split.by_defult"),
        ("split:\n  files:\n    items/logs.md:\n      max_entrys: 2\n", "max_entrys"),
        ("split:\n  files:\n    items/logs.md:\n      max_entries: 0\n", "at least 1"),
        ("split:\n  by_default:\n    log: {max_lines: 4.5}\n", "whole number"),
        ("split:\n  by_default:\n    log: {date_span: 3}\n", "date_span"),
        ("split:\n  by_default:\n    log: {date_span: 3wk}\n", "date_span"),
        ("split:\n  files:\n    items/logs.md: {markers: yes_please}\n", "markers"),
        ("split: [entries, lines]\n", "split"),
        ("split:\n  files: items/logs.md\n", "split.files"),
    ],
)
def test_split_config_rejections(tmp_path, block, needle):
    write_project_config(tmp_path, CONFIG + block)
    with pytest.raises(SchemaError) as excinfo:
        load_project(config_path=str(tmp_path / "refdes-project.yaml"))
    assert needle in str(excinfo.value), str(excinfo.value)


def test_date_span_tokens_validate(tmp_path):
    write_project_config(
        tmp_path,
        CONFIG
        + "split:\n  by_default:\n    log: {date_span: 3mo, number_range: 100}\n",
    )
    project = load(tmp_path)
    assert project.split.by_default["log"].date_span == "3mo"
    assert project.split.by_default["log"].number_range == 100


# ------------------------------------------------- check: over-limit warnings


def check_warnings(project):
    project.diagnostics.clear()
    split_mod.check_project(project)
    return [d.message for d in project.warnings]


def over_limit_project(tmp_path, config_tail, files):
    write_project_config(tmp_path, CONFIG + config_tail)
    for rel, text in files.items():
        write_file(tmp_path, rel, text)
    return load(tmp_path)


def test_over_max_entries_warns(tmp_path):
    project = over_limit_project(
        tmp_path,
        "split:\n  by_default:\n    log: {max_entries: 2}\n",
        {"logs.md": "---\ntype: log\n---\n" + entry("LOG-001", 1)
         + entry("LOG-002", 2) + entry("LOG-003", 3)},
    )
    warnings = check_warnings(project)
    assert any("over its split limit" in m and "3 entries over max_entries 2" in m
               for m in warnings), warnings


def test_at_the_limit_does_not_warn(tmp_path):
    project = over_limit_project(
        tmp_path,
        "split:\n  by_default:\n    log: {max_entries: 3}\n",
        {"logs.md": "---\ntype: log\n---\n" + entry("LOG-001", 1)
         + entry("LOG-002", 2) + entry("LOG-003", 3)},
    )
    assert check_warnings(project) == []


def test_over_max_lines_warns(tmp_path):
    entries = "".join(entry(f"LOG-00{i}", i) for i in range(1, 5))
    project = over_limit_project(
        tmp_path,
        "split:\n  by_default:\n    log: {max_lines: 10}\n",
        {"logs.md": "---\ntype: log\n---\n" + entries},
    )
    warnings = check_warnings(project)
    assert any("over max_lines 10" in m for m in warnings), warnings


def test_over_number_range_warns(tmp_path):
    text = (
        entry("LOG-001", 1)
        + "---\nid: LOG-200\ntype: log\nsummary: wide\n---\nbody\n"
    )
    project = over_limit_project(
        tmp_path,
        "split:\n  by_default:\n    log: {number_range: 10}\n",
        {"logs.md": text},
    )
    warnings = check_warnings(project)
    assert any("LOG id range 200 over number_range 10" in m for m in warnings), warnings


def test_over_date_span_warns(tmp_path):
    text = (
        "---\nid: LOG-001\ntype: log\nsummary: jan\ndate: 2026-01-01\n---\nb1\n"
        "---\nid: LOG-002\ntype: log\nsummary: jun\ndate: 2026-06-01\n---\nb2\n"
    )
    project = over_limit_project(
        tmp_path,
        "split:\n  by_default:\n    log: {date_span: 3mo}\n",
        {"logs.md": text},
    )
    warnings = check_warnings(project)
    assert any("date span 151d over date_span 3mo" in m for m in warnings), warnings


def test_undated_entries_travel_with_the_span(tmp_path):
    """§2: an undated entry opens a chunk -- a leading undated run cannot
    manufacture a date span."""
    text = (
        "---\nid: LOG-001\ntype: log\nsummary: undated\n---\nb1\n"
        "---\nid: LOG-002\ntype: log\nsummary: also undated\n---\nb2\n"
    )
    project = over_limit_project(
        tmp_path,
        "split:\n  by_default:\n    log: {date_span: 3mo}\n",
        {"logs.md": text},
    )
    assert check_warnings(project) == []


def test_files_override_beats_by_default(tmp_path):
    text = entry("LOG-001", 1) + entry("LOG-002", 2) + entry("LOG-003", 3)
    project = over_limit_project(
        tmp_path,
        "split:\n"
        "  by_default:\n    log: {max_entries: 2}\n"
        "  files:\n    items/logs.md: {max_entries: 5}\n",
        {"logs.md": text},
    )
    assert check_warnings(project) == []


def test_over_limit_warns_per_chunk_of_a_split(tmp_path):
    chunk1 = md_split_file(
        [entry("LOG-001", 1), entry("LOG-002", 2), entry("LOG-003", 3)],
        of=2, manifest=99,
    )
    chunk2 = md_split_file([entry("LOG-004", 4)], part=2, of=2, manifest=99)
    project = over_limit_project(
        tmp_path,
        "split:\n  files:\n    items/logs.md: {max_entries: 2}\n",
        {"logs.md": chunk1, "logs.02.md": chunk2},
    )
    warnings = check_warnings(project)
    assert sum("over its split limit" in m for m in warnings) == 1
    assert any(
        m.startswith("items/logs.md is over its split limit")
        and "to re-cut the split" in m
        for m in warnings
    ), warnings


def test_no_split_config_warns_nothing(tmp_path):
    text = entry("LOG-001", 1) + entry("LOG-002", 2)
    project = over_limit_project(tmp_path, "", {"logs.md": text})
    assert check_warnings(project) == []


# ------------------------------------------------ check: manifest cross-check


def test_missing_part_is_an_error(tmp_path):
    chunk1 = md_split_file([entry("LOG-001", 1)], of=3, manifest=99)
    chunk3 = md_split_file([entry("LOG-003", 3)], part=3, of=3, manifest=99)
    project = over_limit_project(
        tmp_path, "", {"logs.md": chunk1, "logs.03.md": chunk3}
    )
    split_mod.check_project(project)
    messages = [d.message for d in project.errors]
    assert any("claims 3 parts" in m and "logs.02.md is missing" in m
               for m in messages), messages


def test_digest_disagreement_is_an_error(tmp_path):
    chunk1 = md_split_file([entry("LOG-001", 1)], of=2, manifest=99)
    chunk2 = md_split_file(
        [entry("LOG-002", 2)], part=2, of=2, digest=DIGEST_B, manifest=99
    )
    project = over_limit_project(
        tmp_path, "", {"logs.md": chunk1, "logs.02.md": chunk2}
    )
    split_mod.check_project(project)
    messages = [d.message for d in project.errors]
    assert any("disagree on split_of" in m for m in messages), messages


def test_of_mismatch_is_warn_only(tmp_path):
    chunk1 = md_split_file([entry("LOG-001", 1)], of=2, manifest=99)
    chunk2 = md_split_file(
        [entry("LOG-002", 2)], part=2, of=4, manifest=99
    )
    project = over_limit_project(
        tmp_path, "", {"logs.md": chunk1, "logs.02.md": chunk2}
    )
    split_mod.check_project(project)
    split_diags = [
        d for d in project.diagnostics if "disagree on of:" in d.message
    ]
    assert split_diags and all(d.level == "warning" for d in split_diags), split_diags


def test_digest_present_is_required(tmp_path):
    """A manifest with no `split_of:` is malformed at parse time -- the
    merge's whole reversibility rests on that digest (§5)."""
    write_project_config(tmp_path, CONFIG)
    write_file(
        tmp_path,
        "logs.md",
        "---\nsplit: {file: logs.md, part: 1, of: 1}\n---\n"
        + entry("LOG-001", 1),
    )
    project = load(tmp_path)
    assert any("split: manifest is malformed" in d.message and "split_of" in d.message
               for d in project.errors)


# ------------------------------------------------------------- check command


def test_cli_check_reports_over_limit(tmp_path, capsys, monkeypatch):
    from refdes import cli

    monkeypatch.chdir(tmp_path)
    write_project_config(
        tmp_path,
        CONFIG + "split:\n  by_default:\n    log: {max_entries: 2}\n",
    )
    write_file(
        tmp_path,
        "logs.md",
        entry("LOG-001", 1) + entry("LOG-002", 2) + entry("LOG-003", 3),
    )
    rc = cli.main(["check"])
    out = capsys.readouterr().out
    assert rc == 0  # a warning never gates
    assert "over its split limit" in out, out
