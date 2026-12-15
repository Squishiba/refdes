"""The LLM review workflow: `refdes review template` / `refdes review import`.

docs the shape of the loop: a prompt carrying the live item list goes out to
an LLM, a YAML block comes back, and the import lands it as one new `log`
entry whose `tasks:` rows are the findings. The assertions that matter are
the ones the loop can silently get wrong: the prompt lists the ids the model
is allowed to cite; the importer refuses every malformed shape loudly (an
LLM that invents a `findings:` key must not have its findings dropped); the
write is `create_item`'s transaction (planned id from the ledger, minted key,
nothing written on a dry run), and every task-row field -- including the
review metadata `severity`/`location`/`note` -- round-trips through the real
loader with zero errors.
"""

from __future__ import annotations

import io
import json
import os

import pytest
import yaml
from conftest import write_project_config

from refdes import cli as cli_mod
from refdes import loader, review

CONFIG = (
    "site: { title: Review test, out: _site }\n"
    "date_format: YYYY-MM-DD\n"
    "standard: { base: hardware, version: 3 }\n"
    "boards:\n"
    "  board-a: { label: Board A }\n"
)

LOGS = (
    "defaults: { type: log, board: board-a }\n"
    "items:\n"
    "  - id: LOG-001\n"
    "    summary: Chose the buck regulator\n"
    "    date: 2026-12-01\n"
    "  - id: LOG-002\n"
    "    summary: Thermal numbers\n"
    "    date: 2026-12-02\n"
)

REVIEW_YAML = """\
summary: Review of the power rail
author: claude
date: 2026-12-10
body: |
  Checked the buck selection notes.
  Two findings.
tags: [review, power]
tasks:
  - text: Fix the decoupling note in [[LOG-001]].
    severity: major
    location: items/logs.yaml
  - id: T-thermal
    text: Recheck the thermal margin in [[LOG-002]].
    state: open
    severity: minor
    note: use 55C ambient
"""


@pytest.fixture
def review_project(tmp_path):
    write_project_config(tmp_path, CONFIG)
    items = tmp_path / "items"
    items.mkdir()
    (items / "logs.yaml").write_text(LOGS, encoding="utf-8", newline="")
    return tmp_path


def _load(root):
    return loader.load_readonly(os.path.join(str(root), "refdes-project.yaml"))


def _tree(root) -> dict:
    """Every file under `root` as {relpath: bytes} -- the disk-untouched
    proof compares this, not mtimes. The project write lockfile is the one
    file the lock machinery may create on any run that takes it; it is not
    project content, and a dry run is asserted to take no locks at all."""
    seen = {}
    for dirpath, _dirs, files in os.walk(str(root)):
        for name in files:
            if name == ".refdes-write.lock":
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, str(root)).replace(os.sep, "/")
            with open(path, "rb") as fh:
                seen[rel] = fh.read()
    return seen


# ------------------------------------------------------------------ template


def test_template_prompt_lists_live_items_and_rules(review_project):
    tpl = review.build_review_template(_load(review_project))
    assert tpl["item_count"] == 2
    assert "LOG-001 (log): Chose the buck regulator" in tpl["prompt"]
    assert "LOG-002 (log): Thermal numbers" in tpl["prompt"]
    for severity in review.REVIEW_SEVERITIES:
        assert severity in tpl["prompt"]
    assert "open | done | dropped" in tpl["prompt"]
    assert "refdes review import" in tpl["prompt"]
    # The skeleton must be a valid instance of the shape the importer reads.
    parsed = yaml.safe_load(tpl["yaml_skeleton"])
    assert parsed["summary"] and parsed["tasks"]
    # JSON-shape keys (the --json door and the future HTTP route).
    assert set(tpl) == {
        "prompt",
        "yaml_skeleton",
        "board",
        "workspace",
        "boards",
        "workspaces",
        "item_count",
    }
    assert tpl["boards"] == ["board-a"]
    assert tpl["workspaces"] == []
    assert tpl["board"] is None and tpl["workspace"] is None


def test_template_scopes_to_board(review_project):
    tpl = review.build_review_template(_load(review_project), board="board-a")
    assert tpl["item_count"] == 2
    assert tpl["board"] == "board-a"
    assert "scoped to board board-a" in tpl["prompt"]
    assert tpl["yaml_skeleton"].count("board-a") == 1


def test_template_unknown_board_and_workspace_name_the_known_ones(review_project):
    project = _load(review_project)
    with pytest.raises(review.ReviewError) as excinfo:
        review.build_review_template(project, board="nope")
    text = str(excinfo.value)
    assert "unknown board 'nope'" in text
    assert "board-a" in text  # the error names what the project does declare
    # No workspaces: registry -> any value is accepted (the loader's own
    # board/workspace lint stays the authority for a project that declares
    # nothing).
    assert review.build_review_template(project, workspace="anything")["board"] is None


# -------------------------------------------------------------------- parsing


def test_parse_plain_yaml_normalizes_and_defaults():
    parsed = review.parse_review_yaml(REVIEW_YAML)
    assert parsed["summary"] == "Review of the power rail"
    assert parsed["author"] == "claude"
    assert parsed["date"] == "2026-12-10"
    assert parsed["tags"] == ["review", "power"]
    assert parsed["body"].startswith("Checked the buck")
    first, second = parsed["tasks"]
    assert first["id"] == "T-1"  # auto-numbered when omitted
    assert first["state"] == "open"  # default
    assert first["severity"] == "major"
    assert first["location"] == "items/logs.yaml"
    assert second["id"] == "T-thermal"
    assert second["note"] == "use 55C ambient"
    assert "note" not in first


def test_parse_strips_markdown_fences():
    fenced = "```yaml\n" + REVIEW_YAML + "```\n"
    assert review.parse_review_yaml(fenced) == review.parse_review_yaml(REVIEW_YAML)
    bare = "```\n" + REVIEW_YAML + "```"
    assert review.parse_review_yaml(bare) == review.parse_review_yaml(REVIEW_YAML)
    # A fence inside the body is content, not a wrapper: nothing is eaten.
    with_body = REVIEW_YAML  # body has no fence; a mid-document fence stays put
    wrapped = with_body.replace(
        "body: |\n", "body: |\n  ```\n  quoted\n  ```\n"
    )
    parsed = review.parse_review_yaml(wrapped)
    assert "quoted" in parsed["body"]


def test_parse_accepts_single_element_list_and_date_objects():
    entry = yaml.safe_load(REVIEW_YAML)
    parsed = review.parse_review_yaml(yaml.safe_dump([entry], sort_keys=False))
    assert parsed["summary"] == "Review of the power rail"
    assert parsed["date"] == "2026-12-10"  # datetime.date -> ISO string
    with pytest.raises(review.ReviewError) as excinfo:
        review.parse_review_yaml(yaml.safe_dump([entry, entry]))
    assert "exactly one entry" in str(excinfo.value)


def test_parse_refuses_every_malformed_shape_loudly():
    cases = {
        "missing summary": "tasks:\n  - text: do it\n",
        "missing tasks": "summary: Nothing to import\n",
        "empty tasks": "summary: Empty\ntasks: []\n",
        "bad severity": "summary: S\ntasks:\n  - text: t\n    severity: blockout\n",
        "bad state": "summary: S\ntasks:\n  - text: t\n    state: closed\n",
        "duplicate id": (
            "summary: S\ntasks:\n  - id: T-1\n    text: t\n  - id: T-1\n    text: u\n"
        ),
        "unknown top key": "summary: S\nfindings: []\ntasks:\n  - text: t\n",
        "unknown task key": "summary: S\ntasks:\n  - text: t\n    priority: high\n",
        "non-mapping row": "summary: S\ntasks:\n  - just a string\n",
        "row missing text": "summary: S\ntasks:\n  - state: open\n",
    }
    for label, raw in cases.items():
        with pytest.raises(review.ReviewError) as excinfo:
            review.parse_review_yaml(raw)
        assert str(excinfo.value), label

    with pytest.raises(review.ReviewError) as excinfo:
        review.parse_review_yaml("summary: [unclosed\n")
    assert "not valid YAML" in str(excinfo.value)

    # Every problem at once: two bad rows report both, not one per round trip.
    both = "summary: S\ntasks:\n  - text: t\n    severity: red\n  - text: u\n    state: closed\n"
    with pytest.raises(review.ReviewError) as excinfo:
        review.parse_review_yaml(both)
    assert len(excinfo.value.errors) == 2


def test_parse_generated_id_collision_is_refused():
    raw = (
        "summary: S\ntasks:\n"
        "  - id: T-2\n    text: explicit\n"
        "  - text: generated as T-2\n"
    )
    with pytest.raises(review.ReviewError) as excinfo:
        review.parse_review_yaml(raw)
    assert "already used" in str(excinfo.value)


def test_template_workspace_scoping_and_unknown_workspace(tmp_path):
    write_project_config(
        tmp_path,
        "site: { title: WS review }\n"
        "standard: { base: hardware, version: 3 }\n"
        "workspaces:\n"
        "  ws-a: { label: WS A }\n",
    )
    items = tmp_path / "items"
    items.mkdir()
    (items / "logs.md").write_text(
        "---\nid: LOG-001\ntype: log\nworkspace: ws-a\nsummary: WS entry.\n---\n",
        encoding="utf-8",
        newline="",
    )
    project = _load(tmp_path)
    tpl = review.build_review_template(project, workspace="ws-a")
    assert tpl["item_count"] == 1
    assert tpl["workspaces"] == ["ws-a"]
    with pytest.raises(review.ReviewError) as excinfo:
        review.build_review_template(project, workspace="nope")
    assert "unknown workspace 'nope'" in str(excinfo.value)
    assert "ws-a" in str(excinfo.value)


def test_template_caps_the_context_listing(tmp_path):
    write_project_config(
        tmp_path,
        "site: { title: Big review }\nstandard: { base: hardware, version: 3 }\n",
    )
    items = tmp_path / "items"
    items.mkdir()
    rows = "".join(
        f"  - id: LOG-{n:03d}\n    summary: Entry {n}\n"
        for n in range(1, review.CONTEXT_ITEM_CAP + 6)
    )
    (items / "logs.yaml").write_text(
        f"defaults: {{ type: log }}\nitems:\n{rows}", encoding="utf-8", newline=""
    )
    tpl = review.build_review_template(_load(tmp_path))
    assert tpl["item_count"] == review.CONTEXT_ITEM_CAP + 5
    assert "5 more item(s) not listed" in tpl["prompt"]


# --------------------------------------------------------------------- import


def test_import_dry_run_touches_nothing(review_project):
    before = _tree(review_project)
    result = review.import_review(str(review_project), REVIEW_YAML, dry_run=True)
    assert result["dry_run"] is True
    assert result["id"] == "LOG-003"
    assert result["destination"] == "items/logs.yaml"
    assert result["task_count"] == 2
    assert result["tasks"][1]["id"] == "T-thermal"
    assert _tree(review_project) == before  # the ledger included


def test_import_writes_a_round_tripping_log_entry(review_project):
    result = review.import_review(str(review_project), REVIEW_YAML)
    assert result["dry_run"] is False
    assert result["id"] == "LOG-003"
    assert len(result["key"]) == 11
    assert result["destination"] == "items/logs.yaml"

    project = _load(review_project)
    assert [d for d in project.diagnostics if d.level == "error"] == []
    item = project.item_by_id("LOG-003")
    assert item is not None
    assert item.key == result["key"]
    assert item.type == "log"
    assert item.board == "board-a"
    assert item.fields["summary"] == "Review of the power rail"
    assert item.fields["author"] == "claude"
    assert item.fields["date"] == "2026-12-10"
    assert "Checked the buck selection notes." in item.body
    # hardware@3's log declares a `tags` field, so tags land as the field.
    assert item.fields["tags"] == ["review", "power"]
    tasks = item.fields["tasks"]
    assert [row["id"] for row in tasks] == ["T-1", "T-thermal"]
    assert tasks[0]["severity"] == "major"
    assert tasks[0]["location"] == "items/logs.yaml"
    assert tasks[0]["state"] == "open"
    assert tasks[1]["note"] == "use 55C ambient"
    assert tasks[1]["state"] == "open"

    # A second review mints the next id, not a reuse of the first.
    second = review.import_review(
        str(review_project),
        "summary: Second review\ntasks:\n  - text: tidy\n",
    )
    assert second["id"] == "LOG-004"
    assert second["key"] != result["key"]
    project = _load(review_project)
    assert [d for d in project.diagnostics if d.level == "error"] == []


def test_import_markdown_destination_carries_the_prose_body(review_project):
    result = review.import_review(
        str(review_project), REVIEW_YAML, dest="items/reviews.md"
    )
    text = (review_project / "items" / "reviews.md").read_text(encoding="utf-8")
    assert text.startswith("---\nid: LOG-003\n")
    assert "type: log" in text
    assert "Checked the buck selection notes." in text
    project = _load(review_project)
    assert [d for d in project.diagnostics if d.level == "error"] == []
    item = project.item_by_id(result["id"])
    assert "Checked the buck selection notes." in item.body

    # The next import appends: every byte of the first entry survives.
    before = text
    second = review.import_review(
        str(review_project),
        "summary: Second review\ntasks:\n  - text: tidy\n",
        dest="items/reviews.md",
    )
    assert second["id"] == "LOG-004"
    after = (review_project / "items" / "reviews.md").read_text(encoding="utf-8")
    assert after.startswith(before)


def test_import_folds_tags_into_the_body_when_the_type_has_no_tags_field(tmp_path):
    write_project_config(
        tmp_path,
        "site: { title: No tags }\n"
        "types:\n"
        "  log:\n"
        "    prefix: LOG\n"
        "    fields:\n"
        "      date: { type: date }\n"
        "      summary: { type: text, required: true }\n"
        "      tasks: { type: tasks }\n",
    )
    result = review.import_review(
        str(tmp_path),
        "summary: Tagged review\ntags: [alpha, beta]\n"
        "body: The narrative.\ntasks:\n  - text: tidy\n",
    )
    project = _load(tmp_path)
    assert [d for d in project.diagnostics if d.level == "error"] == []
    item = project.item_by_id(result["id"])
    assert "The narrative." in item.body
    assert "Tags: alpha, beta" in item.body  # lossless: visible, not dropped


def test_import_board_override_and_destination_errors(review_project):
    raw = "summary: Scoped review\ntasks:\n  - text: tidy\n"
    result = review.import_review(str(review_project), raw, board="board-a")
    project = _load(review_project)
    assert project.item_by_id(result["id"]).board == "board-a"

    before = _tree(review_project)
    with pytest.raises(review.ReviewError) as excinfo:
        review.import_review(str(review_project), raw, dest="elsewhere/logs.md")
    assert "under items/" in str(excinfo.value)
    assert _tree(review_project) == before  # a refused destination writes nothing


def test_import_refuses_a_project_without_a_log_type(tmp_path):
    write_project_config(
        tmp_path,
        "site: { title: No logs }\n"
        "types:\n  part:\n    prefix: PART\n    fields:\n      name: { type: text }\n",
    )
    with pytest.raises(review.ReviewError) as excinfo:
        review.import_review(
            str(tmp_path), "summary: S\ntasks:\n  - text: t\n"
        )
    assert "no item type 'log'" in str(excinfo.value)


def test_import_gate_refuses_an_invalid_status(review_project):
    before = _tree(review_project)
    with pytest.raises(review.ReviewError) as excinfo:
        review.import_review(
            str(review_project),
            "summary: S\nstatus: not-a-status\ntasks:\n  - text: t\n",
        )
    assert "status" in str(excinfo.value)
    assert _tree(review_project) == before  # the gate ran before a byte landed


# ----------------------------------------------------------------------- CLI


def _cli(monkeypatch, root, argv, stdin_text: str | None = None):
    monkeypatch.chdir(str(root))
    if stdin_text is not None:
        monkeypatch.setattr("sys.stdin", io.StringIO(stdin_text))
    return cli_mod.main(argv)


def test_cli_template_text_and_json(review_project, capsys, monkeypatch):
    assert _cli(monkeypatch, review_project, ["review", "template"]) == 0
    out = capsys.readouterr().out
    assert "LOG-001 (log): Chose the buck regulator" in out

    assert _cli(monkeypatch, review_project, ["review", "template", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["item_count"] == 2
    assert payload["boards"] == ["board-a"]


def test_cli_template_unknown_board_exits_2(review_project, capsys, monkeypatch):
    assert _cli(monkeypatch, review_project, ["review", "template", "--board", "nope"]) == 2
    assert "unknown board" in capsys.readouterr().err


def test_cli_import_dry_then_real_then_stdin(review_project, capsys, monkeypatch):
    review_file = review_project / "review.yaml"
    review_file.write_text(REVIEW_YAML, encoding="utf-8", newline="")

    before = _tree(review_project)
    assert _cli(monkeypatch, review_project, ["review", "import", "review.yaml", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "LOG-003" in out
    assert "would create" in out
    assert _tree(review_project) == before  # the dry run wrote nothing

    assert _cli(monkeypatch, review_project, ["review", "import", "review.yaml", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["id"] == "LOG-003"  # the planned id is the id the entry gets
    assert result["key"]

    assert _cli(monkeypatch, review_project, ["review", "import", "-"], stdin_text=REVIEW_YAML) == 0
    out = capsys.readouterr().out
    assert "LOG-004" in out


def test_cli_import_reports_every_validation_error(review_project, capsys, monkeypatch):
    review_file = review_project / "review.yaml"
    review_file.write_text(
        "tasks:\n  - text: t\n    severity: red\n", encoding="utf-8", newline=""
    )
    assert _cli(monkeypatch, review_project, ["review", "import", "review.yaml"]) == 2
    err = capsys.readouterr().err
    assert "summary" in err
    assert "severity" in err
