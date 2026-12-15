Status: **Spec agreed with the owner (2026-12-15).** The implementation lives on
branch `feat/calc-solve`; this document lives on `docs/calc-solve-design`. The
two branches merge together — this tree contains neither the parser case, the
root search, nor the E-series presentation, and every claim below about
*behavior* is a spec, not a report of a command run in this checkout. Claims
about the existing code this spec builds on cite the file they were read in.

This page supersedes the "One-unknown solving and E-series" section of
[inline-calc-later.md](inline-calc-later.md), which carries a pointer here. The
range symbol it DECIDED (2026-10-17) is carried forward unchanged.

# Solving for an unknown in a calc block

## Motivation

The owner's words: hand-rearranging to isolate a variable is the constant
manual chore of the work, and the request is the plain one — "rearrange and
solve for this". A calc block is forward-evaluation only
(`docs/math.md:30`: variables are visible to *later* lines), so every question
of the form "what resistor makes this 3.3 V?" is answered today by rewriting
the algebra on paper and typing the isolated form back in. The rewrite is
exactly where sign errors and dropped factors live, and it is a rewrite of
work the block already contains.

## Decision (recap, as agreed 2026-12-15)

- A new **solve line** in a ```` ```calc ```` block:
  ``NAME = ? <expr> = <target> over <lo> .. <hi>``, optionally suffixed
  `near E24` / `near E96`.
- The unknown is the assigned `NAME`, and it is the only unknown. The range is
  **required**.
- Solving is **numeric**: a bisection root search of `<expr> − <target>` over
  the range. Forward evaluation of the expression at trial values, through the
  existing restricted evaluator — nothing new is evaluated.
- **Strict source order**, exactly as today: every name the line uses
  (`<expr>`, `<target>`, the bounds) must be assigned earlier in the item. No
  pre-pass, no fixed-point iteration, no solve-aware dependency analysis.
- Endpoints must **bracket a sign change**. Domain errors and an absent root
  are **row diagnostics**, never crashes.
- `near E24` / `near E96` is **presentation-only**: the two series values
  flanking the root and what the expression yields at each, with a `prefer`
  mark. Never stored, never hashed.
- A solved row is an **ordinary calc row**: it lands in the block's table, in
  the live calc column (`POST /api/item/<ref>/calc`,
  `src/refdes/serve/api.py:846`), and in the block's hash like any line.
- **Symbolic solve is considered and rejected** (see below), not deferred.

## 1. Grammar

```
NAME = ? <expr> = <target> over <lo> <sep> <hi> [ near E24 | near E96 ]
<sep> = .. | …
```

- `NAME` is the ordinary calc name grammar, and the ordinary one-name-per-item
  rule: solving a name that is also assigned elsewhere is the existing
  "assigned twice" error.
- `?` immediately after `=` is what makes a line a solve line. It is the only
  spelling of "unknown" in the language.
- `<expr>` must mention `NAME`. An expression that never names the unknown
  leaves the range and the search with nothing to do, and is a row diagnostic
  naming the missing reference.
- `<target>` is an ordinary quantity (`3.3 V`), so it may be a number, a
  cross-item value reference, or a name assigned earlier. Its dimension is the
  expression's dimension, checked by the existing unit machinery.
- The bounds are quantities whose dimension is the unknown's: `over 1 kohm ..
  1 Mohm` solves a resistance and reads a resistance. A bound of the wrong
  dimension is a row diagnostic, the same class of complaint as a `| unit`
  mismatch.
- `<sep>` is `…` (U+2026) with the ASCII alias `..`. **Carried forward:**
  decided by the owner 2026-10-17 in `docs/design/inline-calc-later.md`,
  "One-unknown solving and E-series" — chosen over `from … to …`, `~`, and
  `[a, b]` because refdes already prints tolerance intervals as
  `11.4 V … 12.6 V` (`docs/math.md`, "Tolerances") and the `±` / `+/-` alias
  pattern already pairs a typographic symbol with an ASCII spelling
  (`TOLERANCE_SPLIT`, `src/refdes/calc.py:728`). The two spellings parse
  identically; nothing normalizes one into the other on disk.
- The explicit range stays required — the same decision the earlier draft
  recorded as Q9-Q10. An open-ended search is not offered.
- `near E24` / `near E96` is a suffix on the line, not an expression: it is
  presentation advice, and it is inert to the arithmetic.

The grammar slots into the line grammar the evaluator already parses
(`evaluate_block`, `src/refdes/calc.py:1397`): one line, one name, one
assignment, with the assignment's value produced by a search instead of by
evaluating the right-hand side once.

The canonical line — the divider the earlier draft worked, and the owner's
"rearrange and solve for this" made literal:

```calc
Rbot = ? 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V over 1 kohm .. 1 Mohm
```

```
Rbot = ? 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V over 1 kohm .. 1 Mohm  → 3.2 kohm
```

## 2. Semantics

`f(x) = <expr>[x := trial] − <target>`, evaluated at trial values by
`evaluate_block`'s own evaluator with `NAME` bound to the trial. The search is
**bisection** over the stated range: it needs only continuity and the sign
change the endpoints must show, it cannot invent a root outside the range the
author gave, and it inherits the evaluator's behavior at every trial —
including its domain errors, which is what makes the diagnostics section
short.

The root is the assigned value of `NAME`: a value with the bounds' dimension,
visible to later lines, interpolable as `{{NAME}}`, and referenceable from
another item, exactly like any assigned value. Nothing about a solved value is
second-class downstream.

**Strict source order** is load-bearing, and it is the earlier draft's Q14
decision kept as written. Because the line's inputs are all in scope before
it, the solve line participates in the item's existing left-to-right
evaluation with no special case, and in the project's existing dependency
order for cross-item references — a solve line reading `LOG-PWR-001.V_in`
just is a reference line's dependency. The alternative (allowing a solve line
to define a name used earlier, then iterating) is a second evaluation model
for one convenience.

The search runs on nominal values. How a tolerance carried by an input should
move a solved value is an open question (§7), not a semantic of this design.

## 3. Diagnostics

Every failure is a diagnostic on the solve row — the row shows no result,
the build reports at the line, and the build continues like any other calc
line. The evaluator already refuses to turn a domain excursion into a number
(`docs/math.md`, "Errors you will see"; `tests/test_calc_domain.py`), and the
solve line inherits that: no traceback, no guessed value, no silent clamp of
the range.

- **No sign change across the range** — the endpoints say the root is not
  bracketed; the report says so and gives the endpoint values, which is the
  information that tells you whether the range is too narrow, too wide, or
  aimed at the wrong branch.
- **Domain error inside the range** — a trial lands where the expression
  leaves the reals (a log of a non-positive, a square root of a negative, a
  division by a value that reaches zero). Reported at the line, naming the
  trial that failed.
- **Dimension mismatch** — a bound with the unknown's dimension, or a target
  with the expression's.
- **`NAME` not used in `<expr>`** — the line has no unknown.
- **Duplicate name** — the existing "assigned twice" error, unchanged.

Bisection over an endpoint pair that brackets exactly one crossing is the
intended case; a range containing several crossings yields one of them
(§7).

## 4. E-series presentation

`near E24` / `near E96` adds presentation to the solved row and nothing to
the arithmetic. For the flanking series values it reports, for each: the
series value, and what the expression yields with the unknown set to it.
`prefer` marks the side whose output **does not undershoot the target** —
the tie break from the earlier draft
(`docs/design/inline-calc-later.md`, "One-unknown solving and E-series"),
kept as agreed while noting there that its fit beyond the divider example
needs review.

On the divider — `Rbot = ? 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V` over
`1 kohm .. 1 Mohm`, root `3.2 kohm` — the E96 flanks are `3.16 kohm`
(yields `3.332 V`) and `3.24 kohm` (yields `3.269 V`); E24's nearby
`3.30 kohm` yields `3.224 V`. Against the 3.3 V target, `prefer` marks
`3.16 kohm`. (Values recomputed from the draft's example.)

```calc
Rbot = ? 0.8 V * (1 + 10 kohm/Rbot) = 3.3 V over 1 kohm .. 1 Mohm near E96
```

```
Rbot = ...  → 3.2 kohm    E96: 3.16 kohm → 3.332 V (prefer) · 3.24 kohm → 3.269 V
```

Suggestions are presentation, and the earlier draft's decision is kept
verbatim: they appear in editor/CLI presentation, are **never stored as
alternate source values**, and so enter no hash. The solved number is the
root, not the series value; picking a part is a human act, and the place it
is recorded is the item's prose, where it is legible.

## 5. Hashes, links, and dependency shape

Checked against the properties `docs/design/named-calc-blocks.md` §6 (D)
pins, not assumed:

- **The owning item's `content_hash`.** The solve line is body text, and body
  is hashed (whitespace-normalized) when its `on_change` is `invalidate`
  (§6.1). Editing a solve line — the expression, the target, the range, the
  series suffix — moves its owner's hash, the same as editing prose, because
  it *is* an author edit to this item's own text. The series suffix moving
  the hash is not a bug to work around: the suffix is text the author typed
  and a reader can see; §6.1's own test for what counts is exactly that.
- **`calc_hash`.** `calc_hash_for` (`src/refdes/build.py:2401`) hashes the
  contents `extract_blocks` captures, so a solve line's text is in the
  block's arithmetic probe. That is the intent: a solve line *is* arithmetic,
  and changing the range is changing the question.
- **No dependency shape is new.** Strict source order means the only
  references on a solve line are ordinary reference lines, so the cross-item
  reference values in the hash (`_calc_reference_values` /
  `_calc_refs_hash_value`) gain nothing solve-specific, and a solve line in
  one item creates exactly the edge a reference line creates.
- **No `HASH_FORMAT` bump** is part of this design. It enters no payload
  key: the solved value is an ordinary calc value, the reference record is
  unchanged, and a solved value consumed by a dependent is the same
  `[target token, name, value_signature]` entry a computed value is today
  (§6.1). Moving a solved number moves dependents the way moving any calc
  value does.
- **Keys, seals, baselines.** Nothing. A calc name is not a key
  (§6.2) — solved names included — so a solved value is referenced by name
  and a rename fails loudly at the referring line, which is the report. A
  solve fence inside a sealed entry freezes with it, like every other body
  text (§6.4).

## 6. Non-goals

- **Editor write-back.** Replacing the solve line with the solved number is
  the earlier draft's "later writing path"
  (`docs/design/inline-calc-later.md`, "One-unknown solving and E-series"
  and "Result-writing command"). It is out of scope here, and it stays out:
  a solved line is legible as a question, and rewriting the author's
  question into an answer is a different product decision with an undo story
  to work out.
- **Symbolic output.** Considered and rejected, not deferred:
  pint-backed quantities are outside sympy's algebra, so a symbolic pass
  would be a parallel unit system, not an extension of the one that exists;
  `log`/`min`/`max` and the tolerance intervals this language is built around
  defeat a general CAS for exactly the expressions people solve; and it is a
  heavy new dependency for a feature the evaluator can already serve
  numerically. The numeric answer needs no second truth.
- **Multiple unknowns.** One name, one range. A system of solve lines is a
  different grammar, a different solver, and a different failure taxonomy.
- **Inline `:=` spans.** Inline calc was removed in 0.7.2
  (`CHANGELOG.md`, 0.7.2 Breaking: a code span containing `:=` is ordinary
  code again). The solve feature is a calc **line**, in a block, and inherits
  the block's model: live column, hash, `{{name}}`.

## 7. Open questions

- **Endpoint-exact roots.** If an endpoint is itself the root, does the
  search report it, or refuse the range for showing no sign change? The
  spec's "must bracket a sign change" is silent; the answer is a message
  wording, not an architecture.
- **Multiple crossings in the range.** Bisection returns one of them. Whether
  to scan for additional sign changes across the range and warn is a
  presentation decision; the answer is "the range was too wide", and the
  range is the author's.
- **Tolerances on inputs.** A solve line whose target or inputs carry `±`
  has a family of roots. Nominal-only is the shipped semantic (§2); whether
  a corner-based interval on the solved value earns a row is unresolved.
- **`| unit` on a solve line.** An ordinary line's `| unit` pins the display
  unit and asserts the dimension. A solved value's dimension comes from its
  bounds, so the assertion is redundant and the display pin is the only
  useful half; the suffix's placement relative to `near` needs a rule.
- **Series coverage.** Only E24 and E96 are specced. E12/E48 and the
  capacitor series are the obvious asks; none is designed here.
- **The `prefer` tie break beyond the divider** — carried from the earlier
  draft's own note — needs the review it was flagged for.

## Implementation status

Implementation is on branch **`feat/calc-solve`**; this document is on
**`docs/calc-solve-design`**, and this branch's tree contains none of the code
it specs. `docs/math.md` on this branch describes the feature in shipped voice
on purpose: the two branches land as one pair, and `math.md` is the user's
page, not the status record.

Integration notes, for whoever merges the pair:

- The ```` ```calc ```` fences in this page and in `docs/math.md` use the solve
  grammar, so they parse only once `feat/calc-solve` is in the tree. They are
  inert to the docs site (page fences are not evaluated: the calc pass runs on
  item bodies, `src/refdes/build.py:1747`), and they are outside
  `tests/test_crossplatform_lint.py`, whose scan is `*.py`-only
  (`rules_for` returns nothing for a non-`.py` path,
  `tests/test_crossplatform_lint.py:648-657`; the scan globs `*.py`,
  `tests/test_crossplatform_lint.py:676`). No lint baseline change is needed
  for the docs on their own.
- After the merge, run the suite
  (`python -m pytest -q -n 4 --dist worksteal`) on the merged tree, per
  `AGENTS.md`.
