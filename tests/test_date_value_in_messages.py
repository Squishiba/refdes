"""A date-shaped value YAML resolves to a `date` object is shown as plain text.

PyYAML resolves an unquoted ISO date (`2026-01-05`) to a `datetime.date` in
every field, not only in a `date`-typed one. Every message that formatted such
a value with `!r` then told the author `datetime.date(2026, 1, 5) is not a
valid date` -- a Python constructor call, not the text they typed. The fix is
`dates.describe_value`: a `date`/`datetime` renders as its plain ISO text,
everything else keeps the quoted `repr`, so strings are unchanged.

Each test here puts a date-shaped value into one field shape, builds, and pins
the message to name `2026-01-05` -- and never the repr. A string in the same
message keeps its quotes (pinned by the quoted-string tests).
"""

from __future__ import annotations

import pytest
from conftest import write_project_config

from refdes import build as build_mod
from refdes import parse
from refdes.schema import load_project

DATE = "2026-01-05"
REPR = "datetime.date(2026, 1, 5)"

SCHEMA = """\
site: {title: "Date Values", out: _site}
id: {width: 3, ledger: .refdes/ids.yaml}
date_format: DD/MM/YYYY
on_change: {default: invalidate}
units: {preferred: []}
link_types:
  refines: { inverse: refined_by, label: "Refines" }
  supersedes: { inverse: superseded_by, label: "Supersedes" }
types:
  note:
    prefix: NOTE
    fields:
      title: { type: text, required: true, on_change: invalidate }
      when: { type: date, on_change: invalidate }
      status: { type: enum, choices: [open, done], on_change: invalidate }
      tags: { type: list, on_change: ignore }
      opts: { type: options, on_change: invalidate }
      tasks: { type: tasks, on_change: timeline }
      cites: { type: citations, on_change: invalidate }
    links:
      refines: [note]
      supersedes: [note]
    body: { on_change: invalidate }
"""


def _build(root, items_text: str):
    write_project_config(root, SCHEMA)
    project = load_project(start=str(root))
    (root / "items").mkdir(exist_ok=True)
    (root / "items" / "notes.yaml").write_text(items_text, encoding="utf-8")
    parse.load_items(project)
    build_mod.build(project)
    return project


def _messages(project):
    return [d.message for d in (*project.errors, *project.warnings)]


def _assert_shows_plain(project, needle):
    messages = [m for m in _messages(project) if needle in m]
    assert messages, f"no message naming {needle!r}: {_messages(project)}"
    for message in messages:
        assert REPR not in message, message


# ------------------------------------------------------------- build.validate_items


def test_date_field_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        f"items:\n  - id: NOTE-001\n    type: note\n    title: t\n    when: {DATE}\n"
    )
    _assert_shows_plain(project, "is not a valid date")
    assert any(
        f"when: {DATE} is not a valid date; expected DD/MM/YYYY" in m
        for m in _messages(project)
    )


def test_quoted_date_keeps_the_quoted_string_form(tmp_path):
    project = _build(
        tmp_path,
        'items:\n  - id: NOTE-001\n    type: note\n    title: t\n    when: "32/13/2026"\n'
    )
    assert any(
        "when: '32/13/2026' is not a valid date" in m for m in _messages(project)
    )


def test_enum_field_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        f"items:\n  - id: NOTE-001\n    type: note\n    title: t\n    status: {DATE}\n"
    )
    _assert_shows_plain(project, "is not one of")
    assert any(f"status: {DATE} is not one of" in m for m in _messages(project))


def test_options_entry_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        f"items:\n  - id: NOTE-001\n    type: note\n    title: t\n    opts: [{DATE}]\n"
    )
    _assert_shows_plain(project, "is not an option")
    assert any(f"opts[0]: {DATE} is not an option" in m for m in _messages(project))


def test_task_entry_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        f"items:\n  - id: NOTE-001\n    type: note\n    title: t\n    tasks: [{DATE}]\n"
    )
    _assert_shows_plain(project, "is not a task")
    assert any(f"tasks[0]: {DATE} is not a task" in m for m in _messages(project))


def test_task_state_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        "items:\n  - id: NOTE-001\n    type: note\n    title: t\n"
        f"    tasks:\n      - id: T1\n        text: do it\n        state: {DATE}\n"
    )
    _assert_shows_plain(project, "is not one of")
    assert any(
        f"tasks[0].state: {DATE} is not one of" in m for m in _messages(project)
    )


def test_citation_page_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        "items:\n  - id: NOTE-001\n    type: note\n    title: t\n    cites:\n"
        f"      - path: https://example.com/ds.pdf\n        page: {DATE}\n"
    )
    _assert_shows_plain(project, "is not a page number")
    assert any(
        f"cites[0]: page: {DATE} is not a page number" in m
        for m in _messages(project)
    )


def test_list_entry_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        f"items:\n  - id: NOTE-001\n    type: note\n    title: t\n    tags: [{DATE}]\n",
    )
    _assert_shows_plain(project, "is not a string")
    assert any(f"tags[0]: {DATE} is not a string" in m for m in _messages(project))


def test_scalar_in_a_list_field_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        f"items:\n  - id: NOTE-001\n    type: note\n    title: t\n    tags: {DATE}\n",
    )
    _assert_shows_plain(project, "is a list field, but it was given")
    assert any(
        f"tags' is a list field, but it was given a date {DATE}" in m
        for m in _messages(project)
    )


# -------------------------------------------------------------------- parse.load_items


def test_link_target_entry_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        f"items:\n  - id: NOTE-001\n    type: note\n    title: t\n"
        f"    refines: [{DATE}]\n",
    )
    _assert_shows_plain(project, "is not a string -- a link target")
    assert any(
        f"refines[0]: {DATE} is not a string" in m for m in _messages(project)
    )


def test_section_type_conflict_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        "items:\n  - section: note\n"
        f"  - id: NOTE-001\n    type: {DATE}\n    title: t\n",
    )
    _assert_shows_plain(project, "item declares type")
    assert any(
        f"item declares type {DATE} but sits inside" in m for m in _messages(project)
    )


def test_unknown_type_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        f"items:\n  - id: NOTE-001\n    type: {DATE}\n    title: t\n",
    )
    _assert_shows_plain(project, "unknown type")
    assert any(f"unknown type {DATE}" in m for m in _messages(project))


def test_on_change_mode_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        "items:\n  - id: NOTE-001\n    type: note\n    title: t\n"
        f"    on_change: {{mode: {DATE}}}\n",
    )
    _assert_shows_plain(project, "on_change mode:")
    assert any(
        f"on_change mode: {DATE} must be one of" in m for m in _messages(project)
    )


def test_on_change_fields_mode_names_the_value_as_written(tmp_path):
    project = _build(
        tmp_path,
        "items:\n  - id: NOTE-001\n    type: note\n    title: t\n"
        f"    on_change: {{fields: {{when: {DATE}}}}}\n",
    )
    _assert_shows_plain(project, "on_change fields.when:")
    assert any(
        f"on_change fields.when: {DATE} must be one of" in m
        for m in _messages(project)
    )


# ------------------------------------------------------------------- status_links


STATUS_SCHEMA = """\
site: {title: "Status Links", out: _site}
id: {width: 3, ledger: .refdes/ids.yaml}
on_change: {default: invalidate}
units: {preferred: []}
link_types:
  supersedes: { inverse: superseded_by, label: "Supersedes" }
types:
  decision:
    prefix: DEC
    fields:
      title: { type: text, required: true, on_change: invalidate }
      status: { type: enum, choices: [proposed, accepted, superseded], default: accepted, on_change: invalidate }
    links:
      supersedes: [decision]
    body: { on_change: invalidate }
"""


def _status_build(root, first_status: str, count: int):
    write_project_config(root, STATUS_SCHEMA)
    items = root / "items"
    items.mkdir()
    lines = ["items:", "  - id: DEC-001", "    type: decision", "    title: newer",
             "    status: accepted", "    supersedes:"]
    for n in range(1, count + 1):
        lines.append(f"      - DEC-1{n:02d}")
    for n in range(1, count + 1):
        lines.extend([
            f"  - id: DEC-1{n:02d}", "    type: decision", f"    title: older {n}",
            f"    status: {first_status}",
        ])
    (items / "dec.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    project = load_project(start=str(root))
    parse.load_items(project)
    build_mod.build(project)
    return project


def test_status_links_names_the_status_as_written(tmp_path):
    project = _status_build(tmp_path, DATE, 1)
    _assert_shows_plain(project, "but that item's status is")
    assert any(
        f"status is {DATE}, not 'superseded'" in m for m in _messages(project)
    )


def test_status_links_list_names_the_statuses_as_written(tmp_path):
    project = _status_build(tmp_path, DATE, 2)
    _assert_shows_plain(project, "whose status is not")
    assert any(f"DEC-101 ({DATE})" in m for m in _messages(project))


# ------------------------------------------------------------------ lockfile records


CITES_SCHEMA = """\
site: {title: "Lockfile", out: _site}
id: {width: 3, ledger: .refdes/ids.yaml}
on_change: {default: invalidate}
units: {preferred: []}
types:
  note:
    prefix: NOTE
    fields:
      title: { type: text, required: true, on_change: invalidate }
      cites: { type: citations, on_change: invalidate }
    links: {}
    body: { on_change: invalidate }
"""


@pytest.mark.parametrize(
    ("field", "needle"),
    [
        ("sha256", "has sha256 2026-01-05, which is not a 64-character"),
        ("fetched", "has fetched 2026-01-05, which is not the timestamp"),
        ("kept_copy", "has kept_copy: 2026-01-05, which is neither true nor"),
        ("bytes", "has bytes: 2026-01-05, which is not a whole number"),
    ],
)
def test_lockfile_record_value_names_the_value_as_written(tmp_path, field, needle):
    write_project_config(tmp_path, CITES_SCHEMA)
    items = tmp_path / "items"
    items.mkdir()
    (items / "notes.yaml").write_text(
        "items:\n  - id: NOTE-001\n    type: note\n    title: t\n    cites:\n"
        "      - path: https://example.com/ds.pdf\n",
        encoding="utf-8",
    )
    record = {
        "sha256": "0" * 64,
        "fetched": "2026-01-02T00:00:00+00:00",
        "kept_copy": False,
    }
    record[field] = DATE
    lines = ["citations:", "  https://example.com/ds.pdf:"]
    lines.extend(
        f"    {key}: '{value}'"
        if key in ("sha256", "fetched") and key != field
        else f"    {key}: {value}"
        for key, value in record.items()
    )
    lock = tmp_path / ".refdes" / "citations.yaml"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("\n".join(lines) + "\n", encoding="utf-8")
    project = load_project(start=str(tmp_path))
    parse.load_items(project)
    build_mod.build(project)
    _assert_shows_plain(project, needle)
