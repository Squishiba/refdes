"""The live editor's calc-preview route: `POST /api/item/<ref>/calc`.

The `serve_support.Client` live-`EditorApp` posture of
`test_serve_edit_http.py`: a real server, real tokens and Origin checks,
and the proof that matters for a route the editor fires on every pause --
`snapshot_tree` byte-identity: a preview request must leave every file in
the project byte-for-byte as it found it. The response's `revision` is
pinned to the item's file revision (the form's revision space), not the
project-wide `/api/revision` revision. The fidelity pin is the oracle
test: the same text through `loader.load_readonly(overlay=...)` -- a real
full build of the same snapshot -- agrees with the route row for row.
"""

from __future__ import annotations

import hashlib
import json

import pytest
from conftest import write_project_config
from helpers import _build_at
from serve_support import Client, snapshot_tree

from refdes import build as build_mod
from refdes import loader
from refdes.serve.server import EditorApp

SCHEMA = """\
site:
  title: "Calc preview http test"
id:
  width: 3
types:
  decision:
    prefix: DEC
    fields:
      title: { type: text, required: true }
  log:
    prefix: LOG
    append_only: true
    fields:
      summary: { type: text, required: true }
"""

DECS = """\
defaults: { type: decision }
items:
  - id: DEC-001
    title: Use the buck regulator.
    body: |
      Baseline prose.
"""

LOG = """\
defaults: { type: log }
items:
  - id: LOG-001
    summary: Started the rail work.
"""

CALC_PATH = "/api/item/DEC-001/calc"

DRAFT = (
    "Intro\n"
    "```calc\n"
    "V_out = 12 V * 2 | V\n"
    "Bad = 2 V + 3 A\n"
    "```\n"
)

EXPECTED_ROWS = [
    {
        "line": 2,
        "name": "V_out",
        "expr": "12 V * 2",
        "unit": "V",
        "status": "ok",
        "computed": "24 V",
        "message": "",
    },
    {
        "line": 3,
        "name": "Bad",
        "expr": "2 V + 3 A",
        "unit": "",
        "status": "error",
        "computed": "",
        "message": "cannot add V and A \u2014 the units do not match",
    },
]


def make_root(tmp_path):
    write_project_config(tmp_path, SCHEMA)
    items = tmp_path / "items"
    items.mkdir(exist_ok=True)
    for name, text in {"decs.yaml": DECS, "log.yaml": LOG}.items():
        (items / name).write_text(text, encoding="utf-8", newline="\n")
    return tmp_path


def start(root, **kw):
    app = EditorApp(str(root / "refdes-project.yaml"), poll_interval=60, **kw)
    app.start()
    return app


@pytest.fixture
def served(tmp_path):
    root = make_root(tmp_path)
    app = start(root)
    try:
        yield app, Client(app), root
    finally:
        app.stop()


def sha256(path) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def decs_file(root) -> str:
    return str(root / "items" / "decs.yaml")


def calc(client, *, ref="DEC-001", **payload):
    return client.api_post(f"/api/item/{ref}/calc", payload)


# ---------------------------------------------------------------- the shape


def test_the_response_shape_is_the_contract(served):
    _app, client, _root = served
    status, payload = calc(client, text=DRAFT)
    assert status == 200, payload
    assert set(payload) == {"revision", "rows"}, payload  # no cut: no `truncated` key
    assert payload["rows"] == EXPECTED_ROWS
    assert all(
        set(row) == {"line", "name", "expr", "unit", "status", "computed", "message"}
        for row in payload["rows"]
    )


def test_a_tilde_calc_fence_is_evaluated(served):
    _app, client, _root = served
    text = "Intro\n~~~calc\nK = 2 V\n~~~\n```calc\nOut = K * 3 | V\n```\n"
    status, payload = calc(client, text=text)
    assert status == 200, payload
    assert [r["line"] for r in payload["rows"]] == [2, 5]
    assert [r["name"] for r in payload["rows"]] == ["K", "Out"]
    assert payload["rows"][1]["computed"] == "6 V"


def test_the_route_is_registered_beside_the_edit_branch(served):
    _app, client, _root = served
    status, payload = client.api_get(CALC_PATH)
    assert status == 405, payload
    # ...and the edit route is undisturbed
    status, _payload = client.api_post("/api/item/DEC-001/edit", {"op": "bogus"})
    assert status in (400, 422)


# ---------------------------------------------------------------- guards


def test_missing_text_is_400(served):
    _app, client, _root = served
    status, payload = client.api_post(CALC_PATH, {})
    assert status == 400
    assert payload == {"error": "text is required: the draft body as one string"}
    status, payload = client.api_post(CALC_PATH, {"text": 5})
    assert status == 400, payload
    status, payload = client.api_post(CALC_PATH, {"text": ["not", "a", "string"]})
    assert status == 400, payload
    # a JSON body that is not an object at all
    status, payload = client.api_post(CALC_PATH, "just a string")
    assert status == 400, payload


def test_a_non_object_fields_bag_is_400(served):
    _app, client, _root = served
    status, payload = client.api_post(CALC_PATH, {"text": DRAFT, "fields": [1, 2]})
    assert status == 400, payload
    assert "fields" in payload["error"]
    status, _payload = client.api_post(CALC_PATH, {"text": DRAFT, "fields": 5})
    assert status == 400


def test_a_fields_bag_is_validated_and_carried(served):
    # Scalars of any JSON shape are accepted and carried; DRAFT names no
    # field, so an undeclared bag changes no row (the consumption itself is
    # pinned by test_the_fields_bag_changes_the_rows below).
    _app, client, _root = served
    status, plain = calc(client, text=DRAFT)
    assert status == 200
    status, with_fields = calc(client, text=DRAFT, fields={"anything": 5, "n": "text"})
    assert status == 200, with_fields
    assert with_fields["rows"] == plain["rows"]
    status, empty = calc(client, text=DRAFT, fields={})
    assert status == 200 and empty["rows"] == plain["rows"]


def test_the_fields_bag_changes_the_rows(served):
    # The bag is consumed -- a reference of this item naming its OWN field
    # computes with the drafted value, not the saved one.
    _app, client, root = served
    text = "```calc\nU = DEC-001.$title | V\n```\n"
    status, plain = calc(client, text=text)
    assert status == 200, plain
    assert plain["rows"][0]["status"] == "error"
    assert "not a quantity" in plain["rows"][0]["message"]
    before = snapshot_tree(root)
    status, payload = calc(client, text=text, fields={"title": "3 V"})
    assert status == 200, payload
    assert snapshot_tree(root) == before, "a calc request wrote to the project"
    assert payload["rows"][0]["status"] == "ok"
    assert payload["rows"][0]["computed"] == "3 V"
    assert payload["rows"][0]["message"] == ""


def test_non_scalar_field_values_are_400(served):
    # Bag values mirror the set_field scalar rule -- collections and null have
    # no representation in the patcher, so the route refuses them.
    _app, client, _root = served
    for bag in ({"title": None}, {"title": {"a": 1}}, {"title": [1]}):
        status, payload = calc(client, text=DRAFT, fields=bag)
        assert status == 400, (bag, payload)
        assert "scalar" in payload["error"]
        assert set(payload) == {"error"}
    status, _payload = calc(
        client, text=DRAFT, fields={"n": 5, "b": True, "s": "text", "f": 1.5}
    )
    assert status == 200


def test_unknown_request_keys_are_ignored(served):
    _app, client, _root = served
    status, plain = calc(client, text=DRAFT)
    assert status == 200
    status, grown = client.api_post(
        CALC_PATH,
        {"text": DRAFT, "field_reference_mode": "on", "token_budget": 99},
    )
    assert status == 200, grown
    assert grown["rows"] == plain["rows"]


def test_an_unknown_item_is_404(served):
    _app, client, _root = served
    status, payload = calc(client, ref="DEC-999", text=DRAFT)
    assert status == 404
    assert "no item matches" in payload["error"]


def test_a_sealed_log_and_an_imported_item_are_403(tmp_path):
    # The write affordance rules answer here too: a body the author cannot
    # save is a body the preview does not evaluate.
    root = make_root(tmp_path)
    project = _build_at(root)
    build_mod.build(project, seal_write=True)
    assert list((root / ".refdes").glob("log-seal*.yaml")), "the fixture did not seal"
    upstream = {
        "title": "Platform",
        "version": "1.0",
        "items": [
            {
                "id": "IFC-001",
                "type": "decision",
                "fields": {"title": "Imported decision."},
                "links": {},
                "content_hash": "upstreamhash01",
            }
        ],
    }
    (root / "upstream.json").write_text(json.dumps(upstream), encoding="utf-8")
    with (root / "refdes-project.yaml").open("a", encoding="utf-8") as fh:
        fh.write("\nimports:\n  - name: platform\n    items: upstream.json\n")
    app = start(root)
    try:
        client = Client(app)
        _status, view = client.api_get("/api/item/IFC-001")
        assert view["external"] is True
        # the 400 shape guard runs before the 403 affordance guard, on a
        # body this route would refuse outright:
        status, payload = client.api_post("/api/item/LOG-001/calc", {})
        assert status == 400, (status, payload)  # missing text, not 403
        for ref, reason in (
            ("LOG-001", "sealed"),
            ("IFC-001", "imported"),
        ):
            status, payload = calc(client, ref=ref, text=DRAFT)
            assert status == 403, (ref, payload)
            assert reason in payload["error"], payload
            assert set(payload) == {"error"}
    finally:
        app.stop()


# ----------------------------------------------------------- inertness


def test_preview_requests_change_nothing_on_disk(served):
    _app, client, root = served
    before = snapshot_tree(root)
    for body in (
        {"text": DRAFT},
        {"text": DRAFT, "fields": {"title": "drafted"}},
        {"text": '```calc\nP = source("a.csv", "k") | W\n```\n'},
        {"text": "```calc\nV = NOWHERE-001.V\n```\n"},
        {"text": "```calc\nDup = 1 V\nDup = 2 V\n```\n"},
        {"text": ""},
    ):
        status, payload = client.api_post(CALC_PATH, body)
        assert status == 200, (body, payload)
    assert snapshot_tree(root) == before, "a preview request wrote to the project"


# ------------------------------------------------------------- revision


def test_the_revision_is_the_items_file_revision_not_the_projects(served):
    _app, client, root = served
    status, payload = calc(client, text=DRAFT)
    assert status == 200
    _status, view = client.api_get("/api/item/DEC-001")
    assert payload["revision"] == view["edit"]["file_revision"]
    assert payload["revision"] == sha256(decs_file(root))
    # Not the project-wide `/api/revision` revision: a string space the form
    # never holds.
    _status, project_wide = client.api_get("/api/revision")
    assert payload["revision"] != project_wide["revision"]


def test_the_revision_moves_when_the_file_moves(served):
    app, client, root = served
    _status, first = calc(client, text=DRAFT)
    assert first["revision"] == sha256(decs_file(root))
    with open(decs_file(root), "w", encoding="utf-8") as fh:
        fh.write(
            DECS.replace(
                "      Baseline prose.\n",
                "      ```calc\n      Vout = 1 V\n      ```\n",
            )
        )
    assert app.state.refresh() is True, "the fixture did not rebuild the model"
    _status, second = calc(client, text=DRAFT)
    assert second["revision"] == sha256(decs_file(root))
    assert second["revision"] != first["revision"]
    _status, view = client.api_get("/api/item/DEC-001")
    assert second["revision"] == view["edit"]["file_revision"]


# ------------------------------------------------------------- the cap


def test_the_cap_truncates_at_the_row_limit(served):
    # Exactly the limit: no `truncated`, all rows. One over: `truncated`,
    # the first 200 rows in source order.
    _app, client, _root = served

    def body(count):
        return "```calc\n" + "".join(f"A{i} = 1 V\n" for i in range(count)) + "```\n"

    status, payload = calc(client, text=body(200))
    assert status == 200 and len(payload["rows"]) == 200
    assert "truncated" not in payload, payload
    status, payload = calc(client, text=body(201))
    assert status == 200
    assert payload["truncated"] is True
    assert len(payload["rows"]) == 200
    assert payload["rows"][0]["name"] == "A0"
    assert payload["rows"][-1]["name"] == "A199"
    status, payload = calc(client, text=DRAFT)
    assert "truncated" not in payload, payload  # omitted, not false


def test_the_guards_run_in_a_fixed_order(served):
    # 400 shape before 404 target: a malformed request is rejected on its
    # body, not its ref (text -> fields -> _find_item -> edit_state).
    _app, client, _root = served
    status, payload = client.api_post("/api/item/DEC-999/calc", {"text": 5})
    assert status == 400, (status, payload)
    assert "text is required" in payload["error"]
    # 404 target before 403 affordance.
    status, payload = client.api_post("/api/item/NOPE-001/calc", {"text": DRAFT})
    assert status == 404, (status, payload)


# ---------------------------------------------------------------- oracle


def test_the_route_and_a_full_overlay_build_agree_on_every_row(served):
    _app, client, root = served
    status, payload = calc(client, text=DRAFT)
    assert status == 200
    indented = "".join("      " + line + "\n" for line in DRAFT.splitlines())
    overlay = DECS.replace("      Baseline prose.\n", indented)
    assert overlay != DECS
    built = loader.load_readonly(
        str(root / "refdes-project.yaml"),
        overlay={decs_file(root): overlay},
    )
    item = next(i for i in built.local_items if i.id == "DEC-001")
    rows = payload["rows"]
    assert len(rows) == len(item.calcs)
    for row, line in zip(rows, item.calcs):
        assert row["name"] == line.name
        assert row["expr"] == line.expression
        assert row["unit"] == line.annotation
        if row["status"] == "ok":
            assert row["computed"] == line.result
            assert row["message"] == ""
            assert line.error is None
        else:
            assert row["computed"] == ""
            assert row["message"] == line.error
    by_name = {r["name"]: r for r in rows}
    assert by_name["V_out"]["computed"] == item.calc_values["V_out"] == "24 V"
    err_diags = [
        d.message
        for d in built.diagnostics
        if d.item_id == "DEC-001"
        and d.level == "error"
        and d.message.startswith("calc ")
    ]
    assert err_diags == [
        f"calc {(r['name'] or r['expr'])!r}: {r['message']}"
        for r in rows
        if r["status"] == "error"
    ]
