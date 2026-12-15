"""Solve-for-an-unknown calc lines: `NAME = ? expr = target over lo .. hi`.

The shape and the range symbol (`…`, ASCII alias `..`) are the owner's decision
of 2026-10-17 recorded in docs/design/inline-calc-later.md, "One-unknown solving
and E-series"; the solver is the pure-Python bisection in `refdes.calc_solve`,
and the line is parsed in `calc.evaluate_block` and returns an ordinary
`CalcOutcome`, so every test below is the contract for a row that flows through
the item's calc table, `{{name}}`, the preview route and the hash by paths it
already used.

The divider example is the design draft's, written `10 kohm/Rbot`: the lexer
reads a bare unit run straight after a number, and a unit run may contain `/`,
so a run naming the unknown is split at its `/` before it is evaluated. The
first test pins that, because it is the example the design names.
"""

from __future__ import annotations

import pytest
from conftest import write_project_config

from refdes import build as build_mod
from refdes import calc, calc_solve, parse
from refdes.schema import load_project

DIVIDER = "Rbot = ? 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V over 1 kohm .. 1 Mohm"


# --------------------------------------------------------------------- the solver


def test_the_design_drafts_divider_example_lands_on_3_2_kohm():
    env: dict = {}
    outcomes = calc.evaluate_block(DIVIDER, env)
    assert outcomes[0].error is None, outcomes[0].error
    assert env["Rbot"].nom.to("kohm").magnitude == pytest.approx(3.2, rel=1e-9)
    assert calc.format_value(env["Rbot"]) == "3.2 kΩ"
    assert outcomes[0].warning == "root search over 1 kΩ .. 1 MΩ"


def test_the_root_feeds_the_lines_below_it():
    env: dict = {}
    source = DIVIDER + "\nI_bot = 0.8 V / Rbot | mA"
    outcomes = calc.evaluate_block(source, env)
    assert [o.error for o in outcomes] == [None, None]
    assert calc.format_value(env["I_bot"]) == "0.25 mA"


def test_both_range_spellings_are_the_same_search():
    ascii_env: dict = {}
    ellipsis_env: dict = {}
    calc.evaluate_block(DIVIDER, ascii_env)
    calc.evaluate_block(DIVIDER.replace("..", "…"), ellipsis_env)
    assert ascii_env["Rbot"].nom.magnitude == pytest.approx(
        ellipsis_env["Rbot"].nom.magnitude
    )


def test_a_linear_constraint_needs_no_units_at_all():
    env: dict = {}
    outcomes = calc.evaluate_block("x = ? 2 * x = 6 over 0 .. 10", env)
    assert outcomes[0].error is None
    assert env["x"].nom.magnitude == pytest.approx(3.0, rel=1e-12)
    assert outcomes[0].warning == "root search over 0 .. 10"


def test_an_endpoint_that_is_already_the_root_is_reported_as_the_root():
    env: dict = {}
    outcomes = calc.evaluate_block("x = ? 2 * x = 6 over 3 .. 10", env)
    assert outcomes[0].error is None
    assert env["x"].nom.magnitude == pytest.approx(3.0)


def test_a_constraint_written_with_spaces_divides_the_same_way():
    env: dict = {}
    calc.evaluate_block(
        "Rbot = ? 0.8 V * (1 + 10 kohm / Rbot) = 3.3 V over 1 kohm .. 1 Mohm", env
    )
    assert env["Rbot"].nom.to("kohm").magnitude == pytest.approx(3.2, rel=1e-9)


def test_a_name_with_a_tolerance_is_solved_on_its_nominal_value():
    """The trial value is exact, so a tolerance carried by a named argument
    rides through the evaluator's corner arithmetic and the root is the nominal
    root -- the same value a reader gets by writing the nominal in by hand."""
    env: dict = {}
    source = "Vtop = 0.8 V ± 5%\nRbot = ? Vtop * (1 + 10 kohm/Rbot) = 3.3 V over 1 kohm .. 1 Mohm"
    outcomes = calc.evaluate_block(source, env)
    assert outcomes[1].error is None
    assert env["Rbot"].nom.to("kohm").magnitude == pytest.approx(3.2, rel=1e-9)


def test_no_sign_change_names_the_range_and_says_the_target_is_never_reached():
    outcomes = calc.evaluate_block(
        "Rbot = ? 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V over 10 kohm .. 1 Mohm", {}
    )
    error = outcomes[0].error
    assert error is not None
    assert "never reaches 3.3 V over 10 kΩ .. 1 MΩ" in error
    assert "widen the range" in error


def test_a_domain_failure_names_the_side_of_the_range_it_came_from():
    outcomes = calc.evaluate_block("x = ? ln(x) = 1 over 0 .. 10", {})
    error = outcomes[0].error
    assert "at the low bound of the range (0)" in error
    assert "ln() needs a positive argument" in error


def test_a_unit_mismatch_is_the_evaluators_own_complaint_at_the_side_it_fired():
    outcomes = calc.evaluate_block("I = ? 2 * I = 3.3 V over 1 A .. 4 A", {})
    error = outcomes[0].error
    assert "at the low bound of the range (1 A)" in error
    assert "cannot subtract A and V" in error


def test_a_forward_reference_is_reported_and_the_other_lines_keep_running():
    source = "Rbot = ? 0.8 V * (1 + Rtop/Rbot) = 3.3 V over 1 kohm .. 1 Mohm\nRtop = 10 kohm"
    outcomes = calc.evaluate_block(source, {})
    assert "unknown name 'Rtop'" in outcomes[0].error
    assert outcomes[1].error is None


def test_a_range_wider_than_the_search_cannot_narrow_is_reported_not_answered():
    """200 halvings of a 300-decade bracket cannot reach the crossing, and the
    midpoint of what is left is a number that looks like a root."""
    outcomes = calc.evaluate_block("x = ? 2 * x = 6 over 0 .. 1e300", {})
    assert "did not converge" in outcomes[0].error
    assert "narrow it" in outcomes[0].error


def test_the_search_range_must_be_a_range_the_solver_can_bracket():
    for source, needle in [
        ("x = ? 2 * x = 6 over 5 .. 5", "single point"),
        ("x = ? 2 * x = 6 over 10 .. 0", "low bound first"),
        ("x = ? 2 * x = 6 over 1 V .. 4 A", "do not share a unit"),
    ]:
        outcomes = calc.evaluate_block(source, {})
        assert needle in outcomes[0].error, (source, outcomes[0].error)


# ------------------------------------------------------------------- the grammar


def test_the_near_suffix_adds_the_flanking_e96_values_and_the_prefer_label():
    env: dict = {}
    outcomes = calc.evaluate_block(DIVIDER + " near E96", env)
    assert outcomes[0].error is None
    warning = outcomes[0].warning
    assert warning.startswith("root search over 1 kΩ .. 1 MΩ; E96: ")
    assert "3.16 kΩ gives 3.332 V (prefer)" in warning
    assert "3.24 kΩ gives 3.269 V" in warning
    # Presentation only: the row's value is the root, not a series value.
    assert env["Rbot"].nom.to("kohm").magnitude == pytest.approx(3.2, rel=1e-9)


def test_the_near_suffix_flanks_with_e24_coefficients_too():
    outcomes = calc.evaluate_block(DIVIDER + " near E24", {})
    warning = outcomes[0].warning
    assert "E24: 3 kΩ gives 3.467 V (prefer), 3.3 kΩ gives 3.224 V" in warning


def test_the_series_name_is_read_case_insensitively():
    outcomes = calc.evaluate_block(DIVIDER + " near e96", {})
    assert outcomes[0].error is None
    assert "E96: 3.16 kΩ" in outcomes[0].warning


def test_the_pair_of_a_root_that_lands_on_a_series_value_is_that_value_and_the_next():
    """15 kohm is 1.5 x 10^4, and 1.5 is an E24 coefficient, so the pair the
    note shows is the value itself and its successor, not the values either
    side of it."""
    env: dict = {}
    outcomes = calc.evaluate_block(
        "R = ? 10 V * R / (10 kohm + R) = 6 V over 1 kohm .. 100 kohm near E24", env
    )
    assert outcomes[0].error is None
    assert env["R"].nom.to("kohm").magnitude == pytest.approx(15.0, rel=1e-9)
    assert "E24: 15 kΩ gives 6 V (prefer), 16 kΩ gives 6.154 V" in outcomes[0].warning


def test_the_flanking_pair_normalises_into_the_series_and_rolls_the_decade():
    assert calc_solve.flanking(calc_solve.E96, 3.2) == (3.16, 3.24)
    assert calc_solve.flanking(calc_solve.E24, 3.2) == (3.0, 3.3)
    assert calc_solve.flanking(calc_solve.E96, 9.7) == (9.53, 9.76)
    assert calc_solve.flanking(calc_solve.E24, 1.0) == (1.0, 1.1)


@pytest.mark.parametrize(
    "text",
    [
        " 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V over 1 kohm .. 1 Mohm",
        " 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V over 1 kohm … 1 Mohm near E96",
    ],
)
def test_the_shape_the_grammar_accepts(text):
    spec = calc_solve.parse_solve_line("? " + text)
    assert spec.expr == "0.8 V * (1 + 10 kohm/Rbot)"
    assert spec.target == "3.3 V"
    assert (spec.low, spec.high) == ("1 kohm", "1 Mohm")


def test_the_grammar_keeps_a_parenthesised_target_together():
    spec = calc_solve.parse_solve_line("? x * (2 + 1) = (3 V) over 1 V .. 5 V")
    assert spec.expr == "x * (2 + 1)"
    assert spec.target == "(3 V)"


@pytest.mark.parametrize(
    "text,needle",
    [
        ("? 2 * x = 6 from 0 to 10", "expected the word `over`"),
        ("? 2 * x = 6 over 0 10", "`lo .. hi`"),
        ("? 2 * x = 6 over 0 .. 10 .. 20", "more than one"),
        ("? 2 * x 6 over 0 .. 10", "needs one `=`"),
        ("? 2 * x = 6 = 8 over 0 .. 10", "2 top-level `=` signs"),
        ("? = 6 over 0 .. 10", "no expression before the `=`"),
        ("? 2 * x = over 0 .. 10", "no target after the `=`"),
        ("? 2 * x = 6 near E24 over 0 .. 10", "at the end of the line"),
        ("? 2 * x = 6 over 0 .. 10 near E48", "is not a series"),
    ],
)
def test_a_malformed_solve_line_names_the_fix(text, needle):
    with pytest.raises(calc_solve.SolveSyntaxError) as excinfo:
        calc_solve.parse_solve_line(text)
    assert needle in str(excinfo.value)


@pytest.mark.parametrize(
    "source,needle",
    [
        ("x = ? 2 * y = 6 over 0 .. 10", "it is not in `2 * y`"),
        ("x = ? 2 * x = x over 0 .. 10", "it cannot appear in the target"),
        ("x = ? 2 * x = 6 over 0 .. 10 | W", "declares no unit"),
    ],
)
def test_a_solve_line_that_cannot_be_searched_is_the_rows_own_diagnostic(source, needle):
    """The failure lands on the row, so the block's other lines keep evaluating
    -- `evaluate_block` never raises for a calc line."""
    outcomes = calc.evaluate_block(source + "\nnext = 2 V", {})
    assert needle in outcomes[0].error
    assert outcomes[1].error is None


def test_the_unknown_is_the_name_being_assigned_not_a_name_it_mentions():
    outcomes = calc.evaluate_block("P = ? 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V over 1 kohm .. 1 Mohm", {})
    assert "`P` is the unknown" in outcomes[0].error


# ------------------------------------------------------ block and build plumbing


def test_a_solve_row_takes_part_in_the_items_one_name_per_item_rule():
    env: dict = {}
    origins: dict = {}
    calc.evaluate_block("Rbot = 4.7 kohm", env, start_line=10, origins=origins)
    outcomes = calc.evaluate_block(DIVIDER, env, start_line=20, origins=origins)
    assert "assigned twice" in outcomes[0].error
    assert "line 10" in outcomes[0].error and "line 20" in outcomes[0].error


def test_a_solve_line_records_its_origin_for_the_blocks_after_it():
    env: dict = {}
    origins: dict = {}
    calc.evaluate_block(DIVIDER, env, start_line=4, origins=origins)
    assert origins["Rbot"] == 4
    outcomes = calc.evaluate_block("Rbot = 1 kohm", env, start_line=9, origins=origins)
    assert "assigned twice" in outcomes[0].error


def test_the_solve_line_is_assigned_names_and_the_row_the_build_sees(tmp_path):
    """End to end: the row reaches `item.calcs`/`calc_values`, and the root
    search's diagnostic is a warning, not a build failure."""
    write_project_config(
        tmp_path,
        "site: { title: S, out: _site }\n"
        "types:\n  decision: { prefix: DEC, fields: {} }\n",
    )
    items = tmp_path / "items"
    items.mkdir()
    (items / "dec.md").write_text(
        "---\nid: DEC-001\ntype: decision\n---\n\n"
        "```calc\nVin = 0.8 V\nRtop = 10 kohm\n"
        "Rbot = ? Vin * (1 + Rtop/Rbot) = 3.3 V over 1 kohm .. 1 Mohm\n"
        "I_bot = Vin / Rbot | mA\n```\n\n"
        "The divider needs {{Rbot}} to trim the rail to 3.3 V.\n",
        encoding="utf-8",
    )
    project = load_project(config_path=str(tmp_path / "refdes-project.yaml"))
    parse.load_items(project)
    build_mod.build(project)
    assert not project.errors, project.errors
    item = project.item_by_id("DEC-001")
    assert item.calc_values["Rbot"] == "3.2 kΩ"
    assert item.calc_values["I_bot"] == "0.25 mA"
    assert [line.name for line in item.calcs] == ["Vin", "Rtop", "Rbot", "I_bot"]
    assert item.calcs[2].result == "3.2 kΩ"
    warnings = [d.message for d in project.diagnostics if d.level == "warning"]
    assert any("root search over 1 kΩ .. 1 MΩ" in m for m in warnings)
    assert "The divider needs <code>3.2 kΩ</code>" in item.body_html
