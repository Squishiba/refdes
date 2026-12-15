"""End-to-end: the live calc column's wire loop over the real server.

Tests the seam between the editor form and `POST /api/item/<ref>/calc`:
- GET the item -> POST drafted ```calc block text to `/calc` -> verify `rows`
  (exact 0-based `line` and `computed` values) and form-space `revision` with
  zero disk writes (byte-identity);
- save through `POST /api/item/<ref>/edit` (`set_body`), re-query `/calc` on
  the advanced revision, and verify the full build agrees with the live rows;
- unsaved field edits (`fields` bag) update live calc rows without writing to
  disk, and saving field + body lands the same values in a full build.
"""

from __future__ import annotations

import hashlib

import pytest
from conftest import write_project_config
from helpers import _build_at
from serve_support import Client, snapshot_tree

from refdes.serve.server import EditorApp

SCHEMA = """\
site:
  title: "Live calc e2e"
id:
  width: 3
types:
  decision:
    prefix: DEC
    fields:
      title: { type: text, required: true }
"""

BODY = (
    "Power budget:\n"
    "```calc\n"
    "V_in = 3.3 V\n"
    "I_load = 1.2 A\n"
    "P_out = V_in * I_load | W\n"
    "```\n"
)

DECS = f"""\
defaults: {{ type: decision }}
items:
  - id: DEC-001
    title: Pick the rail.
    body: |
      {'      '.join(BODY.splitlines(keepends=True))}"""


def make_root(tmp_path):
    write_project_config(tmp_path, SCHEMA)
    items = tmp_path / "items"
    items.mkdir(exist_ok=True)
    (items / "decs.yaml").write_text(DECS, encoding="utf-8", newline="\n")
    return tmp_path


@pytest.fixture
def served(tmp_path):
    root = make_root(tmp_path)
    app = EditorApp(str(root / "refdes-project.yaml"), poll_interval=60)
    app.start()
    try:
        yield app, Client(app), root
    finally:
        app.stop()


def sha256(path) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def decs_file(root) -> str:
    return str(root / "items" / "decs.yaml")


def test_the_panel_loop_from_get_to_saved_bytes(served):
    _app, client, root = served
    path = decs_file(root)

    _status, view = client.api_get("/api/item/DEC-001")
    body = view["body"]
    form_revision = view["edit"]["file_revision"]

    before = snapshot_tree(root)
    status, payload = client.api_post(
        "/api/item/DEC-001/calc", {"text": body, "fields": {}}
    )
    assert status == 200, payload
    assert snapshot_tree(root) == before, "a calc request wrote to the project"
    assert payload["revision"] == form_revision

    by_name = {row["name"]: row for row in payload["rows"]}
    assert by_name["V_in"]["status"] == "ok" and by_name["V_in"]["computed"] == "3.3 V"
    assert by_name["V_in"]["line"] == 2
    assert by_name["P_out"]["status"] == "ok" and by_name["P_out"]["computed"] == "3.96 W"
    assert by_name["P_out"]["line"] == 4

    updated_body = body.replace("1.2 A", "2 A")
    status, saved = client.api_post(
        "/api/item/DEC-001/edit",
        {"op": "set_body", "text": updated_body, "expected_revision": form_revision},
    )
    assert status == 200, saved
    assert saved["revision"] == sha256(path)

    _status, view2 = client.api_get("/api/item/DEC-001")
    assert view2["edit"]["file_revision"] == saved["revision"]
    status, payload2 = client.api_post(
        "/api/item/DEC-001/calc", {"text": view2["body"], "fields": {}}
    )
    assert status == 200, payload2
    assert payload2["revision"] == view2["edit"]["file_revision"]
    after = {row["name"]: row for row in payload2["rows"]}
    assert after["P_out"]["computed"] == "6.6 W"

    built = _build_at(root)
    dec = next(i for i in built.local_items if i.id == "DEC-001")
    assert dec.calc_values["P_out"] == "6.6 W"
    for_item = [d.message for d in built.diagnostics if d.item_id == "DEC-001"]
    assert for_item == [], for_item


def test_the_form_revision_survives_the_save_sequence_of_the_real_editor(served):
    _app, client, _root = served
    _status, view = client.api_get("/api/item/DEC-001")
    rev = view["edit"]["file_revision"]
    for marker in ("first", "second"):
        status, payload = client.api_post(
            "/api/item/DEC-001/edit",
            {"op": "set_body", "text": f"{marker} prose\n", "expected_revision": rev},
        )
        assert status == 200, payload
        rev = payload["revision"]
        status, calc = client.api_post("/api/item/DEC-001/calc", {"text": f"{marker} prose\n"})
        assert status == 200
        assert calc["revision"] == rev


def test_a_solve_row_computes_in_the_panel_and_the_build_agrees(served):
    """The solve line needs no route change: it is an ordinary computed row, so
    the drafted panel row and the built item's value are the same root."""
    _app, client, root = served
    _status, view = client.api_get("/api/item/DEC-001")
    rev = view["edit"]["file_revision"]
    text = (
        "```calc\n"
        "Vin = 0.8 V\n"
        "Rtop = 10 kohm\n"
        "Rbot = ? Vin * (1 + Rtop/Rbot) = 3.3 V over 1 kohm .. 1 Mohm\n"
        "I_bot = Vin / Rbot | mA\n"
        "```\n"
    )

    snap = snapshot_tree(root)
    status, payload = client.api_post("/api/item/DEC-001/calc", {"text": text})
    assert status == 200, payload
    assert snapshot_tree(root) == snap, "a calc request wrote to the project"
    by_name = {row["name"]: row for row in payload["rows"]}
    assert by_name["Rbot"]["status"] == "ok", by_name["Rbot"]
    assert by_name["Rbot"]["computed"] == "3.2 kΩ"
    assert by_name["Rbot"]["line"] == 3
    assert by_name["I_bot"]["computed"] == "0.25 mA"

    status, saved = client.api_post(
        "/api/item/DEC-001/edit",
        {"op": "set_body", "text": text, "expected_revision": rev},
    )
    assert status == 200, saved
    built = _build_at(root)
    dec = next(i for i in built.local_items if i.id == "DEC-001")
    assert dec.calc_values["Rbot"] == "3.2 kΩ"
    assert dec.calc_values["I_bot"] == "0.25 mA"
    assert [d.message for d in built.diagnostics if d.level == "error"] == []


def test_editing_a_field_moves_the_panel_without_saving(served):
    _app, client, root = served
    _status, view = client.api_get("/api/item/DEC-001")
    rev = view["edit"]["file_revision"]
    text = "```calc\nU = DEC-001.$title | V\n```\n"

    status, drafted = client.api_post(
        "/api/item/DEC-001/calc", {"text": text, "fields": {}}
    )
    assert status == 200, drafted
    assert drafted["rows"][0]["status"] == "error"

    snap = snapshot_tree(root)
    status, drafted = client.api_post(
        "/api/item/DEC-001/calc", {"text": text, "fields": {"title": "4.5 V"}}
    )
    assert status == 200, drafted
    assert snapshot_tree(root) == snap, "a field draft wrote to the project"
    row = drafted["rows"][0]
    assert row["status"] == "ok", row
    assert row["computed"] == "4.5 V"

    status, saved = client.api_post(
        "/api/item/DEC-001/edit",
        {"op": "set_field", "field": "title", "value": "4.5 V", "expected_revision": rev},
    )
    assert status == 200, saved
    status, saved = client.api_post(
        "/api/item/DEC-001/edit",
        {"op": "set_body", "text": text, "expected_revision": saved["revision"]},
    )
    assert status == 200, saved
    built = _build_at(root)
    dec = next(i for i in built.local_items if i.id == "DEC-001")
    assert dec.calc_values["U"] == "4.5 V"
