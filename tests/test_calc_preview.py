"""The live editor's read-only calc preview pass: `build.preview_calcs`.

The route is the pass's only caller, so the unit tests are the contract:
status/message parity with the real build (the panel teaches `refdes check`'s
vocabulary, never a second one), `computed` at the project's sigfigs, exact
0-based line indices in `body_text` coordinates, the 200-row cap, the fields
bag's consumed posture (the edited item's own field refs read the draft
overlaid on the saved fields; cross-item refs read saved), and the property
the whole read-only design rests on -- the pass leaves the project, every
item, and the disk untouched. The fidelity pin is the oracle test: the same
text through `loader.load_readonly(overlay=...)` (a real full build) must
agree with the narrow pass row for row.
"""

from __future__ import annotations

from conftest import write_project_config

from refdes import build as build_mod
from refdes import cli as cli_mod
from refdes import loader, parse
from refdes.schema import load_project

CONFIG = (
    "site: { title: T, out: _site }\n"
    "sigfigs: 4\n"
    "types:\n"
    "  decision:\n"
    "    prefix: DEC\n"
    "    fields:\n"
    "      citations: { type: citations, on_change: invalidate }\n"
    "  req:\n"
    "    prefix: REQ\n"
    "    fields: {}\n"
)
CSV = "key,value,note\nrail_load,1.85,mW budget\n"


def _setup(tmp_path, *, config=CONFIG, dec_body="Baseline.\n", dec_cite=False):
    write_project_config(tmp_path, config)
    (tmp_path / "analysis").mkdir(exist_ok=True)
    (tmp_path / "analysis" / "budget.csv").write_text(CSV, encoding="utf-8", newline="")
    items = tmp_path / "items"
    items.mkdir(exist_ok=True)
    cite = "citations:\n  - path: analysis/budget.csv\n" if dec_cite else ""
    (items / "dec.md").write_text(
        f"---\nid: DEC-001\ntype: decision\n{cite}---\n\n{dec_body}", encoding="utf-8"
    )
    (items / "src.md").write_text(
        "---\nid: REQ-001\ntype: req\n---\n\n```calc\nV_in = 5.1 V\n```\n",
        encoding="utf-8",
    )
    return tmp_path


def _build(tmp_path, **kw):
    _setup(tmp_path, **kw)
    project = load_project(config_path=str(tmp_path / "refdes-project.yaml"))
    parse.load_items(project)
    build_mod.build(project)
    return project


def _dec(project):
    return next(item for item in project.local_items if item.id == "DEC-001")


def _preview(project, text, **kw):
    return build_mod.preview_calcs(project, _dec(project), text, **kw)


ROW_KEYS = {"line", "name", "expr", "unit", "status", "computed", "message"}


# ------------------------------------------------------- the row contract


def test_multiline_block_units_comments_blank_lines_and_exact_line_indices(tmp_path):
    text = (
        "Intro prose\n"
        "```calc\n"
        "V_out = 12 V * 2 | V   # peak\n"
        "\n"
        "# full-line comment\n"
        "P_out = V_out * 1 A | W\n"
        "```\n"
    )
    rows, truncated = _preview(_build(tmp_path), text)
    assert truncated is False
    assert all(set(row) == ROW_KEYS for row in rows)
    assert rows == [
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
            "line": 5,
            "name": "P_out",
            "expr": "V_out * 1 A",
            "unit": "W",
            "status": "ok",
            "computed": "24 W",
            "message": "",
        },
    ]


def test_tilde_calc_fence_and_multi_block_env_sharing(tmp_path):
    text = (
        "intro\n"
        "~~~yaml\n"
        "not: calc\n"
        "~~~\n"
        "```calc\n"
        "K = 2 V\n"
        "```\n"
        "prose\n"
        "~~~calc\n"
        "Out = K * 3 | V\n"
        "~~~\n"
    )
    rows, truncated = _preview(_build(tmp_path), text)
    assert truncated is False
    assert [row["line"] for row in rows] == [5, 9]
    assert [row["name"] for row in rows] == ["K", "Out"]
    assert rows[1]["status"] == "ok" and rows[1]["computed"] == "6 V"
    # Exact line indices even after an unrelated fence earlier in the body.
    text2 = "intro\n```yaml\nid: X\n```\n```calc\nA = 1 V\n```\n"
    rows2, _ = _preview(_build(tmp_path), text2)
    assert [row["line"] for row in rows2] == [5]


def test_non_calc_fences_are_ignored(tmp_path):
    text = (
        "```yaml\nA = 1 V\n```\n"
        "~~~\nB = 2 V\n~~~\n"
        "```\nC = 3 V\n```\n"
        "```python\nD = 4 V\n```\n"
    )
    rows, truncated = _preview(_build(tmp_path), text)
    assert rows == [] and truncated is False
    assert _preview(_build(tmp_path), "") == ([], False)


def test_duplicate_name_across_blocks_is_an_error_with_body_lines(tmp_path):
    text = (
        "```calc\n"
        "I = 2 A\n"
        "```\n"
        "text\n"
        "```calc\n"
        "I = 3 A\n"
        "```\n"
    )
    rows, _ = _preview(_build(tmp_path), text)
    assert len(rows) == 2
    assert rows[0]["status"] == "ok" and rows[0]["line"] == 1
    assert rows[0]["computed"] == "2 A"
    assert rows[1]["line"] == 5 and rows[1]["status"] == "error"
    assert rows[1]["name"] == "I" and rows[1]["expr"] == "3 A"
    assert rows[1]["computed"] == ""
    assert "'I' is assigned twice" in rows[1]["message"]
    assert "first at line 2, again at line 6" in rows[1]["message"]


def test_syntax_and_domain_errors(tmp_path):
    text = (
        "```calc\n"
        "BROKEN =\n"
        "Sqrt = sqrt(-1)\n"
        "Units = 2 V + 3 A\n"
        "```\n"
    )
    rows, _ = _preview(_build(tmp_path), text)
    assert len(rows) == 3
    parse_row, sqrt_row, units_row = rows
    assert parse_row["line"] == 1
    assert parse_row["name"] == ""
    assert parse_row["expr"] == "BROKEN ="
    assert parse_row["status"] == "error"
    assert parse_row["computed"] == ""
    assert "expected an assignment" in parse_row["message"]
    assert sqrt_row["status"] == "error" and sqrt_row["message"]
    assert "real" in sqrt_row["message"]
    assert units_row["status"] == "error" and units_row["computed"] == ""
    assert "cannot add" in units_row["message"]


def test_computed_uses_project_sigfigs(tmp_path):
    text = "```calc\nVout = 2.218 V * 2 | V\n```\n"
    project = _build(tmp_path, config=CONFIG.replace("sigfigs: 4", "sigfigs: 3"))
    rows, _ = _preview(project, text)
    assert rows[0]["computed"] == "4.44 V"
    default_root = tmp_path / "default"
    default_root.mkdir()
    default = _build(default_root)
    rows, _ = _preview(default, text)
    assert rows[0]["computed"] == "4.436 V"


# ---------------------------------------------------- refs, sources, fields


def test_cross_item_reference_evaluates_from_the_snapshot(tmp_path):
    rows, _ = _preview(_build(tmp_path), "```calc\nVref = REQ-001.V_in\n```\n")
    assert rows[0]["status"] == "ok"
    assert rows[0]["computed"] == "5.1 V"
    assert rows[0]["expr"] == "REQ-001.V_in"
    assert rows[0]["unit"] == ""


def test_source_refusal_message_is_the_builds(tmp_path):
    rows, _ = _preview(
        _build(tmp_path),
        '```calc\nP = source("analysis/budget.csv", "rail_load") | W\n```\n',
    )
    assert rows[0]["status"] == "error"
    assert "does not cite" in rows[0]["message"]
    assert rows[0]["message"].startswith("source(")


def test_source_cited_but_unpinned_carries_the_fetch_advice(tmp_path):
    project = _build(tmp_path, dec_cite=True)
    rows, _ = _preview(
        project,
        '```calc\nP = source("analysis/budget.csv", "rail_load") | W\n```\n',
    )
    assert rows[0]["status"] == "error"
    assert "has no locked value" in rows[0]["message"]
    assert "refdes fetch --path analysis/budget.csv" in rows[0]["message"]


def test_source_cited_and_pinned_computes(tmp_path):
    body = '```calc\nP = source("analysis/budget.csv", "rail_load") | W\n```\n'
    _build(tmp_path, dec_cite=True, dec_body=body)
    assert cli_mod.main(
        ["-c", str(tmp_path / "refdes-project.yaml"), "fetch"]
    ) == 0
    project = load_project(config_path=str(tmp_path / "refdes-project.yaml"))
    parse.load_items(project)
    build_mod.build(project)
    rows, _ = _preview(project, body)
    assert rows[0]["status"] == "ok"
    assert rows[0]["computed"] == "1.85 W"


FIELD_CONFIG = (
    "site: { title: T, out: _site }\n"
    "sigfigs: 4\n"
    "types:\n"
    "  decision:\n"
    "    prefix: DEC\n"
    "    fields:\n"
    "      rds_on: { type: text }\n"
    "      limit: { type: text }\n"
    "      V_in: { type: text }\n"
    "      blank: { type: text }\n"
    "      tags: { type: list }\n"
    "      rds-on: { type: text }\n"
    "  req:\n"
    "    prefix: REQ\n"
    "    fields:\n"
    "      V_in: { type: text }\n"
    "      limit: { type: text }\n"
)


def _setup_fields(tmp_path):
    write_project_config(tmp_path, FIELD_CONFIG)
    items = tmp_path / "items"
    items.mkdir()
    (items / "dec.md").write_text(
        "---\nid: DEC-001\ntype: decision\nrds_on: 18 mohm\nlimit: 5 V\n"
        "---\n\nBaseline.\n",
        encoding="utf-8",
    )
    (items / "req.md").write_text(
        "---\nid: REQ-001\ntype: req\nV_in: 3.3 V\n---\n\n"
        "```calc\nV_in = 5.1 V\n```\n",
        encoding="utf-8",
    )
    project = load_project(config_path=str(tmp_path / "refdes-project.yaml"))
    parse.load_items(project)
    build_mod.build(project)
    return project


def _preview_dec(project, text, **kw):
    item = next(i for i in project.local_items if i.id == "DEC-001")
    return build_mod.preview_calcs(project, item, text, **kw)


def test_own_field_ref_reads_the_draft_bag(tmp_path):
    project = _setup_fields(tmp_path)
    text = "```calc\nRds = DEC-001.$rds_on | mohm\n```\n"
    rows, _ = _preview_dec(project, text)
    assert rows[0]["status"] == "ok" and rows[0]["computed"] == "18 m\u03a9"
    rows, _ = _preview_dec(project, text, fields={"rds_on": "20 mohm"})
    assert rows[0]["status"] == "ok"
    assert rows[0]["computed"] == "20 m\u03a9"
    assert rows[0]["message"] == ""


def test_draft_only_value_feeds_a_blank_field_and_cleared_is_empty_error(tmp_path):
    project = _setup_fields(tmp_path)
    text = "```calc\nB = DEC-001.$blank | V\n```\n"
    saved, _ = _preview_dec(project, text)
    assert saved[0]["status"] == "error"
    assert "is empty -- give it a quantity" in saved[0]["message"]
    rows, _ = _preview_dec(project, text, fields={"blank": "3 V"})
    assert rows[0]["status"] == "ok" and rows[0]["computed"] == "3 V"

    own = "```calc\nRds = DEC-001.$rds_on | mohm\n```\n"
    for cleared in ("", "   "):
        rows, _ = _preview_dec(project, own, fields={"rds_on": cleared})
        assert rows[0]["status"] == "error"
        assert "'rds_on' is empty -- give it a quantity" in rows[0]["message"]


def test_non_quantity_draft_field_and_unit_assertion(tmp_path):
    project = _setup_fields(tmp_path)
    rows, _ = _preview_dec(
        project,
        "```calc\nRds = DEC-001.$rds_on | mohm\n```\n",
        fields={"rds_on": "approved"},
    )
    assert rows[0]["status"] == "error"
    assert "'rds_on' is 'approved', not a quantity" in rows[0]["message"]

    rows, _ = _preview_dec(
        project,
        "```calc\nL = DEC-001.$limit | V\n```\n",
        fields={"limit": "18 mohm"},
    )
    assert rows[0]["status"] == "error"
    assert "declared as V" in rows[0]["message"]


def test_hyphenated_field_error_lists_declared_fields(tmp_path):
    project = _setup_fields(tmp_path)
    rows, _ = _preview_dec(
        project, "```calc\nR = DEC-001.$rds-on | mohm\n```\n"
    )
    assert rows[0]["status"] == "error"
    assert "cannot be referenced with $" in rows[0]["message"]
    assert "the item type declares: V_in, blank, limit, rds_on, tags" in (
        rows[0]["message"]
    )


def test_cross_item_field_ref_reads_the_saved_target(tmp_path):
    project = _setup_fields(tmp_path)
    rows, _ = _preview_dec(
        project,
        "```calc\nV = REQ-001.$V_in | V\n```\n",
        fields={"V_in": "99 V"},
    )
    assert rows[0]["status"] == "ok"
    assert rows[0]["computed"] == "3.3 V"


def test_collision_reference_computes_the_calc_value_silently(tmp_path):
    project = _setup_fields(tmp_path)
    rows, _ = _preview_dec(
        project,
        "```calc\nV = REQ-001.V_in\n```\n",
        fields={"V_in": "7.7 V"},
    )
    assert rows[0]["status"] == "ok"
    assert rows[0]["computed"] == "5.1 V"
    assert rows[0]["message"] == ""


def test_undeclared_bag_keys_are_ignored_and_the_bag_mutates_nothing(tmp_path):
    project = _setup_fields(tmp_path)
    dec = next(i for i in project.local_items if i.id == "DEC-001")
    saved_fields = dict(dec.fields)
    diags_before = list(project.diagnostics)
    text = "```calc\nRds = DEC-001.$rds_on | mohm\n```\n"
    plain, _ = _preview_dec(project, text)
    assert _preview_dec(project, text, fields={"nope": "5 V", "id": "X"}) == (
        plain,
        False,
    )
    for _ in range(3):
        _preview_dec(project, text, fields={"rds_on": "20 mohm", "blank": "1 V"})
    assert dec.fields == saved_fields
    assert project.diagnostics == diags_before


def test_warnings_are_not_surfaced(tmp_path):
    rows, _ = _preview(
        _build(tmp_path), "```calc\nA = 0.5 A * 2\n```\n"
    )
    assert rows[0]["status"] == "ok"
    assert rows[0]["computed"] == "1 A"
    assert rows[0]["message"] == ""


# -------------------------------------------------------------- the guards


def test_cap_stops_at_row_limit_and_reports_truncation(tmp_path):
    project = _build(tmp_path)
    assert build_mod.PREVIEW_SPAN_LIMIT == 200

    exact = "```calc\n" + "".join(f"A{i} = 1 V\n" for i in range(200)) + "```\n"
    rows, truncated = _preview(project, exact)
    assert len(rows) == 200
    assert rows[0]["name"] == "A0" and rows[-1]["name"] == "A199"
    assert truncated is False

    over = "```calc\n" + "".join(f"A{i} = 1 V\n" for i in range(201)) + "```\n"
    rows, truncated = _preview(project, over)
    assert len(rows) == 200
    assert rows[0]["name"] == "A0" and rows[-1]["name"] == "A199"
    assert truncated is True


def test_preview_mutates_nothing(tmp_path):
    project = _build(tmp_path, dec_cite=True)
    text = (
        "```calc\n"
        "K = 2 V\n"
        "Bad = 2 V + 3 A\n"
        "```\n"
        "```calc\n"
        "Vref = REQ-001.V_in\n"
        "Dup = K\n"
        "Dup = K\n"
        "```\n"
        "```calc\n"
        'P = source("analysis/budget.csv", "rail_load") | W\n'
        "```\n"
    )

    def state():
        items = tuple(
            (
                item.id,
                tuple(
                    sorted(
                        (name, str(value))
                        for name, value in (getattr(item, "_env", {}) or {}).items()
                    )
                ),
                tuple(sorted(item.calc_values.items())),
                len(item.calcs),
                tuple(getattr(item, "_source_uses", [])),
                getattr(item, "_calc_failed", None),
            )
            for item in project.local_items
        )
        diags = tuple(
            (d.level, d.message, d.file, d.line, d.item_id)
            for d in project.diagnostics
        )
        lock = getattr(project, "_source_lock", "<none>")
        return items, diags, lock

    files_before = {
        path.name: path.read_bytes() for path in (tmp_path / "items").glob("*")
    }
    before = state()
    for _ in range(10):
        rows, truncated = _preview(project, text)
    assert state() == before
    assert {
        path.name: path.read_bytes() for path in (tmp_path / "items").glob("*")
    } == files_before
    assert len(rows) >= 4 and truncated is False


# ------------------------------------------------------- build-fidelity oracle

ORACLE_DRAFT = (
    "Intro\n"
    "```calc\n"
    "Vout = 2.218 V * 2 | V\n"
    "Bad = 2 V + 3 A\n"
    "```\n"
    "```calc\n"
    "Vref = REQ-001.V_in\n"
    'P = source("analysis/budget.csv", "rail_load") | W\n'
    "```\n"
)


def test_preview_agrees_with_a_full_overlay_build_row_for_row(tmp_path):
    project = _build(tmp_path)
    rows, truncated = _preview(project, ORACLE_DRAFT)
    assert truncated is False
    overlay = (
        "---\nid: DEC-001\ntype: decision\n---\n\n" + ORACLE_DRAFT
    )
    built = loader.load_readonly(
        str(tmp_path / "refdes-project.yaml"),
        overlay={str(tmp_path / "items" / "dec.md"): overlay},
    )
    item = next(i for i in built.local_items if i.id == "DEC-001")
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
    assert by_name["Vout"]["computed"] == item.calc_values["Vout"] == "4.436 V"
    assert by_name["Vref"]["computed"] == item.calc_values["Vref"] == "5.1 V"
    err_diags = [
        d.message
        for d in built.diagnostics
        if d.item_id == "DEC-001" and d.level == "error"
        and d.message.startswith("calc ")
    ]
    assert err_diags == [
        "calc 'Bad': cannot add V and A \u2014 the units do not match",
        (
            "calc 'P': source('analysis/budget.csv', 'rail_load'): DEC-001 does "
            "not cite 'analysis/budget.csv'; add it to this item's citations: "
            "(a citation on another item does not authorize this one)"
        ),
    ]
