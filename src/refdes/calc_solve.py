"""Solve for one unknown in a ```calc line.

    Rbot = ? 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V over 1 kohm .. 1 Mohm
    Rbot = ? 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V over 1 kohm .. 1 Mohm near E96

The shape (docs/design/inline-calc-later.md, "One-unknown solving and E-series")
is `NAME = ? <expr> = <target> over <lo> <range> <hi>` with an optional
`near E24` / `near E96` suffix. The range symbol is `…` with the ASCII alias
`..`, decided by the owner 2026-10-17, mirroring the `±` / `+/-` alias pattern;
the explicit bracket is required, so there is no guessed domain.

`NAME` is the unknown: it must appear as a whole identifier in `<expr>`, and
everything else named on the line must already be assigned, in the item's
strict source order, exactly as on an ordinary calc line. The result is an
ordinary computed row, so it reaches the item's calc table, `{{name}}`,
cross-item references, the live preview route and the content hash through the
paths every row already takes.

The search itself is deliberately small and boring: f(x) is the line's own
evaluator with `NAME` bound to x, minus the target, and the root is found by
bisection on the authored bracket. Bisection needs only sign information, so it
cannot diverge, it is deterministic to the last bit on the same input, and it
never needs a derivative a restricted evaluator cannot supply. A bracket whose
ends share a sign is reported, not extrapolated from: the expression may have
two roots, no root, or a pole in there, and a solver that guesses which would
be worse than no answer.

The E-series suffix is presentation only -- the flanking series values and what
the expression produces at each, with the tie break the design draft suggested
(prefer the neighbour that does not undershoot the target). It is never a
stored value, which is why it rides the row's diagnostic and not its result.
"""

from __future__ import annotations

import bisect
import math
import re
from dataclasses import dataclass

from . import calc
from .calc import CalcError, Value, format_quantity

# The line's own evaluator writes the unknown's trials, so the solver runs on
# floats: a trial becomes a plain exact `Value` in the range's low unit.
MAX_ITERATIONS = 200
# Relative bracket width at which the root is reported. Bisection halves the
# bracket each pass, so ~1e-12 relative is reached in ~40-60 iterations for any
# engineering range and leaves the remaining iterations as headroom.
REL_TOL = 1e-12

# The solve grammar, applied to the right-hand side after the `?`.
SOLVE_PREFIX = "?"
NEAR_RE = re.compile(r"\s+near\s+(E24|E96)\s*$", re.IGNORECASE)
# The suffix spelled anywhere other than the end of the line: caught by shape,
# so the author is told where it goes instead of getting the evaluator's own
# syntax error out of a target like `6 near E24`.
NEAR_MISPLACED_RE = re.compile(r"\bnear\s+E(?:24|96)\b", re.IGNORECASE)
# A trailing `near <something>` that is not a series the code knows: named as
# such, because "unknown name 'E48'" from the evaluator would blame the target
# for a suffix the author put at the end of the line.
NEAR_TAIL_RE = re.compile(r"\s+near\s+(\S+)\s*$", re.IGNORECASE)
OVER_RE = re.compile(r"\s+over\s+")
# `..` (ASCII) and `…` (U+2026): the decided range symbol and its alias. A
# decimal point is never a separator here -- `1.5 .. 2.5` splits on the padded
# dots, and `1.5..2.5` splits on the last two.
RANGE_SPLIT_RE = re.compile(r"\s*(?:\.\.|…)\s*")
RANGE_FIX = (
    "the search range is written `lo .. hi` (ASCII `..`) or `lo … hi`"
)
SOLVE_FIX = (
    "a solve line reads `NAME = ? expression = target over lo .. hi`"
)


# The two decades' worth of preferred numbers the suffix names, as the
# coefficients they are published: value = coefficient x 10^n.
E24 = [
    1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0,
    3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1,
]
E96 = [
    1.00, 1.02, 1.05, 1.07, 1.10, 1.13, 1.15, 1.18, 1.21, 1.24, 1.27, 1.30,
    1.33, 1.37, 1.40, 1.43, 1.47, 1.50, 1.54, 1.57, 1.62, 1.65, 1.69, 1.74,
    1.78, 1.82, 1.87, 1.91, 1.96, 2.00, 2.05, 2.10, 2.15, 2.21, 2.26, 2.32,
    2.37, 2.43, 2.49, 2.55, 2.61, 2.67, 2.74, 2.80, 2.87, 2.94, 3.01, 3.09,
    3.16, 3.24, 3.32, 3.40, 3.48, 3.57, 3.65, 3.74, 3.83, 3.92, 4.02, 4.12,
    4.22, 4.32, 4.42, 4.53, 4.64, 4.75, 4.87, 4.99, 5.11, 5.23, 5.36, 5.49,
    5.62, 5.76, 5.90, 6.04, 6.19, 6.34, 6.49, 6.65, 6.81, 6.98, 7.15, 7.32,
    7.50, 7.68, 7.87, 8.06, 8.25, 8.45, 8.66, 8.87, 9.09, 9.31, 9.53, 9.76,
]
SERIES = {"E24": E24, "E96": E96}


class SolveSyntaxError(CalcError):
    """The line is not a well-shaped solve line. Every message names the fix,
    the way the other calc grammar errors do."""


@dataclass
class SolveLine:
    expr: str
    target: str
    low: str
    high: str
    series: str = ""


def is_solve_expression(expression: str) -> bool:
    """Whether a calc right-hand side is a solve line, i.e. starts with `?`."""
    return expression.strip().startswith(SOLVE_PREFIX)


def names_identifier(text: str, name: str) -> bool:
    """Whether `name` appears in `text` as a whole identifier."""
    return re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", text) is not None


def _top_level_equals(text: str) -> list[int]:
    """Offsets of every `=` outside brackets. A comparison inside parentheses
    is not part of the solve shape, so `=` at depth > 0 is ignored."""
    out = []
    depth = 0
    for i, ch in enumerate(text):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        elif ch == "=" and depth == 0:
            out.append(i)
    return out


def parse_solve_line(text: str) -> SolveLine:
    """Split a solve right-hand side into its pieces, in words on failure.

    Split order is the author's reading order: the `near` suffix, then `over`
    (the last one, so a variable named `over` left of the range cannot eat the
    range), then the constraint's single top-level `=`, then the range symbol.
    """
    body = text.strip()
    if body.startswith(SOLVE_PREFIX):
        body = body[len(SOLVE_PREFIX):].strip()

    series = ""
    near = NEAR_RE.search(body)
    if near:
        series = near.group(1).upper()
        body = body[:near.start()].rstrip()
    else:
        tail = NEAR_TAIL_RE.search(body)
        if tail:
            raise SolveSyntaxError(
                f"`near {tail.group(1)}` is not a series: the suffix is "
                f"`near E24` or `near E96` -- {body!r}"
            )
        if NEAR_MISPLACED_RE.search(body):
            raise SolveSyntaxError(
                "the `near E24` / `near E96` suffix goes at the end of the line, "
                f"after the range -- {body!r}"
            )

    overs = list(OVER_RE.finditer(body))
    if not overs:
        raise SolveSyntaxError(
            f"{SOLVE_FIX}: expected the word `over` before the search range"
        )
    split = overs[-1]
    constraint = body[:split.start()].strip()
    range_text = body[split.end():].strip()

    parts = RANGE_SPLIT_RE.split(range_text)
    if len(parts) < 2:
        raise SolveSyntaxError(f"{RANGE_FIX}, not {range_text!r}")
    if len(parts) > 2:
        raise SolveSyntaxError(
            f"{RANGE_FIX}, with one range: {range_text!r} reads as more than one"
        )
    low, high = parts[0].strip(), parts[1].strip()
    if not low or not high:
        raise SolveSyntaxError(RANGE_FIX)

    equals = _top_level_equals(constraint)
    if not equals:
        raise SolveSyntaxError(
            f"{SOLVE_FIX}: the constraint needs one `=` between the expression "
            f"and the target -- {constraint!r} has none outside brackets"
        )
    if len(equals) > 1:
        raise SolveSyntaxError(
            f"{SOLVE_FIX}: the constraint has {len(equals)} top-level `=` signs, "
            f"not one -- {constraint!r}"
        )
    expr = constraint[:equals[0]].strip()
    target = constraint[equals[0] + 1:].strip()
    if not expr:
        raise SolveSyntaxError(f"{SOLVE_FIX}: no expression before the `=`")
    if not target:
        raise SolveSyntaxError(f"{SOLVE_FIX}: no target after the `=`")

    return SolveLine(expr, target, low, high, series)


# ---------------------------------------------------------------------- solving


# ---------------------------------------------------- the unknown against `/`
#
# The lexer reads a bare unit run straight after a number, and a unit run may
# contain `/`: `2 W/in^2` is one unit. So `10 kohm/Rbot` -- the divider written
# without spaces, the way the design draft's example has it -- lexes as the
# unit `kohm/Rbot` and dies as an unknown unit. Dividing a quantity literal by
# the unknown is the commonest shape a solve line takes, so a run that names
# the unknown and is not a real unit is split at its `/`s before it is
# evaluated. A run that *is* a real unit is left alone: `5 W/h` with an unknown
# named `h` is the ordinary unit/variable collision `check_ambiguity` already
# warns about, and silently turning it into a division would be the worse bug.
def _space_around_unknown(expression: str, name: str) -> str:
    pieces: list[str] = []
    last = 0
    for match in calc.QUANTITY_RE.finditer(expression):
        run = match.group(3)
        if not run or "/" not in run:
            continue
        segments = run.split("/")
        if not any(seg.partition("^")[0] == name for seg in segments):
            continue
        if calc.is_known_unit(run):
            continue
        pieces.append(expression[last:match.start(3)])
        pieces.append(" / ".join(segments))
        last = match.end(3)
    if not pieces:
        return expression
    pieces.append(expression[last:])
    return "".join(pieces)


@dataclass
class _Search:
    """One solved line's pieces, evaluated once: the constraint's expression
    and target as authored, the bracket in the low bound's unit."""

    name: str
    expr: str
    target: str
    target_value: Value
    units: object
    lo_x: float
    hi_x: float
    lo_disp: str
    hi_disp: str
    env: dict

    def at(self, x: float):
        """`(expression value, signed gap to the target)` at one trial value.

        The gap is the line's own arithmetic: the expression evaluated by the
        evaluator with `NAME` bound to x, minus the target through the
        evaluator's own subtraction, so a dimension that does not fit is the
        evaluator's ordinary "cannot subtract V and A" complaint rather than a
        second one invented here (and not pint's base-dimension text, which no
        author reads).
        """
        trial = dict(self.env)
        trial[self.name] = Value.exact(calc.Q(x, self.units))
        value = calc.evaluate(self.expr, trial)
        gap = calc.evaluate(f"({self.expr}) - ({self.target})", trial)
        try:
            f = float(gap.nom.to(self.target_value.nom.units).magnitude)
        except CalcError:
            raise
        except Exception as exc:  # noqa: BLE001 -- pint raises DimensionalityError
            raise CalcError(
                f"the expression gives {format_quantity(value.nom)} where the "
                f"target is {format_quantity(self.target_value.nom)} — the units "
                f"do not match"
            ) from exc
        if not math.isfinite(f):
            raise CalcError(f"the expression is not a finite number there ({f:g})")
        return value, f

    def series_values(self, series: str, root_x: float) -> list[float]:
        """The two `near E24` / `near E96` values flanking the root, scaled by
        the root's decade and expressed in the bracket's unit. The E-series are
        magnitudes, so a negative root's pair is its magnitude's pair negated
        and re-ordered."""
        coefs = SERIES[series]
        magnitude = abs(root_x)
        if not math.isfinite(magnitude) or magnitude == 0.0:
            return []
        decade = 10.0 ** math.floor(math.log10(magnitude))
        below, above = flanking(coefs, magnitude / decade)
        pair = [below * decade, above * decade]
        if root_x < 0:
            pair = sorted(-value for value in pair)
        return pair


def _side_failure(where: str, exc: Exception) -> CalcError:
    """Wrap any evaluator complaint from one trial into a diagnostic naming the
    side of the range the trial sits on -- the range is the author's, so the
    range is what they can act on."""
    return CalcError(f"the expression is not defined {where}: {exc}")


def _search(spec: SolveLine, name: str, target: Value, low: Value, high: Value,
            env: dict) -> _Search:
    """The bracket, in the low bound's unit: the unit the unknown takes."""
    units = low.nom.units
    try:
        hi_in_low = high.nom.to(units)
    except CalcError:
        raise
    except Exception as exc:  # noqa: BLE001 -- pint raises DimensionalityError
        raise CalcError(
            f"the two ends of the search range do not share a unit: "
            f"{format_quantity(low.nom)} and {format_quantity(high.nom)} — "
            f"the units do not match"
        ) from exc
    lo_x = float(low.nom.magnitude)
    hi_x = float(hi_in_low.magnitude)
    lo_disp = format_quantity(low.nom)
    hi_disp = format_quantity(high.nom)
    if not (math.isfinite(lo_x) and math.isfinite(hi_x)):
        raise CalcError(f"a search bound is not a finite number: {lo_disp} .. {hi_disp}")
    if lo_x == hi_x:
        raise CalcError(
            f"the search range {lo_disp} .. {hi_disp} is a single point -- widen it"
        )
    if hi_x < lo_x:
        raise CalcError(
            f"the search range is written `lo .. hi` with the low bound first: "
            f"{hi_disp} is below {lo_disp}"
        )
    return _Search(name, spec.expr, spec.target, target, units, lo_x, hi_x,
                   lo_disp, hi_disp, env)


def bisect_root(search: _Search) -> float:
    """The root of `expr == target` on the bracket, as a magnitude in the
    bracket's unit.

    Requires a sign change between the ends; an endpoint that is already the
    root is reported as the root. Domain failures are reported naming the
    bracket side, never swallowed.
    """
    def residual(x: float, where: str):
        try:
            return search.at(x)
        except CalcError as exc:
            raise _side_failure(where, exc) from exc

    value_lo, f_lo = residual(search.lo_x, f"at the low bound of the range ({search.lo_disp})")
    value_hi, f_hi = residual(search.hi_x, f"at the high bound of the range ({search.hi_disp})")
    if f_lo == 0.0:
        return search.lo_x
    if f_hi == 0.0:
        return search.hi_x
    if (f_lo < 0) == (f_hi < 0):
        raise CalcError(
            f"the expression never reaches {format_quantity(search.target_value.nom)} "
            f"over {search.lo_disp} .. {search.hi_disp} — it gives "
            f"{format_quantity(value_lo.nom)} at {search.lo_disp} and "
            f"{format_quantity(value_hi.nom)} at {search.hi_disp}, so it is on the "
            f"same side of the target at both ends; widen the range, or check that "
            f"the expression can reach the target at all"
        )

    a, b, f_a = search.lo_x, search.hi_x, f_lo
    converged = False
    for _ in range(MAX_ITERATIONS):
        mid = (a + b) / 2.0
        if mid == a or mid == b:
            converged = True  # the bracket is as fine as floats can make it
            break
        _, f_mid = residual(
            mid, f"during the search at {format_quantity(calc.Q(mid, search.units))} "
            f"inside {search.lo_disp} .. {search.hi_disp}"
        )
        if f_mid == 0.0:
            return mid
        if (f_mid < 0) != (f_a < 0):
            b = mid
        else:
            a, f_a = mid, f_mid
        if abs(b - a) <= REL_TOL * max(abs(a), abs(b)):
            converged = True
            break
    if not converged:
        # Reporting the midpoint of a bracket this wide would be a number that
        # looks like an answer: 200 halvings cannot close a range of thousands
        # of decades, and the "root" would sit nowhere near the crossing.
        raise CalcError(
            f"the root search did not converge in {MAX_ITERATIONS} iterations over "
            f"{search.lo_disp} .. {search.hi_disp} — the range is far wider than the "
            f"root it contains; narrow it"
        )
    return (a + b) / 2.0


# ------------------------------------------------------------------ E-series


def flanking(coefs: list[float], mantissa: float) -> tuple[float, float]:
    """The two series values flanking `mantissa` (normalised into [1, 10)).

    The lower is the greatest coefficient at or below the mantissa, the upper
    the smallest at or above it, so a root that lands exactly on a series value
    reports that value as the lower neighbour. A mantissa above the top
    coefficient pairs with 1.0 one decade up."""
    i = bisect.bisect_left(coefs, mantissa)
    if i < len(coefs) and math.isclose(coefs[i], mantissa, rel_tol=1e-9, abs_tol=0.0):
        # A root that lands on a series value: report that value and the one
        # above it, which is the pair a reader acts on.
        below = coefs[i]
        above = coefs[i + 1] if i + 1 < len(coefs) else coefs[0] * 10.0
        return below, above
    below = coefs[i - 1] if i > 0 else coefs[-1] / 10.0
    above = coefs[i] if i < len(coefs) else coefs[0] * 10.0
    return below, above


def series_note(search: _Search, root_x: float, series: str) -> str:
    """The `near E24` / `near E96` diagnostic: both flanking series values, what
    the expression produces at each, and which one to prefer.

    Presentation only. The tie break the design draft suggested is "prefer the
    neighbour whose output does not undershoot the target"; where both or
    neither qualify, the neighbour nearer the root is preferred, so the label
    always lands on exactly one of the two.
    """
    shown = search.series_values(series, root_x)
    if not shown:
        return (
            f"{series}: no decade to scale for a root of "
            f"{format_quantity(calc.Q(root_x, search.units))}"
        )
    rows = []
    for x in shown:
        try:
            value, gap = search.at(x)
        except CalcError as exc:
            return f"{series}: {format_quantity(calc.Q(x, search.units))} — {exc}"
        rows.append((x, format_quantity(value.nom), gap))
    reaching = [i for i in (0, 1) if rows[i][2] >= 0.0]
    prefer = min(reaching or (0, 1), key=lambda i: abs(rows[i][0] - root_x))
    parts = [
        f"{format_quantity(calc.Q(x, search.units))} gives {text}"
        + (" (prefer)" if i == prefer else "")
        for i, (x, text, _gap) in enumerate(rows)
    ]
    return f"{series}: " + ", ".join(parts)


# ------------------------------------------------------------------ the calc line


def solve_line(
    name: str, expression: str, comment: str, annotation: str, unit_style: str,
    line_number: int | None, env: dict, origins: dict,
) -> "calc.CalcOutcome":
    """One solve line as a `CalcOutcome`, binding `name` on success.

    Called from `calc.evaluate_block` after the pipe-unit split and the
    duplicate-name check, so a solve line shares the item's one-name-per-item
    rule and its `| unit` handling with every other spelling.
    """

    def fail(message: str) -> "calc.CalcOutcome":
        return calc.CalcOutcome(
            name, expression, comment, None, message, annotation,
            unit_style=unit_style, line=line_number,
        )

    if annotation:
        return fail(
            f"a solve line declares no unit: the unknown takes the unit of the "
            f"range's low bound — drop the `| {annotation}`"
        )
    try:
        spec = parse_solve_line(expression)
    except SolveSyntaxError as exc:
        return fail(str(exc))

    if not names_identifier(spec.expr, name):
        return fail(
            f"`{name}` is the unknown, so it has to appear in the expression "
            f"being solved — it is not in `{spec.expr}`"
        )
    if names_identifier(spec.target, name):
        return fail(
            f"`{name}` is the unknown, so it cannot appear in the target: the "
            f"target is evaluated before the search starts — write the target "
            f"without `{name}`"
        )

    spec.expr = _space_around_unknown(spec.expr, name)

    try:
        target = calc.evaluate(spec.target, env)
        low = calc.evaluate(spec.low, env)
        high = calc.evaluate(spec.high, env)
        search = _search(spec, name, target, low, high, env)
        root_x = bisect_root(search)
        root = Value.exact(calc.Q(root_x, low.nom.units))
        diagnostic = (
            f"root search over {format_quantity(low.nom)} .. "
            f"{format_quantity(high.nom)}"
        )
        if spec.series:
            diagnostic += "; " + series_note(search, root_x, spec.series)
    except CalcError as exc:
        return fail(str(exc))
    except Exception as exc:  # noqa: BLE001 -- pint surfaces types beyond CalcError
        return fail(str(exc))

    env[name] = root
    origins[name] = line_number
    return calc.CalcOutcome(
        name, expression, comment, root, None, annotation, diagnostic,
        unit_style=unit_style, line=line_number,
    )
