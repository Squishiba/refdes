# Refdes documentation

Reference documentation for hardware design decisions. Typed, linked items with
units-aware math that is evaluated and checked against your declared bounds at
build time.

## Start here

1. **[Getting started](getting-started.md)** — build a working project from an empty
   folder in about ten minutes.
2. **[Concepts](concepts.md)** — the object model, and the five coverage stages
   the whole tool is organised around.

## Guides

| Guide | Covers |
|---|---|
| [The standard library](standard-library.md) | The bundled types and links every project starts with, how to override or extend them, and what each pinned version changed |
| [Authoring items](authoring.md) | The two file formats, fields, bodies, when to use which |
| [Pages](pages.md) | Narrative markdown alongside your items — and pages-only sites |
| [Markdown reference](markdown.md) | Every formatting feature that works in an item body |
| [Navis — flying notes](navis.md) | The one-line `<!--navi: …-->` notes: reading, archiving, restoring them, the site panel, the served preview and editor panels, the serve API |
| [The browser editor](browser-editor.md) | `refdes serve`'s editor and preview: formatting bar, refdes buttons, live calc, font setting, the thread task pane, what it refuses to save |
| [Generated blocks](blocks.md) | `{{index}}`, `{{cascade}}`, `{{compare}}`, `{{tree}}` and `{{calcblock}}` on narrative pages, and the parameters-not-expressions non-goal |
| [IDs](ids.md) | Allocation, prefixes, why numbers are never reused |
| [Links and traceability](links.md) | Link types, back-links, cross-references, hover previews |
| [Math](math.md) | Calc blocks, units, tolerances, brackets, unit assertions, solving for an unknown |
| [Checks](checks.md) | Limits, worst-case evaluation, failing the build |
| [The design log](design-log.md) | Append-only entries, amendments, sealing |
| [Coverage](coverage.md) | Open → addressed → claimed → satisfied → verified |
| [Change tracking](change-tracking.md) | `on_change`, content hashes, auditing suppression |
| [Multiple boards](multi-board.md) | Folders, separate projects, imports, version pinning |
| [Workspaces](workspaces.md) | Grouping boards by product, the two-level layout, the cross-workspace lint |
| [Project lifecycle](lifecycle.md) | draft → `revision` → `release`, the readiness gate, baselines, the diff |
| [Parts](parts.md) | The parts page, exact-string indexing, `drop_in`/`alternate` |

## Reference

| Reference | Covers |
|---|---|
| [Schema reference](schema-reference.md) | Every key in `refdes-project.yaml` and `refdes-schema.yaml` |
| [Vocabulary](vocabulary.md) | Every term the standard resolves to, with its definition |
| [Themes](themes.md) | The built-in theme gallery and its token tables |
| [CLI reference](cli-reference.md) | Every command and flag |
| [Output formats](output.md) | The generated site and `items.json` |
| [Performance](performance.md) | Measured `check`/`build`/`ls`/serve-rebuild times from 0 to 1500 items, and where the time goes |
| [Troubleshooting](troubleshooting.md) | Error messages and what to do about them |
| [Upgrading from 0.5.0](upgrading.md) | The ordered upgrade path, every breaking change with its symptom and fix |

## The one-paragraph version

You write requirements, bounds, tests, components, groups, and log entries
as small files — a YAML list file, or markdown with YAML front-matter. Each
gets a stable ID and typed links to the others. A log entry
that reaches a verdict can contain `calc` blocks whose arithmetic carries real
units and tolerances, and can declare `checks` against a bound's limit. `refdes build`
validates everything, evaluates the math, verifies the checks at the worst-case
tolerance bound, and renders a static HTML site plus a machine-readable
`items.json`. When someone tightens a bound, the build tells you which
decisions just stopped being true.
