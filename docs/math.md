# Math

Calc blocks are a restricted expression language: assignments, arithmetic, units,
a whitelist of functions, and one-unknown solve lines. No loops, conditionals,
imports, attribute access, or I/O. A document cannot execute code, so results are
deterministic and untrusted input is safe to build.

## A calc block

````markdown
```calc
V_out   = 3.3 V
I_load  = 1.2 A
eff     = 0.93
P_diss  = V_out * I_load * (1/eff - 1) | W
A_board = 1.4 inch * 0.9 inch
P_dens  = P_diss / A_board | W/in^2
```
````

Renders as a table of expression and evaluated result:

```
V_out   = 3.3 V                                  → 3.3 V
P_diss  = V_out * I_load * (1/eff - 1) | W       → 0.2981 W
A_board = 1.4 inch * 0.9 inch                    → 1.26 in²
P_dens  = P_diss / A_board | W/in^2              → 0.2366 W/in²
```

Variables are visible to later lines in the same item, across multiple blocks.
They are **not** shared between items — unless a reference to the item's values
names them, below.

## Naming a calc block

A calc block can carry a name, which is how an item with two calculations says
which is which — and how prose can point at one table instead of "the second
calc block":

````markdown
```calc id="losses"
P_out  = V_out * I_load | W
P_diss = P_out * (1/eff - 1) | W
```
````

`id="..."` is an attribute on the opening fence line — the fence's info
string, quoted exactly like `caption="..."` on a figure or `type="log"`
on a page block. Naming is **opt-in**: a ```` ```calc ```` with no attribute is
legal and renders byte-for-byte as it always has; a block needs no name until
something wants to point at it.

The name is lowercase, 1–40 characters, matching `[a-z][a-z0-9_-]{0,39}` —
citation ids use the same letters/digits/`-`/`_` alphabet with looser shape
rules, and figure ids are never format-checked at all, so the block grammar is
the strictest of the three. It is deliberately not the
symbol-shaped value names (`P_diss`) a block assigns, so a bare token's kind is
readable and a block name can never be pasted where a value name belongs and
look right. `id` is the only attribute the fence accepts: anything else on the
fence line — a bare word, an unquoted value, an unknown key, a name outside the
grammar — is a build error at the fence line naming the fix (see
[troubleshooting](troubleshooting.md)).

What a name is: **a label on the rendering.** A named block's table gains an
anchor (`#calc-<name>`) and a caption carrying the name, so the two
calculations in an item are distinguishable on its page.
`[[LOG-PWR-001#calc:losses]]` in prose links straight to that table, and
`{{calcblock item="LOG-PWR-001" block="losses"}}` on a page renders it — both
address the block itself, never its individual values.

An anchor is a property of the page it lands on: an item's own page carries
the bare `#calc-<name>`, and every `#calc:` link names the owner's page, so
it always resolves there. On a page that renders two tables under one name —
the merged `document.html` (and its board/workspace copies) where two items
named their block the same thing, or a page with two `{{calcblock}}`
directives — the later table's anchor gains a `-2`, `-3`… suffix so the page
stays id-unique; nothing links to those suffixed anchors.

What a name is **not**:

- **Not a scope.** `env` and the one-name-per-item rule stay item-wide: a value
  assigned in block `supply` is visible to block `losses` exactly as it is now,
  and two blocks assigning the same value name still get the ordinary "assigned
  twice" error. Naming a block must not become a way to make two `P_diss`
  values coexist.
- **Not a key.** No `@key` composite, no expansion pass, nothing `refdes keys`
  touches. Renaming a block breaks the prose and page blocks that point at it,
  loudly, at the referring site — and no arithmetic, because no arithmetic
  refers to blocks.
- **Not a value qualifier.** Block names never appear in a value reference; see
  the next section.

Block names are unique per item: two `id="losses"` fences in one item are a
build error naming both lines and the rename fix. The same name in two
different items is fine.

## Referencing another item's values

One number that belongs to the power stage and is used by everything downstream
of it should be written once. Retyping it into every item that needs it means
the copies diverge silently when the original changes. A dotted reference names
another item's calc value directly:

```calc
V_in = LOG-PWR-001.V_in
P_in = V_in * I_in | W
```

This is a real dependency, not a convenience alias. The build evaluates items
in dependency order — an item's calc runs only after every item it reads from —
and the reference is stored expanded as a `DISPLAY-ID@key` composite like every
other structured reference, so renaming `LOG-PWR-001` refreshes the label and
keeps resolving. The next writable command anchors the bare spelling to its
composite; under `--no-write` the bare reference still resolves on the display
id, and nothing is written.

Any named value in the target's calc blocks is referenceable — there is no
exports list. The pipe unit works on a reference like on any line:
`V_in = LOG-PWR-001.V_in | mV` re-expresses the target's value in millivolts.
Units and tolerances flow through untouched: a reference to `12 V ± 5%` arrives
with its ±5% intact, which is exactly what a retyped `12 V` loses.

A reference never names a block: the target half is an item, the name half is a
value, and that is the whole grammar — block names are labels on the rendering,
not part of value resolution. So `LOG-PWR-001.losses.P_diss` is a build error
naming the working form `LOG-PWR-001.P_diss`, not a second spelling of one
reference.

A reference binds a name exactly as an assignment does, so the one-name-per-item
rule is unchanged: an item that both assigns `V_in` and references it gets the
ordinary "assigned twice" error.

Every failure is a loud error at the referring line — never a silent default or
a stale value:

```
ERROR calc V: no item 'LOG-NOPE' -- cross-item reference 'LOG-NOPE.V_in' names an item that does not exist
ERROR calc X: cross-item reference 'LOG-001.Iout': LOG-001 does not define 'Iout' (it defines: I_out, V_in)
ERROR calc V: cannot resolve 'LOG-001.V_in': LOG-001's own calc failed
ERROR calc reference cycle: LOG-001 -> LOG-002 -> LOG-001
```

A reference to an item whose own calc failed reports *that*, in one line — the
root error is stated once, at the item that broke. A cycle is an error naming
the full path, the way `blocked_by` and equation cycles already are.

References into imported items are refused with a message saying so: a
cross-project calc reference is only honest against the pinned artifact
version, and that is a later decision.

### An upstream change marks the dependent changed

The value a reference resolved to is part of the referring item's content
hash (from `hash_format` 4), so when `LOG-PWR-001`'s `V_in` moves, `LOG-B` shows up
as `changed` in the baseline diff even though nothing in its own text did --
and `refdes audit` says which reference moved:

```
  changed   2   LOG-B, LOG-PWR-001
    LOG-B -- referenced LOG-PWR-001.V_in: 12 V (11.4 V … 12.6 V) -> 11.4 V (10.83 V … 11.97 V)
```

The hash covers the target's key and the full-precision value with its unit
and tolerance, not the rounded display: renaming the target's display id, or
the bare → `DISPLAY-ID@key` expansion of the reference on disk, changes
nothing; an edit below the displayed precision still counts. Editing some
*other* value or the prose of the target does not touch the dependent.
Baselines stamped before this record no reference values, so for those the
diff still lists the item as changed but names no reference.

Renaming a value *inside* the target has no surrogate to protect it (a calc
name is not a key): every dependent fails loudly at its own reference line,
which is the report.

### Reading a field: `ITEM.$field`

A reference whose name half starts with `$` names one of the target's declared
*fields* — its saved front-matter value — instead of a calc value:

```calc
Rds = DEC-001.$rds_on | mohm
```

The field value must be a plain quantity (`18 mohm`, `5 V`); a tolerance in
the field value (`12 V ± 5%`) is not a quantity and is a loud error naming
the field, in this version. A tolerance belongs on a calc line: read the
field on one line (`v = DEC-001.$V_in | V`), give the name its tolerance on
the next (`w = v ± 5%`). The value is read exactly as saved, with the same
pipe-unit re-expression as any reference line. The whole right-hand
side must be the reference: a field spliced into a larger arithmetic
(`P = DEC-001.$rds_on * 2`) is an error naming the two-step form (reference
on one line, arithmetic on the next).

The read is the saved item, not its evaluated calc env, so a field reference
creates no dependency edge: the target's calc never runs "for" the reference,
two items may read each other's fields, and `X.$field` inside `X` itself is
legal (a bare self-reference keeps its cycle error). The field's value is
not part of the referring item's hash: editing the field moves the computed
result, not the referring item's content hash (the target item's own hash moves with the edit exactly
as it does for any field edit).

Bare `DEC-001.name` keeps meaning the calc value. When the target has *both*
a calc value and a field named `name`, the reference resolves to the calc
value and the build warns, naming both and the `DEC-001.$name` spelling that
disambiguates. Every field failure is a loud error at the referring line
naming the field: undeclared (listing the item's declared fields), declared
but empty, list-valued (out of scope), or not a quantity.

## Reading a value from a source file

A number that lives in a spreadsheet export -- a power budget, a measured
table -- can be pulled into a calc block by name instead of being retyped:

```calc
eff = source("analysis/power-budget.csv", "tps62913_half_load_eff") | 1
P   = source("analysis/power-budget.csv", "rail_3v3_power") | W
```

The file is an ordinary repo-local [citation](markdown.md#citing-a-datasheet)
**declared on the same item** (`citations: [{path: analysis/power-budget.csv}]`);
a citation on another item, or a remote URL, does not authorize the read. The
CSV is a `key,value` table (extra columns are allowed for your own notes):

```csv
key,value,source_note
tps62913_half_load_eff,0.93,TPS62913 datasheet rev E figure at half load
```

`refdes fetch` reads the file once, pins each key you used in
`.refdes/citations.yaml`, and from then on `check` and `build` read only that
lockfile -- they never open the CSV. The rules that keep a wrong number from
slipping in:

- **Exact key, one row.** A missing key, a duplicated key, a duplicated
  `key`/`value` header, a blank or non-numeric cell, `100 mW`, `1,000`,
  `1_000`, non-ASCII digits, or an overflow is an error at fetch time and
  leaves the previous pin untouched.
- **The unit is yours to declare, and is mandatory** -- `| 1` for a
  dimensionless value. It *labels* the file's bare number: `1850` in a
  milliwatt sheet under `| W` shows as `1850 W`, on purpose, so the mismatch is
  visible instead of quietly converted. `refdes fetch --update` also prints an
  advisory warning when a value changes by exactly 1000x.
- **A tolerance goes on the calc line**: `source(...) ± 2 % | 1`.
- `source(...)` must be the whole right-hand side (not inside an expression),
  and is not callable from a project equation.

An `.xlsx` citation also works when the optional `refdes[xlsx]` extra is
installed. Its source key is an Excel defined name pointing to one numeric
cell. A workbook-scoped name can be used as-is; a sheet-scoped name can be
written as `Sheet1!case_rise`. An unqualified name resolves to a sheet-scoped
name when exactly one sheet defines it. If several sheets define it, qualify
the key. A qualified key only searches that sheet. For example:

```calc
rise = source("analysis/thermal-model.xlsx", "Sheet1!case_rise") | delta_degC
```

The XLSX reader uses the workbook's saved numeric result for a formula; it
does not calculate formulas. Open and save a workbook in a calculating
application before fetching a formula that has no cached value. The same
`fetch --update` acceptance and locked-value rules below apply to XLSX. The
browser editor's source picker lists a cited workbook's defined names for
you, qualified as above — see
[the picker](markdown.md#picking-a-source-value-in-the-browser-editor).

### When the file changes

A changed source file **warns loudly; it does not fail the build**, and the
build keeps using the reviewed, locked value until you accept the change:

```
WARNING <project> — SOURCE FILE CHANGED: 'analysis/power-budget.csv' no longer matches its pin, but the build is still using the LOCKED values, not the file -- 'rail_3v3_power': locked 1.85, file now 2.3 (CHANGED) [used by LOG-PWR-001]. Review the change, then accept it with: refdes fetch --update --path analysis/power-budget.csv
```

Under each affected calc row on the rendered item a condensed form of the
same warning shows: `⚠ analysis/power-budget.csv changed: 'rail_3v3_power'
locked 1.85, file now 2.3 (CHANGED) -- accept with: refdes fetch --update
--path analysis/power-budget.csv`.
`refdes fetch --update` is the acceptance gate: it prints
`analysis/power-budget.csv: rail_3v3_power: 1.85 -> 2.3`, re-pins the file and
its values together, and the next build uses `2.3`. CI can promote the warning
to an error with `--require-citations`. The locked value is part of the item's
content hash (from `hash_format` 4), so an accepted update marks the item changed
even though its text did not; an unrelated edit elsewhere in the file does not.
Design: [calc-sources](design/calc-sources.md).

## Referencing results in prose

```markdown
The converter loses {{P_diss}} over {{A_board}} of board.
```

→ "The converter loses 0.2981 W over 1.26 in² of board."

A reference can ask for a different presentation unit, the same `| unit` form
as a calc line:

```markdown
The converter loses {{P_diss | mW}}.
```

→ "The converter loses 298.1 mW." — a unit of the wrong dimension is a build
error at the reference, never a silent fallback to the calc's own unit.

A `{{name}}` that does not match a calc value in the same item is a warning and is
left as written.

## Writing units

A bare token after a number is always read as a unit. Units contain no internal
whitespace:

| Write | Not |
|---|---|
| `2 W/in^2` | `2 W / in^2` |
| `9.81 m/s^2` | `9.81 m / s^2` |
| `47 uF` | `47 micro farad` |
| `N·m` | `N*m` (outside brackets) |

Separators inside a unit are `/` for division, `·` for product, and `^` for
exponent. `µ`, `μ`, and `u` all work as the micro prefix; `Ω` and `ohm` both work.

Which of the three you write does not survive to the page: a micro value always
displays with the SI micro sign, so `47 uF` renders as `47 µF`. Refdes pins that
spelling rather than taking the units library's, because the library spells it
`µ` up to pint 0.25 and `μ` from 0.26 on — two code points that look identical,
and a different pint on every Python version.

### `mil` and house units

`mil` and `mils` mean 0.001 inch, as they do on every PCB. The underlying units
library reads a bare "mil" as the *angular* mil — a dimensionless artillery unit —
so Refdes aliases it. They display as `th` (thou), which is the same unit under its
unambiguous name.

Add your own aliases in `refdes-project.yaml`:

```yaml
units:
  aliases:
    sq: inch**2
```

Verified working out of the box: `thou`, `degC`, `delta_degC`, `dBm`, `ppm`, `uF`,
`uH`, `GHz`, `mAh`, `oz`, `ohm`, `kWh`. **`AWG` is not a unit** — it is a gauge
scale, not a measure, so write the actual diameter or area.

`degC` is an *offset* unit (its zero is not physical zero), so it cannot be
multiplied, divided, or scaled — only added to, or subtracted from, an
absolute temperature. A thermal resistance written in `K/W` (kelvin per watt,
a temperature *rise* per watt) multiplied by a power is a scaling of a
temperature difference, not of an absolute temperature, so put the difference
in a `delta_` unit:

```calc
P_stage = 0.30 W
Rth = 42 delta_degC/W
T_case = 55 degC + P_stage * Rth | degC
```

Writing `Rth = 42 K/W` in the same expression fails: adding a scaled `K/W`
to `55 degC` mixes an offset unit with a product, and the message is the
underlying units library's own — `calc 'T_case': Ambiguous operation with
offset unit (degree_Celsius, kelvin)`. Use `delta_degC` for any rise, drop,
or per-watt temperature. `K` and `delta_degC` are the same size and
interconvert; `degC` is `K` with a 273.15 offset, and it is that offset that
refuses the multiply.

### Brackets are the escape hatch

`[...]` makes a unit explicit, and anything goes inside — including `*`:

```calc
t  = 0.5 [h]        # half an hour, even if a variable `h` exists
tq = 2 [N*m]
```

### Unit / variable collisions

Single-letter variables collide with SI units constantly — `A` for area, `C` for
capacitance, `L` for inductance, `R` for resistance. This is normal engineering
notation, so a collision is a **warning, not an error**:

```
WARNING calc P: `1.2 A` reads 'A' as a unit, but a variable of that name is also
        defined here. Write `1.2 [A]` to silence this, or rename the variable if
        you meant to multiply.
```

The unit reading always wins, because juxtaposition never means multiplication in
this language — `1.2 A` has exactly one parse. The warning exists only in case you
believed it meant `1.2 * A`. Brackets silence it.

A unit inside a compound is never flagged: `5 W/h` cannot mean anything but watts
per hour.

## Unit assertions

`name = expression | unit` declares what the result must be and what unit to
present it in:

```calc
P = V_out / I_load | W
```

```
ERROR calc P: declared as W but the expression evaluates to V/A
```

Whitespace around `|` is optional, and the unit accepts everything a quantity
accepts — compounds like `W/in^2`, house units, aliases. A tolerance goes on
the expression, before the unit: `V = 12 V ± 5% | mV`.

Assertions also **pin the display unit**, which is why `P_dens = ... | W/in^2`
reports `0.2366 W/in²` rather than `236.6 mW/in²` — matching the bound it is
checked against. Use them wherever getting the dimension wrong would be
expensive.

> **Note:** the older spelling, `name : unit = expression`, is retired —
> the build reports an error naming the exact fix on every line that still
> uses it. `refdes calc-rewrite` converts a project to the `| unit` form in
> one transactional pass (it verifies every calc still evaluates to the
> same value and unit, carries baselines and seals forward, and leaves
> sealed append-only entries untouched — see its `--help`).

## Tolerances

```calc
V_in = 12 V ± 5%          # or +/- for ASCII
V_ref = 2.5 V ± 10 mV     # absolute tolerance
```

Both forms produce an interval carried through every later expression:

```
V_in = 12 V ± 5%   →  12 V      11.4 V … 12.6 V
P    = V_in * 2 A  →  24 W      22.8 W … 25.2 W
```

Only one `±` per assignment, and it may not be applied to a value that already has
a tolerance.

**Interval widths are conservative.** A variable appearing more than once in an
expression is treated as independent at each occurrence, so `x - x` reports a
non-zero width. This is exact for monotonic expressions — most power and thermal
arithmetic — and loose otherwise.

## Display units

Derived results collapse to named units where that is clearer:

| Computed | Displayed |
|---|---|
| `volt * ampere` | `1 W` |
| `millivolt / ampere` | `1 mΩ` |
| `1 / microsecond` | `1 MHz` |

But a unit you wrote yourself is never rewritten. `1.4 inch` stays inches,
`0.5 h` stays hours, `W/in^2` stays per square inch. Only compound and reciprocal
results are candidates for renaming, and only sub-products are collapsed — in
`volt*ampere/inch**2`, the `volt*ampere` becomes `W` and your `inch**2` is left
exactly as written.

Which units are candidates is set by `units.preferred` in
[`refdes-project.yaml`](schema-reference.md). Only single-symbol units belong there.

## Functions

`sqrt`, `abs`, `min`, `max`, `exp`, `ln`, `log10`.

`exp`, `ln`, and `log10` require dimensionless arguments. `min` and `max` take
any number of arguments. Trigonometric functions are **not** available — intervals
through non-monotonic functions need range analysis that is not implemented, and
silently under-wide bounds would be worse than no support.

## Project equations

A formula you retype per output, per rail, per input is a formula you will get
wrong in one of them. `equations:` is a project setting, so it lives in
[`refdes-project.yaml`](schema-reference.md), and declares named expressions
callable from any calc block on the site:

```yaml
equations:
  current_limit:
    params: [K, V, R]
    expr: K * V / R
    note: TPS1H200A datasheet p.22
```

```calc
CLIM_out1 = current_limit(2500, 0.8 V, 3.3 kohm) ± 15% | A
```

`note:` is provenance — a datasheet page, an application note — and nothing at
build time reads it. It is there so the person correcting the formula knows
where it came from.

Calling an equation is not a new evaluator: the arguments bind to `params` and
the body is evaluated exactly as if you had written it inline. Two things follow
from that:

- **Units come from the arguments.** Parameters declare no dimensions; the body's
  arithmetic has them. `current_limit` returns amps because `V / kohm` does, and
  passing `3.3 kg` where a resistance belongs is an ordinary dimensionality error
  at the call site — `declared as A but the expression evaluates to V/kg` — not a
  new error to learn.
- **Tolerances propagate.** `± 15%` on an equation result behaves exactly as it
  does on any other expression, and a tolerance carried by an argument reaches the
  result through it.

Three rules:

- An equation may call another equation. A cycle is a build error naming the path
  that closes the loop — `equation cycle: a -> b -> a` — the way a `blocked_by`
  cycle already is.
- An equation cannot shadow a built-in. `sqrt` has to mean one thing everywhere on
  the site, so redefining it is rejected rather than silently preferred.
- Arity is checked against `params` by the same call path that checks `sqrt()`
  takes its one argument: `current_limit() takes 3 argument(s) (K, V, R), got 2`.

The namespace is project-wide, like `units:`. Equations are not board-specific,
and two boards defining `current_limit` differently would create a resolution
question that needn't exist.

## Solving for an unknown

A line whose value you don't know can name the question instead of the answer:
put `?` after the `=`, write the expression with the unknown in it, give the
target the expression has to reach, and give the range the answer lives in.

```calc
V_out = 3.3 V
V_ref = 0.8 V
R_top = 10 kohm
R_bot = ? V_ref * (1 + R_top/R_bot) = V_out over 1 kohm .. 1 Mohm
```

```
R_bot = ? V_ref * (1 + R_top/R_bot) = V_out over 1 kohm .. 1 Mohm  → 3.2 kohm
```

The unknown is the name on the left, and it is the only unknown on the line.
The search is numeric — it bisects the range, evaluating the expression at
trial values exactly as any other line is evaluated — so units, functions,
`source()` and cross-item references all work inside a solve expression. The
root is assigned as an ordinary calc value: later lines, `{{R_bot}}` and other
items' references see `3.2 kohm` the same as any assignment, and the row sits
in the block's table and the editor's live calc column like any row.

Everything the line uses must already be assigned above it, exactly as on an
ordinary line — that is why `V_out` is defined first. You can inline it
instead (`= V_ref * (1 + R_top/R_bot) = 3.3 V over ...`) as long as every name
in the expression is in scope.

The range is required, and its endpoints must straddle the answer: the
expression sits on one side of the target at one end and on the other side at
the other end. `…` separates the bounds, and `..` is its ASCII spelling —
`over 1 kohm .. 1 Mohm` and `over 1 kohm … 1 Mohm` are the same line. The
bounds carry the unknown's unit, which is how the line knows `R_bot` is a
resistance.

### `near E96`: the real parts around the answer

Pick-the-part is a human decision, so the row can show the two series values
flanking the root and what the expression yields at each:

```calc
R_bot = ? V_ref * (1 + R_top/R_bot) = V_out over 1 kohm .. 1 Mohm near E96
```

```
R_bot = ...  → 3.2 kohm    E96: 3.16 kohm → 3.332 V (prefer) · 3.24 kohm → 3.269 V
```

`prefer` marks the side that does not undershoot the target: at `3.16 kohm`
the divider gives `3.332 V`, above the `3.3 V` target; at `3.24 kohm` it gives
`3.269 V`, below. `near E24` does the same with 5% values, for which the
nearby `3.30 kohm` gives `3.224 V`. This is presentation only: the computed
and hashed value is the root, and the series note appears in the rendered
table, the live calc column and the CLI — never in your source text.

### When a solve line does not solve

- **The root is not bracketed.** The endpoints put the expression on the same
  side of the target at both ends, so the range is too narrow, too wide, or
  aimed at the wrong branch. The report names the endpoint values.
- **The expression leaves the reals inside the range** — a logarithm of a
  non-positive, a square root of a negative, a division reaching zero at a
  trial. The message names the trial that failed.
- **A dimension disagrees**: a bound with the unknown's unit, a target with
  the expression's unit.

Each is a diagnostic on the row: the row shows no result, the build reports
at the line and continues. A solve line that cannot solve is reported, never
a crash. Design: [calc-solve](design/calc-solve.md).

## Errors you will see

```
cannot add V and A — the units do not match
division by a value whose tolerance range includes zero
unknown unit 'wat'
unknown function 'sin'; available: abs, exp, ln, log10, max, min, sqrt
equation cycle: a -> b -> a
exponent must be dimensionless
declared as W but the expression evaluates to V/A
sqrt() of a negative value (-1) is not a real number — the square root of a negative number has no real value; check the sign of the argument
ln() needs a positive argument, got 0 — a logarithm is undefined at zero and for negative values
exp() overflowed on 10000 — the result is beyond the largest number a float can hold
the expression never reaches 3.3 V over 10 kΩ .. 1 MΩ — it gives 1.6 V at 10 kΩ and 808 mV at 1 MΩ, so it is on the same side of the target at both ends; widen the range, or check that the expression can reach the target at all
the expression is not defined at the low bound of the range (0): ln() needs a positive argument, got 0 — a logarithm is undefined at zero and for negative values
a solve line reads `NAME = ? expression = target over lo .. hi`: expected the word `over` before the search range
```

Every one is a build error. There is no path by which a dimensional mistake
produces a number, and no path by which an expression that leaves the reals
produces a *result* either: `sqrt()` of a negative, a logarithm of zero or a
negative, an `exp` that will not fit a float, and a fractional power of a
negative are all reported on the calc line that asked for them, with the value
that was wrong named in the message.

The domain is checked on every corner of a tolerance range, not just the nominal
value: `v = 5 ± 6` is `[-1, 11]`, and `sqrt(v)` is rejected on its low bound
even though `sqrt(5)` is perfectly real.

Trigonometric functions are not available at all (see [Functions](#functions)),
so there is no `asin(2)` to report on.

## Known limitations

- **Torque reads as energy.** `N·m` and `J` are dimensionally identical, so a
  torque displays as joules, and a `| N*m` assertion does not pin it back. Every
  units library has this; none solve it without a separate notion of quantity
  kind.
- **Solving is numeric, not symbolic.** `NAME = ? expr = target over lo .. hi`
  finds the value by searching the range you give, evaluating the expression
  forward at trial values; it does not rearrange the equation, it takes one
  unknown per line, and a root outside the written bracket stays hidden
  (see [Solving for an unknown](#solving-for-an-unknown)).
