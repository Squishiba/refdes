"""Optional `severity`, `location` and `note` keys on `tasks:` rows.

Three surfaces, one rule each, all pinned here:

* the JSON Schema (`schema_json`): the three keys are optional properties
  of a task row -- plain `{id, text, state}` rows stay valid, the keys
  are constrained (severity is a closed enum), and unknown keys stay
  rejected;
* the projection (`threads._tasks`): an annotation is projected when the
  row carries it as a non-empty string and OMITTED when absent/null/
  empty, so a plain row's key set is byte-for-byte what it was;
* the task pane (`task_pane` + `pane.html.j2`): the badge, the location
  tag and the note block render only for rows that carry the annotation,
  auto-escaped, and a page of plain rows carries zero extra markup.
"""

from __future__ import annotations

import json
import os

import jsonschema
import pytest
from conftest import write_project_config

from refdes import build as build_mod
from refdes import keys as keys_mod
from refdes import parse, render, schema_json, task_pane, threads
from refdes.model import FieldSpec
from refdes.schema import load_project

CONFIG = (
    "site: { title: Review task fields, out: _site }\n"
    "standard: { base: hardware, version: 3 }\n"
)

FULL_ROW = (
    "      - {id: T-major, text: Copper too thin at 36 V., state: open,"
    " severity: major, location: src/power.py, note: Seen on the bench.}\n"
)
PLAIN_ROW = "      - {id: T-plain, text: Plain row., state: open}\n"

ITEMS = (
    "defaults: { type: log }\n"
    "items:\n"
    "  - id: LOG-001\n"
    "    summary: Review findings.\n"
    "    date: 2026-08-30\n"
    "    tasks:\n"
    f"{FULL_ROW}"
    f"{PLAIN_ROW}"
    "  - id: LOG-002\n"
    "    summary: Continuation.\n"
    "    date: 2026-09-02\n"
    "    follows: LOG-001\n"
)


def _load(root):
    project = load_project(config_path=str(root / "refdes-project.yaml"))
    parse.load_items(project)
    keys_mod.mint_missing(project)
    build_mod.build(project)
    return project


def _project(tmp_path, items_yaml):
    write_project_config(tmp_path, CONFIG)
    items = tmp_path / "items"
    items.mkdir(exist_ok=True)
    (items / "log.yaml").write_text(items_yaml, encoding="utf-8")
    return _load(tmp_path)


# ---------------------------------------------------------------- schema


def _tasks_fragment():
    return schema_json.field_json_schema(FieldSpec("tasks", "tasks"))


def test_schema_accepts_plain_and_annotated_rows():
    items = _tasks_fragment()["items"]
    validate = jsonschema.validators.validator_for(items)(items)
    validate.validate({"id": "T-1", "text": "Plain.", "state": "open"})
    validate.validate(
        {
            "id": "T-2",
            "text": "Annotated.",
            "state": "open",
            "severity": "nit",
            "location": "board/top.kicad_pcb",
            "note": "Recheck after layout.",
        }
    )


@pytest.mark.parametrize(
    "severity", ["critical", "major", "minor", "nit", "question"]
)
def test_schema_severity_carries_the_whole_enum(severity):
    items = _tasks_fragment()["items"]
    jsonschema.validate({"id": "T-1", "text": "x.", "state": "done", "severity": severity}, items)


def test_schema_rejects_unknown_keys_and_bad_severity():
    items = _tasks_fragment()["items"]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(
            {"id": "T-1", "text": "x.", "state": "open", "assignee": "jane"}, items
        )
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(
            {"id": "T-1", "text": "x.", "state": "open", "severity": "blocker"}, items
        )
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(
            {"id": "T-1", "text": "x.", "state": "open", "location": 3}, items
        )


def test_schema_json_document_carries_the_row_properties(tmp_path):
    """The emitted project schema (what `refdes schema` writes) is built from
    the same map, so the three keys reach a real project's schema.json."""
    project = _project(tmp_path, ITEMS)
    doc = schema_json.build_schema(project)
    branch = doc["$defs"]["log__bare"]
    tasks = branch["properties"]["tasks"]
    assert set(tasks["items"]["properties"]) == {
        "id",
        "text",
        "state",
        "severity",
        "location",
        "note",
    }
    assert tasks["items"]["additionalProperties"] is False
    json.dumps(doc)  # JSON-serializable end to end


# ---------------------------------------------------------------- projection


def test_projection_preserves_annotations_when_present(tmp_path):
    project = _project(tmp_path, ITEMS)
    assert not project.errors, [d.message for d in project.errors]
    (view,) = threads.threads_projection(project)
    tasks = view["branches"][0]["tasks"]
    assert tasks["state"] == "declared"
    full = next(row for row in tasks["rows"] if row["id"] == "T-major")
    assert full["severity"] == "major"
    assert full["location"] == "src/power.py"
    assert full["note"] == "Seen on the bench."


def test_projection_omits_annotations_when_absent(tmp_path):
    project = _project(tmp_path, ITEMS)
    (view,) = threads.threads_projection(project)
    plain = next(
        row
        for row in view["branches"][0]["tasks"]["rows"]
        if row["id"] == "T-plain"
    )
    assert set(plain) == {"id", "text", "state", "open_since"}
    assert json.dumps(plain, sort_keys=True) == json.dumps(
        {
            "id": "T-plain",
            "text": "Plain row.",
            "state": "open",
            "open_since": {"entry": "LOG-001", "date": "2026-08-30"},
        },
        sort_keys=True,
    )


def test_projection_omits_null_and_empty_annotations(tmp_path):
    """An authored `severity:` with no value, an empty location, a
    whitespace-only note: the author wrote nothing to show, so the key is
    absent from the projected row -- never a null riding through."""
    items = (
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n"
        "    summary: Sparse rows.\n"
        "    date: 2026-08-30\n"
        "    tasks:\n"
        "      - {id: T-empty, text: All blank., state: done,"
        " severity: null, location: \"\", note: \"   \"}\n"
        "  - id: LOG-002\n"
        "    summary: Continuation.\n"
        "    date: 2026-09-02\n"
        "    follows: LOG-001\n"
    )
    project = _project(tmp_path, items)
    assert not project.errors, [d.message for d in project.errors]
    (view,) = threads.threads_projection(project)
    (row,) = view["branches"][0]["tasks"]["rows"]
    assert set(row) == {"id", "text", "state"}
    for key in threads.TASK_ROW_ANNOTATIONS:
        assert key not in row


# ---------------------------------------------------------------- pane model


def test_pane_rows_carry_annotations_only_when_present():
    block = task_pane._task_block(
        {
            "state": "declared",
            "rows": [
                {
                    "id": "T-a",
                    "text": "Annotated.",
                    "state": "open",
                    "severity": "critical",
                    "location": "U14",
                    "note": "Measured 12 C hot.",
                },
                {"id": "T-b", "text": "Plain.", "state": "done"},
            ],
        },
        "LOG-001",
        False,
    )
    annotated, plain = block["rows"]
    assert annotated["severity"] == "critical"
    assert annotated["location"] == "U14"
    assert annotated["note"] == "Measured 12 C hot."
    # The plain row keeps exactly the keys it had before this feature:
    # a template that keys off presence renders nothing extra for it.
    assert set(plain) == {"glyph", "id", "text", "since", "tick"}


def test_pane_rows_drop_empty_annotations():
    block = task_pane._task_block(
        {
            "state": "declared",
            "rows": [
                {
                    "id": "T-a",
                    "text": "Blanks.",
                    "state": "open",
                    "severity": "",
                    "note": None,
                }
            ],
        },
        "LOG-001",
        False,
    )
    assert set(block["rows"][0]) == {"glyph", "id", "text", "since", "tick"}


# ---------------------------------------------------------------- rendered page


def _render(tmp_path, items_yaml):
    write_project_config(tmp_path, CONFIG)
    items = tmp_path / "items"
    items.mkdir(exist_ok=True)
    (items / "log.yaml").write_text(items_yaml, encoding="utf-8")
    project = load_project(config_path=str(tmp_path / "refdes-project.yaml"))
    parse.load_items(project)
    keys_mod.mint_missing(project)
    build_mod.build(project)
    assert not project.errors, [d.message for d in project.errors]
    return render.render_site(project)


def _page(out, name):
    with open(os.path.join(out, f"{name}.html"), encoding="utf-8") as fh:
        return fh.read()


def test_the_published_pane_shows_the_annotations(tmp_path):
    out = _render(tmp_path, ITEMS)
    page = _page(out, "log-001")
    assert (
        '<span class="refdes-task-sev refdes-task-sev-major">major</span>' in page
    )
    assert '<span class="refdes-task-loc mono">src/power.py</span>' in page
    assert '<div class="refdes-task-note">Seen on the bench.</div>' in page


def test_the_annotations_are_escaped_not_injected(tmp_path):
    items = (
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n"
        "    summary: Hostile annotations.\n"
        "    date: 2026-08-30\n"
        "    tasks:\n"
        '      - {id: T-xss, text: Escaped., state: open,'
        ' location: "<b>U14</b>", note: "<script>alert(1)</script>"}\n'
        "  - id: LOG-002\n"
        "    summary: Continuation.\n"
        "    date: 2026-09-02\n"
        "    follows: LOG-001\n"
    )
    out = _render(tmp_path, items)
    page = _page(out, "log-001")
    assert "<b>U14</b>" not in page
    assert "&lt;b&gt;U14&lt;/b&gt;" in page
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_a_plain_tasks_page_grows_no_annotation_markup(tmp_path):
    items = ITEMS.replace(FULL_ROW, "")
    out = _render(tmp_path, items)
    page = _page(out, "log-001")
    for marker in ("refdes-task-sev", "refdes-task-loc", "refdes-task-note"):
        assert marker not in page
