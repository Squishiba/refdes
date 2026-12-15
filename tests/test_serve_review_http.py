"""HTTP route tests for `/api/review/template` and `/api/review/import`."""

from __future__ import annotations

import pytest
from conftest import write_project_config
from serve_support import Client, snapshot_tree

from refdes.serve.server import EditorApp

SCHEMA = """\
site:
  title: "Review HTTP test"
id:
  width: 3
boards:
  MAIN:
    label: Main board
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
      author: { type: text }
      tasks: { type: tasks, on_change: timeline }
"""

SAMPLE_YAML = """\
```yaml
summary: Schematic review of MAIN rev B
author: claude
board: MAIN
body: Checked buck converter layout.
tasks:
  - id: T-sw-loop
    severity: critical
    location: U3 / SW_NODE
    text: Tighten U3 switching return loop.
    state: open
```
"""


def _make_root(tmp_path):
    write_project_config(tmp_path, SCHEMA)
    items = tmp_path / "items"
    items.mkdir(exist_ok=True)
    (items / "decs.yaml").write_text(
        "defaults: { type: decision, board: MAIN }\nitems:\n"
        "  - id: DEC-MAIN-001\n    title: Buck regulator\n",
        encoding="utf-8",
        newline="\n",
    )
    return tmp_path


@pytest.fixture
def served(tmp_path):
    root = _make_root(tmp_path)
    app = EditorApp(str(root / "refdes-project.yaml"), poll_interval=60)
    app.start()
    try:
        yield app, Client(app), root
    finally:
        app.stop()


def test_review_template_and_import_round_trip(served):
    _app, client, root = served

    status, tpl = client.api_get("/api/review/template?board=MAIN")
    assert status == 200, tpl
    assert "DEC-MAIN-001" in tpl["prompt"]
    assert tpl["board"] == "MAIN"

    status, bad = client.api_get("/api/review/template?board=NOPE")
    assert status == 400, bad

    before = snapshot_tree(root)
    status, dry = client.api_post(
        "/api/review/import", {"text": SAMPLE_YAML, "board": "MAIN", "dry_run": True}
    )
    assert status == 200, dry
    assert dry["dry_run"] is True and dry["task_count"] == 1
    assert snapshot_tree(root) == before

    status, created = client.api_post(
        "/api/review/import", {"text": SAMPLE_YAML, "board": "MAIN", "dry_run": False}
    )
    assert status == 200, created
    assert created["dry_run"] is False and created["id"].startswith("LOG-")

    status, view = client.api_get(f"/api/item/{created['id']}")
    assert status == 200, view
    assert view["fields"]["summary"] == "Schematic review of MAIN rev B"


def test_review_import_guards_and_read_only(tmp_path):
    root = _make_root(tmp_path)
    app = EditorApp(str(root / "refdes-project.yaml"), poll_interval=60, read_only=True)
    app.start()
    try:
        client = Client(app)
        status, payload = client.api_post("/api/review/import", {"text": ""})
        assert status == 400, payload
        status, payload = client.api_post("/api/review/import", {"text": SAMPLE_YAML})
        assert status == 403, payload
        status, payload = client.api_post(
            "/api/review/import", {"text": "not: [valid", "dry_run": True}
        )
        assert status == 422, payload
    finally:
        app.stop()
