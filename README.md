# Refdes

Reference documentation for hardware design decisions. Typed, linked items like
sphinx-needs; authoring ergonomics closer to Quarto; a Doxygen-shaped reference
site. The part that is neither: the math in a document is *evaluated*, carries
units, and is checked against your declared bounds at build time.

A spec change propagates through the arithmetic and tells you which decisions it
just invalidated.

**Full documentation is in [`docs/`](docs/index.md)** — and it is built with
Refdes itself:

```bash
cd docs-site && refdes build   # -> _docs/index.html at the repo root
```

Start with [getting started](docs/getting-started.md) for a ten-minute tutorial, or
[concepts](docs/concepts.md) for the model behind it. Coming from the 0.5.0
release? [Upgrading from 0.5.0](docs/upgrading.md) is the ordered, evidence-based
path. What follows is a summary.

## Install

From PyPI, into a virtual environment:

```bash
python -m venv .venv && ./.venv/bin/python -m pip install refdes
# Windows (PowerShell): .\.venv\Scripts\python.exe -m pip install refdes
```

To work on refdes itself, run `pip install -e .` from a clone of this repository
instead.

## Commands

```bash
refdes init      # write a minimal refdes-project.yaml pointing at the standard library
refdes build     # render _site/ and items.json
refdes check     # validate without rendering; non-zero exit on errors
refdes serve     # preview the site and edit it in a browser, with live calc
refdes index     # print the resolved project as one JSON document on stdout, for tooling
refdes id        # allocate IDs for items that have none, writing them back
refdes audit     # list suppressed fields, resealed entries, board/workspace
                 # moves, baseline diffs, and imports
```

Those are the everyday ones. `refdes --help` lists every command —
including `new`, `schema`, `fetch`, `revision`, `release`, `stub-tests`,
`rename`, `standard`, and `former-ids` — see the
[CLI reference](docs/cli-reference.md). `refdes serve` opens a loopback-only
browser editor over the built site with live inline calc; see
[the browser editor guide](docs/browser-editor.md).

## Editor support

A VS Code extension lives in [`editors/vscode/`](editors/vscode/README.md) —
inline calc results, live diagnostics, ID completion, hover previews,
go-to-definition, and a **Refdes Navis** view of the project's flying notes
with Archive / Restore / Mint keys from the Explorer. Open that folder and
press <kbd>F5</kbd>; there is no build step.

For squiggles without installing anything, [`.vscode/tasks.json`](.vscode/tasks.json)
carries problem matchers that work out of the box.

## Authoring

One object model, two serializations. Rich items get a file; bulk items get a list.

**`items/**/*.md`** — front-matter plus a markdown body, for log entries and anything
with prose, calcs, or options. Not limited to one item: a further `---` starts a
new item's front-matter, and an optional leading block whose only key is
`defaults:` applies to every item that follows, the same way `defaults:` works in
a list file:

```markdown
---
defaults:
  type: log
  prefix: LOG-PWR
---
id: LOG-PWR-001
summary: 3V3 rail regulator topology
---

Body of the first entry.

---
summary: LDO thermal fallback, rejected
---

Body of the second entry. Each item keeps its own body — the next item's
front-matter is where this one ends.
```

**`items/**/*.yaml`** — a list sharing `defaults:`, for bulk requirements:

```yaml
defaults:
  type: requirement
  prefix: REQ-PWR
  owner: J. Bin
items:
  - body: The unit shall operate from 9 V to 36 V.
  - body: Converter efficiency shall exceed 90 % at half load.
```

Leave the `id:` off. `refdes id` allocates the next free number and writes it
into the file, along with the item's immutable surrogate `key:` — the stable
anchor links resolve by (see [IDs](docs/ids.md)). IDs are never derived from
position, so inserting a requirement at the top does not shift anything below
it.

## Math

Restricted expression DSL — assignments, arithmetic, units, and a whitelist of
functions. No loops, conditionals, imports, or attribute access, so a document
cannot execute code and every result is deterministic.

````markdown
```calc
V_out            = 3.3 V
I_load           = 1.2 A
eff              = 0.93
P_diss           = V_out * I_load * (1/eff - 1) | W
A_board          = 1.4 inch * 0.9 inch
P_dens           = P_diss / A_board | W/in^2
```
````

Reference a result inline with `{{P_diss}}`. Units are the type system: `V * A`
yields watts, and `V + A` is a build error rather than a silent wrong answer.

Tolerances propagate as intervals:

```
V_in = 12 V ± 5%     ->   12 V   (11.4 V … 12.6 V)
```

### Writing units

A bare token after a number is always read as a unit. Write them without internal
spaces (`2 W/in^2`, `9.81 m/s^2`) and use `·` for products (`N·m`).

**Brackets are the escape hatch.** `0.5 [h]` is unambiguously half an hour even
when a variable named `h` is in scope, and anything goes inside them, including
`*`:

```
tq = 2 [N*m]
```

Single-letter variables collide with SI units constantly — `A` for area, `C` for
capacitance, `L` for inductance, `R` for resistance. That is normal engineering
notation, so a collision is a **warning, not an error**: juxtaposition never means
multiplication, so `1.2 A` has exactly one parse and the unit reading always wins.
The warning exists only in case you meant `1.2 * A`. Brackets silence it.

Units a compound like `W/h` contains are never flagged — a segment inside a
compound cannot be anything but a unit.

### Unit assertions

`name = expression | unit` declares what the result should be, and fails the
build if the algebra drifts:

```
P = V_out / I_load | W   ->  error: declared as W but the expression evaluates to V/A
```

It also pins the display unit, which is why `P_dens = ... | W/in^2` reports
`0.2366 W/in²` rather than `236.6 mW/in²` — matching the bound it is checked
against. Annotations are optional; use them where getting the dimension wrong would
be expensive.

## Checks

A bound declares a limit; a log entry declares what it is checking:

```yaml
# in the bound
limit: "<= 0.15 W/in^2"

# in the log entry
checks:
  - value: P_dens
    against: BND-THM-001
```

`refdes check` fails the build when the value violates the limit, evaluated at
the **worst-case tolerance bound**, not the nominal.

## Change tracking

Every field declares what a change to it means:

| mode | timeline | baseline diff | invalidates downstream |
|---|---|---|---|
| `invalidate` | yes | yes | yes |
| `timeline` | yes | no | no |
| `ignore` | no | no | no |

The timeline column is design intent for the parked git-history layer, so
`timeline` and `ignore` behave identically today — except on a captured
history-backed log entry, whose digest covers every field, so a `timeline`
change there surfaces as the "edited after captured" warning. Set per field in
the schema (a project's own fields in `refdes-schema.yaml`; the project-wide
default in `on_change:` in `refdes-project.yaml`), overridable per item (an
omitted `reason:` on a field override is a warning). The content hash is
computed over `invalidate` fields only, which is what stops an owner change
from marking fifty links suspect.

`refdes audit` lists everything currently suppressed. Suppression is allowed;
invisible suppression is not.

## The design log

A dated, append-only record of how the design actually got where it is — the
measurements, the dead ends, the reasoning between a requirement being handed to
you and a verdict being reached. It is one type: an entry that only narrates sets
`summary` and a body, and one that also settles something adds `status`, `options`
and `checks` to the same type. (A separate `decision` type existed through
`hardware@2`; `hardware@3` merged it in.)

```yaml
defaults:
  type: log
  prefix: LOG-A
  board: board-a
  author: J. Bin
items:
  - id: LOG-A-005
    date: 2026-03-16
    summary: Thermal check fails; power stage is over the density budget.
    addresses: [BND-THM-001]
    body: |
      Three ways out, none chosen yet: widen the allocation, improve efficiency,
      or renegotiate the 0.15 W/in² figure...
```

That `board: board-a` is the reserved `board:` key (see Multiple boards
below): the entry is scoped to that registered board like any other item, and
naming one the `boards:` registry does not declare is a build error.

Entries are append-only: corrections are appended, exactly as in a paper
notebook where you strike through and initial rather than erase. Under the
bundled `hardware@3` standard the log is backed by **captured history**: an
edit is never a build error, and once an entry has been captured
(`refdes history capture LOG-A-003`), editing it is reported on every
`check` and `build`:

```
WARNING items/board-a/log.yaml:47 [LOG-A-003] — LOG-A-003: edited after captured
        -- current semantic content differs from the snapshot in captured event
        1fa0259e-1c70-52ff-8fef-37ad1b96180b. If the edit was a correction,
        revert it and append a new entry with `amends: [LOG-A-003]` instead;
        otherwise there is nothing to do. See
        https://squishiba.github.io/refdes/troubleshooting.html#the-design-log.
```

A project on `hardware@1`/`hardware@2`, or one that sets `sealing: build` for
`log`, **seals** entries on first build instead: editing or deleting one then
fails the build, and `--reseal` accepts a deliberate override, reported by
`refdes audit` so it is always visible. See
[the design log](docs/design-log.md#append-only).

Neither can *prevent* an edit — no file-based tool can. Both detect one (a
history-backed entry once it has been captured), which is what actually matters.

## Coverage

Five separate questions, deliberately not collapsed into one flag:

| stage | meaning |
|---|---|
| `open` | nothing references it at all |
| `addressed` | a log entry works on it |
| `claimed` | an entry claims to meet it, verdict not settled |
| `satisfied` | a settled verdict entry or component claims to meet it |
| `verified` | a test proves it |

A requirement can be satisfied without being verified, and addressed without being
satisfied. Collapsing those is how open work goes missing. `coverage.html` sorts
the least-covered first, and the same data is in `items.json` under `coverage`.

## Multiple boards

For a family of boards in one repo, use folders and per-board prefixes
(`REQ-A-PWR`, `REQ-B-PWR`, `IFC-*` for anything shared). Links, checks, and
back-links all work across folders with no extra machinery.

Register the boards to get more than organisation — per-board pages, a token
lint, and drift tracking when a file moves:

```yaml
boards:
  board-a:
    label: "Board A"
    token: A          # optional; checked against item id prefixes
  board-b:
    label: "Board B"
    token: B
```

A board is the first path segment under `items/`, matched against this
registry. `boards:` is entirely **opt-in** — absent, nothing here does
anything, and every item's board stays unset. Override the path for one item
(or a whole file, in `defaults:`) with the reserved `board:` key, the same way
`prefix:` overrides a file's default prefix; naming an unregistered board is a
build error, not a silent no-op.

Each registered board gets its own scoped `document-<board>.html`,
`coverage-<board>.html`, `log-<board>.html`, `summary-<board>.html`, and
`tree-<board>.html` alongside the unchanged project-wide versions — handing
`document-board-a.html` to Board A's team shows only their items. If a board declares `token:`, the
build warns when an item's id prefix does not contain it — a lint, not a
rename. `.refdes/boards.yaml` records which board each item was on at the last
build (commit it, the same as `.refdes/ids.yaml`); moving a file into a
different board's folder warns on the next build instead of silently
re-scoping it. This repo's own [`items/`](items/) and
[`refdes-project.yaml`](refdes-project.yaml) register two boards as a worked
example. See [multiple boards](docs/multi-board.md)
for the rest, including per-board token linting and drift acceptance.

When boards need to ship, version, or be owned separately, split them into projects
and import the shared one:

```yaml
imports:
  - name: platform
    items: ../platform-interfaces/_site/items.json
    version: "2026.3"
```

You import the built **artifact**, not the source tree, because a shared interface
spec is a dependency with a version — you qualify a board against rev C and upgrade
deliberately. Reading a live source folder gives you a spec that shifts under you
between builds.

Imported items are read-only: you link to them, check against their limits, and get
a reference page showing which of *your* items depend on them. Their exported
surrogate keys let writable loads freeze those links as `DISPLAY-ID@key`, so an
upstream display-ID rename refreshes the readable half without retargeting the
link. They are excluded from your coverage and validation, and they keep the
content hash their own project computed. A version mismatch, ID collision, or
surrogate-key collision is a hard error.

**IDs must be unique across every project you import.** Give each project its own
prefix. If you may ever split boards apart, adopt board-token prefixes now
(`REQ-A-PWR-001`) — it costs nothing today and IDs are frozen once baselined.

## Project lifecycle

Three states, two commands, no flags on either. **draft** is the state a
project is in when nothing has been stamped — not a command, nothing to
run; `check`/`build` stay exactly as permissive as always.

```bash
refdes revision rev-c   # cuts an internal checkpoint, unconditionally
refdes release  rev-b   # runs the full readiness gate, stamps only if it passes
```

`release` fails safely and says exactly what's blocking — running it when
you're not ready *is* the check, which is why there's no `--dry-run`.
Both write `.refdes/baselines/<name>.yaml`, a content-hash snapshot of
every local item; re-stamping the same name with the same content is a
no-op, with different content it's an error — a name is a permanent label
once written. `refdes audit` reports what's changed since the last
revision and since the last release. See [project lifecycle](docs/lifecycle.md).

## Output

`_site/` is static HTML — no server, no build step for the reader, works with JS
disabled. Cross-references get hover previews (keyboard-accessible, Escape to
dismiss, tap on touch) showing the target's fields and current check state.

`summary.html` is the design-review page. `index.html` says what exists; the summary
says what to worry about:

- **Margins** — every check ranked by worst-case slack against its limit, tightest
  first. Pass/fail hides the difference between clearing a thermal limit by 3% and
  clearing it by 200%; only one of those survives a hot day.
- **Computed values** — every number every calc block produces, in one table.
- **Not linked to anything** — where traceability quietly stops. A bound that is
  *checked against* counts as traced, even though a check creates no link edge.

`_site/items.json` is the machine-readable export, margins included. Anything
downstream should read that, not the HTML.

## Not built yet

- **Git history layer** — field-level diffs, item timelines, and true
  edge-scoped suspect links. Baselines (`refdes revision`/`refdes release`)
  and the item-scoped diff between them *are* built, and need no git reader
  at all — see [project lifecycle](docs/lifecycle.md). What's left needs
  actual history: *what* changed within an item, not just that it did.
- **Federated view** — one combined site across several *projects* (not to
  be confused with [workspaces](docs/workspaces.md), which group boards
  inside one project), with cross-project back-links and an
  interface-compliance matrix. Individual projects import and build
  correctly today; the federated view does not exist.
- **Solving for unknowns** — `sympy` symbolic solve. Forward evaluation only today.
- **Client-side search** and query blocks in narrative pages.
- **Typeset math** — calc blocks render as clean tables; KaTeX can be vendored later.
- **Spreadsheet import**, KiCad/BOM extraction, Monte Carlo, trig functions.

## Known limitations

- **Torque reads as energy.** `N·m` and `J` are dimensionally identical, so a
  torque collapses to joules on display, and a `| N*m` assertion does not pin it
  back. Every units library has this problem; none solve it without a
  separate notion of quantity kind.
- **Interval widths are conservative.** A variable appearing more than once in an
  expression is treated as independent at each occurrence, so `x - x` reports a
  non-zero width. Exact for monotonic expressions, loose otherwise.

## Tests

```bash
./.venv/bin/python -m pytest tests/ -q
# Parallel: ./.venv/bin/python -m pytest -q -n 4 --dist worksteal
# Windows (PowerShell): .\.venv\Scripts\python.exe -m pytest tests/ -q
```

The suite covers the invariants that must not quietly break: IDs never shift or get
reused, the DSL cannot execute code, the content hash follows the `on_change`
policy exactly, and checks use the worst-case bound.

Two Windows-only defect classes — multi-line fixtures written in text mode
(Windows rewrites `\n` to `\r\n`) in tests that assert on raw bytes, and
`os.path.relpath` results reaching strings without `/` normalization — are
policed by `tests/test_crossplatform_lint.py`. Its pre-existing hits are
frozen in `tests/crossplatform_lint_baseline.json`, and the test fails when any
file's count rises — or falls, since the baseline only ratchets down; lower it
with `python tests/crossplatform_lint_baseline_update.py` and commit the
lowered baseline in the same PR.

## Releasing

The CLI ships to PyPI and the extension to the VS Code Marketplace. They version
independently — a calc fix bumps only `pyproject.toml`, an autocomplete fix only
`editors/vscode/package.json`.

```bash
python release.py cli 0.1.1
python release.py extension 0.2.0
```

The script bumps the version, wipes stale build output, rebuilds, and validates —
in that order, because building before bumping ships stale metadata, and
`twine upload dist/*` will happily upload a leftover wheel next to the new one. It
refuses on a dirty tree, on a version that is not higher than the current one, and
on a version already published to PyPI.

It stops before uploading and prints the remaining commands. **Neither registry ever
lets you overwrite or reuse a version**, so publishing stays a separate, deliberate
step. Add `--dry-run` to run the checks and change nothing.
