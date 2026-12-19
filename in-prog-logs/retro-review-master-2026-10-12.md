# Refdes retrospective review — consolidated findings

This is the single refdes finding inventory from 163 merged PRs. It contains
each of the 502 findings exactly once, grouped by affected area and marked
with its original severity and its disposition at `8ff0cc8c74b6c4839108327e03a4c3d9d0048903`.
The Paseo archive guard is a separate project; its 19 findings are in
[the archive-guard review](paseo-archive-guard-review-findings-2026-10-06.md).

**Current checkout:** `8b6a52e63b93e02f93e56242a75eca2b8cc94271`. The baseline dispositions below are a
historical snapshot. Later merged changes, including the HIGH fixes listed
below, have not been rechecked finding by finding for every MEDIUM and LOW.
Do not treat the baseline PRESENT count as today's open count.
The full suite on this checkout passed with loopback socket access:
**3,602 passed, 2 skipped, exit 0** (2026-10-12).

## Coverage at the review baseline

| Original severity | Present | Fixed | Historical only | Not applicable | Total |
|---|---:|---:|---:|---:|---:|
| HIGH | 7 | 3 | 0 | 0 | 10 |
| MEDIUM | 95 | 18 | 9 | 0 | 122 |
| LOW | 313 | 23 | 33 | 1 | 370 |
| **Total** | **415** | **44** | **42** | **1** | **502** |

## Original HIGH findings and subsequent fixes

All ten original HIGHs have a recorded fix on current main. Seven were
PRESENT at the review baseline and were addressed in merged PRs #179–#182;
three were already FIXED at the baseline. The fix logs record regression
tests and green full suites. This table does not imply that every later
change has been regression audited against each scenario.

| Finding | Affected behavior | Fix record |
|---|---|---|
| DOC-REMEDY-001 | `former-ids propose` rewrites item files silently (even on exit=1) while three places promise it writes none without `--confirm` | Fixed before the baseline (#97 follow-up) |
| DOC-REMEDY-002 | The documented remedy `refdes fetch --path <path>` cannot restore a missing kept copy — it skips, makes no network call, and still prints `kept`. | Merged fix #182 (`b7cc823`) |
| DOC-REMEDY-003 | The new `amends: [...]` remedy is emitted for every captured item, but `amends:` is a `log`-only link, so following it errors. | Merged fix #180 (`71f981b`) |
| DOC-SCOPE-001 | Recommended list file uses `defaults:` + top-level sequence; `parse_list_file` hard-rejects it, so skeleton and §7.2 fixture don't load. | Merged fix #181 (`0686099`) |
| TEST-PORT-001 | `test_compare_renders_pass_and_fail_columns` failed at the merge commit because the assertion expected U+00B5 µ while pint 0.26.1 rendered U+03BC μ. Resolved later by PR #47; the current test passes. | Fixed before the baseline (#47) |
| CITE-LOCK-001 | `_extract_source_values` passes `label=` to `PdfReader.extract`, which lacks the kwarg — `refdes fetch` dies with uncaught TypeError on any PDF `source()` line. | Fixed before the baseline (#68) |
| WRITE-CONCUR-001 | A losing writer's `_undo_accept` rollback of `.refdes/citations.yaml` restores base bytes, destroying the winner's pins; project then fails `refdes check`. | Merged fix #182 (`b7cc823`) |
| SEAL-ORPHAN-001 | `_orphan_is_history_backed` mis-parses any hyphenated type prefix, so `build --reseal` drops a history-backed legacy seal record and `check` calls its deletion an error | Merged fix #180 (`71f981b`) |
| TXN-ROLLBACK-001 | New rollback handler calls `_rollback()` while `refresh_rewrites` is still empty, so display-half refresh writes land and "rolled back." is printed falsely. | Merged fix #179 (`56628dc`) |
| KEY-GUARD-001 | the "refused write means the write did not happen" invariant covers only two of three refusal channels; the parse-guard rollback leaves an in-memory key and a composite naming a key that never reached disk. | Merged fix #179 (`56628dc`) |

## Affected areas

These are finding families for triage, not one fix ticket each. Their
baseline PRESENT counts may have fallen since the baseline commit.

| Area | What it affects | H | M | L | Present at baseline | Total |
|---|---|---:|---:|---:|---:|---:|
| [DOC-REMEDY](#doc-remedy) | Docs prescribe a remedy or behaviour that does not exist | 3 | 13 | 4 | 15 | 20 |
| [DOC-SCOPE](#doc-scope) | A design doc states a false premise about the surrounding system | 1 | 18 | 1 | 13 | 20 |
| [TEST-PORT](#test-port) | A test or CI leg is not portable or not actually exercised | 1 | 7 | 4 | 8 | 12 |
| [CITE-LOCK](#cite-lock) | The citation lockfile's recorded state is trusted over the disk | 1 | 5 | 8 | 11 | 14 |
| [WRITE-CONCUR](#write-concur) | Two cooperating writers are not actually excluded | 1 | 2 | 4 | 6 | 7 |
| [SEAL-ORPHAN](#seal-orphan) | A legacy seal record is misclassified and can be deleted | 1 | 0 | 18 | 19 | 19 |
| [TXN-ROLLBACK](#txn-rollback) | A rollback cannot undo what already landed | 1 | 0 | 4 | 4 | 5 |
| [KEY-GUARD](#key-guard) | The parse guard's refusal is not reported to the caller that filters on it | 1 | 0 | 2 | 3 | 3 |
| [DOC-DRIFT](#doc-drift) | Docs assert counts, citations, or inventories that the tree contradicts | 0 | 20 | 190 | 183 | 210 |
| [TEST-GAP](#test-gap) | A test cannot fail, or the behaviour it should pin is untested | 0 | 11 | 18 | 28 | 29 |
| [EDITOR-API](#editor-api) | Preview and edit endpoints disagree about the same question | 0 | 9 | 9 | 18 | 18 |
| [REPORT-DRIFT](#report-drift) | A PR body, changelog, or in-prog log states figures that do not reproduce | 0 | 5 | 32 | 11 | 37 |
| [SCHEMA-VALID](#schema-valid) | Validation accepts a shape the rest of the system cannot handle | 0 | 5 | 12 | 16 | 17 |
| [DIAG-TRACE](#diag-trace) | A diagnostic promises no traceback and delivers one | 0 | 5 | 3 | 5 | 8 |
| [CALC-ANCHOR](#calc-anchor) | Calc-block anchors and fragments are specified or emitted inconsistently | 0 | 3 | 19 | 20 | 22 |
| [DIAG-WORD](#diag-word) | The same condition is worded differently at each site | 0 | 3 | 5 | 8 | 8 |
| [WRITE-ATOMIC](#write-atomic) | A write can be half-applied while reporting a clean refusal | 0 | 3 | 4 | 4 | 7 |
| [PERF](#perf) | A stated cost or performance claim is wrong or overstated | 0 | 3 | 3 | 6 | 6 |
| [RENDER-ANCHOR](#render-anchor) | Rendered output contains duplicate or misplaced anchors | 0 | 3 | 0 | 3 | 3 |
| [IMAGE-ASSET](#image-asset) | Image and asset paths resolve or freeze more than intended | 0 | 2 | 8 | 10 | 10 |
| [PERM-OWNER](#perm-owner) | A rewrite changes a file's mode or owner | 0 | 2 | 1 | 3 | 3 |
| [EDITOR-DRAFT](#editor-draft) | The browser editor's draft op lifecycle loses or invents operations | 0 | 1 | 10 | 10 | 11 |
| [EDITOR-REVISION](#editor-revision) | A save is accepted or refused without the check it advertises | 0 | 1 | 4 | 4 | 5 |
| [YAML-EDGE](#yaml-edge) | YAML edge cases in keys and duplicate detection | 0 | 1 | 1 | 2 | 2 |
| [CI-LINT](#ci-lint) | The lint/CI gate is weaker or broader than claimed | 0 | 0 | 4 | 3 | 4 |
| [VSCODE](#vscode) | The VS Code extension's behaviour does not match its own contract or tests | 0 | 0 | 2 | 2 | 2 |

## Every finding

Status and evidence level refer to the baseline check. Open a linked PR
report for the original reasoning; the exact current-main-check evidence
is in `.scratch/reviews/current-main-checks/all-results.jsonl` by ID.

### DOC-REMEDY

Docs prescribe a remedy or behaviour that does not exist.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| DOC-REMEDY-001 | [#97](../.scratch/reviews/pr-97.md) | HIGH | FIXED | `former-ids propose` rewrites item files silently (even on exit=1) while three places promise it writes none without `--confirm` | REPRODUCED |
| DOC-REMEDY-002 | [#140](../.scratch/reviews/pr-140.md) | HIGH | PRESENT | The documented remedy `refdes fetch --path <path>` cannot restore a missing kept copy — it skips, makes no network call, and still prints `kept`. | REPRODUCED |
| DOC-REMEDY-003 | [#168](../.scratch/reviews/pr-168.md) | HIGH | PRESENT | The new `amends: [...]` remedy is emitted for every captured item, but `amends:` is a `log`-only link, so following it errors. | REPRODUCED |
| DOC-REMEDY-004 | [#8](../.scratch/reviews/pr-8.md) | MEDIUM | PRESENT | §7.2 entries end with bare `---` plus a fenced ```calc inside YAML; invalid YAML and not the `body: \|` list-file spelling. | REPRODUCED |
| DOC-REMEDY-005 | [#8](../.scratch/reviews/pr-8.md) | MEDIUM | PRESENT | §7.2 citation `{path: datasheets/mp1584.pdf, keep_copy: true}` is a build error; the "clean" example fails its own build. | REPRODUCED |
| DOC-REMEDY-006 | [#11](../.scratch/reviews/pr-11.md) | MEDIUM | PRESENT | Item with no `status` silently escalates to `error` via `_severity_for`'s default fallback — exactly the failure §4.4 rejects. | REPRODUCED |
| DOC-REMEDY-007 | [#11](../.scratch/reviews/pr-11.md) | MEDIUM | FIXED | `docs/lifecycle.md` claims the diff view reports the status change; `diff_against` is hash-only and never field-level. | REPRODUCED |
| DOC-REMEDY-008 | [#13](../.scratch/reviews/pr-13.md) | MEDIUM | PRESENT | Docs and changelog promise a "project-suppressible" warning; refdes has no project suppression key and no quiet flag, yet the body says the opposite. | REPRODUCED |
| DOC-REMEDY-009 | [#36](../.scratch/reviews/pr-36.md) | MEDIUM | FIXED | New "Known issue" note names the wrong trigger (minted `key:` line, not quoting) and recommends a blank-`id:` workaround that silently burns one id per run. | REPRODUCED |
| DOC-REMEDY-010 | [#39](../.scratch/reviews/pr-39.md) | MEDIUM | PRESENT | Docs never say title-similarity matching is skipped entirely once the baseline carries surrogate keys, while the general sentence still promises it. | REPRODUCED |
| DOC-REMEDY-011 | [#43](../.scratch/reviews/pr-43.md) | MEDIUM | PRESENT | New target-verb check bypassed by a two-hop link rename (`new not in mapping.links`); data lands with only a warning, chain applied one hop, no rollback. | REPRODUCED |
| DOC-REMEDY-012 | [#43](../.scratch/reviews/pr-43.md) | MEDIUM | PRESENT | "No traceback" fix is one exception short: `UnicodeDecodeError` escapes `load_mapping`; and `except OSError` misreports `PermissionError` as a missing file. | REPRODUCED |
| DOC-REMEDY-013 | [#43](../.scratch/reviews/pr-43.md) | MEDIUM | PRESENT | `build --dry-run` documented as skipping only sealing, which the `_load` change made false (now also suppresses key minting/link expansion, diverging from a real build). | REPRODUCED |
| DOC-REMEDY-014 | [#94](../.scratch/reviews/pr-94.md) | MEDIUM | FIXED | New doc pointer `docs/multi-board.md`/`docs/workspaces.md` is a repo-relative path that doesn't exist for installed users (docs not packaged) | REPRODUCED |
| DOC-REMEDY-015 | [#121](../.scratch/reviews/pr-121.md) | MEDIUM | HISTORICAL_ONLY | Sweep's inventory is wrong: eleven surviving `docs/...` literals, not seven; three omitted ones in `serve/upload.py` are the same user-facing category. | CODE_READ |
| DOC-REMEDY-016 | [#121](../.scratch/reviews/pr-121.md) | MEDIUM | PRESENT | The four `--no-write` info lines and `refdes check --help` now point at a Troubleshooting section that documents error shapes, not the keyless/unexpanded state. | REPRODUCED |
| DOC-REMEDY-017 | [#84](../.scratch/reviews/pr-84.md) | LOW | PRESENT | The new "Losing a `key:` line…" troubleshooting remedy tells the user to diagnose with `refdes check`, which is itself a writable load that already minted the replacement key. | REPRODUCED |
| DOC-REMEDY-018 | [#109](../.scratch/reviews/pr-109.md) | LOW | PRESENT | "already covered" is a literal whitelist of seven spellings, so `.vscode/*`, `settings.json`, or a negated glob is missed — and appending after a negated glob wins git's last-match rule. | REPRODUCED |
| DOC-REMEDY-019 | [#109](../.scratch/reviews/pr-109.md) | LOW | PRESENT | the printed note tells the author to add a machine-specific absolute `yaml.schemas` path to their own `.vscode/settings.json` — the exact leak the PR exists to prevent, with no caveat. | REPRODUCED |
| DOC-REMEDY-020 | [#145](../.scratch/reviews/pr-145.md) | LOW | PRESENT | `docs/getting-started.md:83`'s "add those same four lines" has a second exception: `init` writes three when `.vscode/settings.json` already exists. | REPRODUCED |

### DOC-SCOPE

A design doc states a false premise about the surrounding system.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| DOC-SCOPE-001 | [#8](../.scratch/reviews/pr-8.md) | HIGH | PRESENT | Recommended list file uses `defaults:` + top-level sequence; `parse_list_file` hard-rejects it, so skeleton and §7.2 fixture don't load. | REPRODUCED |
| DOC-SCOPE-002 | [#16](../.scratch/reviews/pr-16.md) | MEDIUM | HISTORICAL_ONLY | PR body/in-prog-log claim "2011 passed"; at merge the same 2011 tests include one red (PR 15's micro-sign failure). | DOC_READ |
| DOC-SCOPE-003 | [#16](../.scratch/reviews/pr-16.md) | MEDIUM | PRESENT | §1 says a local `src` is "searched across `site.assets`", but resolution is source-relative-first and only bare filenames search. | REPRODUCED |
| DOC-SCOPE-004 | [#16](../.scratch/reviews/pr-16.md) | MEDIUM | PRESENT | §7.3/§7.5 records "Architecture decided" without citing living-notes §6, which calls serve an optional client proposal. | DOC_READ |
| DOC-SCOPE-005 | [#16](../.scratch/reviews/pr-16.md) | MEDIUM | FIXED | §4 claims "adds no new surface" while D2 puts resolved absolute source path + hash on hover, which `shown()` project-relativises deliberately. | CODE_READ |
| DOC-SCOPE-006 | [#32](../.scratch/reviews/pr-32.md) | MEDIUM | PRESENT | §4 grounds the two-file transaction on the write lock, but that lock is in-process only and the lockfile's revision is never checked, so a concurrent `refdes fetch` is silently overwritten. | CODE_READ |
| DOC-SCOPE-007 | [#32](../.scratch/reviews/pr-32.md) | MEDIUM | FIXED | §7's stated guard (`parse_source_call` returns what it was given) can never succeed — the function returns `None` for any line carrying a unit, which §7 requires. | REPRODUCED |
| DOC-SCOPE-008 | [#33](../.scratch/reviews/pr-33.md) | MEDIUM | PRESENT | §9.2's bare-reference capture scan is specified over `Project.image_results`, which by construction holds no page references, so page captures go through. | REPRODUCED |
| DOC-SCOPE-009 | [#33](../.scratch/reviews/pr-33.md) | MEDIUM | FIXED | §9.1's ambiguity check is keyed on "a different declared directory"; the build errors on any two distinct resolved paths, including nested copies in one directory. | CODE_READ |
| DOC-SCOPE-010 | [#73](../.scratch/reviews/pr-73.md) | MEDIUM | PRESENT | Rewritten paragraph claims an item with no cross-item calc reference hashes as under format 3; `source()` lines also changed at the 3→4 bump | REPRODUCED |
| DOC-SCOPE-011 | [#74](../.scratch/reviews/pr-74.md) | MEDIUM | PRESENT | Replacement bullet claims "every stored hash records the format it was computed under"; pre-keys baselines and legacy scalar seals record none — format is inferred | CODE_READ |
| DOC-SCOPE-012 | [#99](../.scratch/reviews/pr-99.md) | MEDIUM | HISTORICAL_ONLY | Premise "a type that does not exist" is false under the bundled `design-debate` preset — `option` exists there, contradicting a pinned test | CODE_READ |
| DOC-SCOPE-013 | [#101](../.scratch/reviews/pr-101.md) | MEDIUM | PRESENT | §2.1's premise "every mutation path already gates on a human" is false — only `former-ids propose` and `history redact` confirm; a plain `refdes check` rewrites the tree | REPRODUCED |
| DOC-SCOPE-014 | [#101](../.scratch/reviews/pr-101.md) | MEDIUM | PRESENT | §3.1 lists a nonexistent `refdes` field type, and the doc's own quoted `creatable` rule implies it would be `true`, contradicting the work log | CODE_READ |
| DOC-SCOPE-015 | [#144](../.scratch/reviews/pr-144.md) | MEDIUM | HISTORICAL_ONLY | F1's "falsifies a claim the delta makes twice" misrepresents both cited documents, since each names the exception 30–55 lines later. | DOC_READ |
| DOC-SCOPE-016 | [#159](../.scratch/reviews/pr-159.md) | MEDIUM | FIXED | Report's B2 section stops one step short of the cause, and `revise.py:1473-1477`'s comment contradicts it (the rollback does answer, via a different pass that only warns) | REPRODUCED |
| DOC-SCOPE-017 | [#164](../.scratch/reviews/pr-164.md) | MEDIUM | PRESENT | Merged docs claim `design-debate` has a "grouping capability" in seven places, but the preset declares no grouping link or set. | REPRODUCED |
| DOC-SCOPE-018 | [#175](../.scratch/reviews/pr-175.md) | MEDIUM | PRESENT | The note claims the edit is a build error "not the history-backed 'edited after captured' warning", but both fire for any entry with a capture. | REPRODUCED |
| DOC-SCOPE-019 | [#175](../.scratch/reviews/pr-175.md) | MEDIUM | PRESENT | `standards.py:134` docstring says subtypes never inherit `sealing:` (contradicted by its own cited doc and by `standards.py:641`), hiding a real opt-in. | REPRODUCED |
| DOC-SCOPE-020 | [#8](../.scratch/reviews/pr-8.md) | LOW | PRESENT | Calls the 0%-margin check "tightest in this project"; `summary.html` sorts all evaluated checks tightest-first, so failures rank above. | DOC_READ |

### TEST-PORT

A test or CI leg is not portable or not actually exercised.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| TEST-PORT-001 | [#15](../.scratch/reviews/pr-15.md) | HIGH | FIXED | `test_compare_renders_pass_and_fail_columns` failed at the merge commit because the assertion expected U+00B5 µ while pint 0.26.1 rendered U+03BC μ. Resolved later by PR #47; the current test passes. | REPRODUCED |
| TEST-PORT-002 | [#10](../.scratch/reviews/pr-10.md) | MEDIUM | HISTORICAL_ONLY | "Four mechanical ruff fixes" framing hides rewrites to `Client.request` for every serve test and a real 3.13-only `Path.read_text(newline=)` bug fixed silently. | DOC_READ |
| TEST-PORT-003 | [#10](../.scratch/reviews/pr-10.md) | MEDIUM | PRESENT | Windows leg silently runs a different subset than ubuntu: symlink security check skips there, the skip-on-Linux check runs first time only there. | CODE_READ |
| TEST-PORT-004 | [#10](../.scratch/reviews/pr-10.md) | MEDIUM | PRESENT | Matrix pins only 3.11 while the package declares 3.11/3.12/3.13; the version axis is still unproven. | CODE_READ |
| TEST-PORT-005 | [#116](../.scratch/reviews/pr-116.md) | MEDIUM | PRESENT | `app.stop()`'s token-file cleanup is installed only after the startup prints, so a Ctrl+C in that window leaves the credential on disk and emits a traceback, breaking both the notice and the docs' promise. | REPRODUCED |
| TEST-PORT-006 | [#116](../.scratch/reviews/pr-116.md) | MEDIUM | PRESENT | the test added for that promise is the repo's known load-flake — it signals into exactly that window, fails on `returncode == 0`, and stalls60 s; also `skipif`-ed on Windows. | REPRODUCED |
| TEST-PORT-007 | [#142](../.scratch/reviews/pr-142.md) | MEDIUM | PRESENT | The sibling test at :313/:321 still pins the POSIX `strerror` verbatim from the same helper, so the PR's portability purpose is unmet. | CODE_READ |
| TEST-PORT-008 | [#170](../.scratch/reviews/pr-170.md) | MEDIUM | PRESENT | `openpyxl` is added only to the `xlsx` extra, so 8 of 9 new tests skip themselves into a green run for `.[dev]` installers. | REPRODUCED |
| TEST-PORT-009 | [#90](../.scratch/reviews/pr-90.md) | LOW | PRESENT | `README.md:24` and `:391` still lead with the Windows-only command, and the two documents now disagree with no cross-reference. | CODE_READ |
| TEST-PORT-010 | [#134](../.scratch/reviews/pr-134.md) | LOW | PRESENT | The `except OSError` refusal names the item file, not the lock; POSIX flock blocks forever while Windows retries ~10s then raises. | CODE_READ |
| TEST-PORT-011 | [#142](../.scratch/reviews/pr-142.md) | LOW | HISTORICAL_ONLY | The PR body's claim of "the same guard `tests/test_load_time_writes.py` uses" is wrong — that file uses `os.name == "nt"` alone, no root clause. | CODE_READ |
| TEST-PORT-012 | [#152](../.scratch/reviews/pr-152.md) | LOW | HISTORICAL_ONLY | PR body says all 14 new tests are chmod-based/skipped on Windows and root; 13 are — `test_keys_adopt_still_reports_the_operating_system_s_own_reason` is not | DOC_READ |

### CITE-LOCK

The citation lockfile's recorded state is trusted over the disk.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| CITE-LOCK-001 | [#59](../.scratch/reviews/pr-59.md) | HIGH | FIXED | `_extract_source_values` passes `label=` to `PdfReader.extract`, which lacks the kwarg — `refdes fetch` dies with uncaught TypeError on any PDF `source()` line. | REPRODUCED |
| CITE-LOCK-002 | [#117](../.scratch/reviews/pr-117.md) | MEDIUM | PRESENT | the pin column still lies on three other rows (`invalid`/`missing` print `hash-only`, `cache_missing` prints `kept`) while the new docs assert the columns "never contradict each other." | REPRODUCED |
| CITE-LOCK-003 | [#137](../.scratch/reviews/pr-137.md) | MEDIUM | PRESENT | A plain `refdes fetch` on an already-pinned record without `page_count` never counts, so `check` is permanently silent about a wrong `page:`. | REPRODUCED |
| CITE-LOCK-004 | [#137](../.scratch/reviews/pr-137.md) | MEDIUM | PRESENT | `page_count` is trusted with no check that it belongs to the pinned sha256 — a merge can pair one side's hash with the other's count. | REPRODUCED |
| CITE-LOCK-005 | [#138](../.scratch/reviews/pr-138.md) | MEDIUM | PRESENT | The picker's `SourceRefusal` is unreachable on every real `serve` request: `build` already memoized `{}` into `project._source_lock`. | REPRODUCED |
| CITE-LOCK-006 | [#151](../.scratch/reviews/pr-151.md) | MEDIUM | PRESENT | Hash comparison runs against pre-restore identity state, so a genuine restore is refused whenever the target links to an item whose key is currently lost | REPRODUCED |
| CITE-LOCK-007 | [#57](../.scratch/reviews/pr-57.md) | LOW | PRESENT | `serve/sources.py:361` unguarded `int(resolved)` on lockfile `sections` value raises uncaught ValueError instead of SourceRefusal 422. | REPRODUCED |
| CITE-LOCK-008 | [#117](../.scratch/reviews/pr-117.md) | LOW | PRESENT | `kept`/`hash-only` are defined as disk facts but computed from the lockfile's `kept_copy` flag, and a pinned repo-local citation prints `ok hash-only` where "no local copy" is false. | REPRODUCED |
| CITE-LOCK-009 | [#123](../.scratch/reviews/pr-123.md) | LOW | PRESENT | Report calls `.refdes/citations.yaml` "a committed file here"; it is not tracked in this repo. | CODE_READ |
| CITE-LOCK-010 | [#137](../.scratch/reviews/pr-137.md) | LOW | FIXED | `isinstance(count, int)` is true for `bool`, so a lockfile `page_count: true` is read as a count of 1. | REPRODUCED |
| CITE-LOCK-011 | [#137](../.scratch/reviews/pr-137.md) | LOW | PRESENT | A recorded `page_count: 0` folds into the same branch as a missing count, so a claimed-but-unusable count is silently skipped. | REPRODUCED |
| CITE-LOCK-012 | [#138](../.scratch/reviews/pr-138.md) | LOW | PRESENT | On the skip path an invalid recorded count (e.g. `page_count: -3`) is trusted where `_apply_page` would have refused it. | REPRODUCED |
| CITE-LOCK-013 | [#138](../.scratch/reviews/pr-138.md) | LOW | NOT_APPLICABLE | `_key_line` can report a line number for a different record than the message names; also re-parses once per bad record. | CODE_READ |
| CITE-LOCK-014 | [#140](../.scratch/reviews/pr-140.md) | LOW | PRESENT | The same "kept means the bytes are here" lie survives in `references.html.j2` (`copied`) and `refdes index`'s JSON `kept_copy: true`. | REPRODUCED |

### WRITE-CONCUR

Two cooperating writers are not actually excluded.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| WRITE-CONCUR-001 | [#134](../.scratch/reviews/pr-134.md) | HIGH | PRESENT | A losing writer's `_undo_accept` rollback of `.refdes/citations.yaml` restores base bytes, destroying the winner's pins; project then fails `refdes check`. | REPRODUCED |
| WRITE-CONCUR-002 | [#23](../.scratch/reviews/pr-23.md) | MEDIUM | PRESENT | Image decoration pairs HTML from one preview generation with model data from the previous build — no shared lock. | CODE_READ |
| WRITE-CONCUR-003 | [#120](../.scratch/reviews/pr-120.md) | MEDIUM | PRESENT | Fix 2 names one of two shared-staging-name sites; `_atomic_create` at `serve/edit.py:1426` derives the same name, so two `serve` processes collide on create. | REPRODUCED |
| WRITE-CONCUR-004 | [#59](../.scratch/reviews/pr-59.md) | LOW | PRESENT | `_accept_pins` reads and whole-file `os.replace`s the lockfile under only an in-process `threading.Lock`, no expected-revision guard; a concurrent CLI fetch is silently lost. | REPRODUCED |
| WRITE-CONCUR-005 | [#134](../.scratch/reviews/pr-134.md) | LOW | PRESENT | `_accept_pins` docstring's "Called under the write lock" is now ambiguous and, read as the cross-process lock, false. | CODE_READ |
| WRITE-CONCUR-006 | [#136](../.scratch/reviews/pr-136.md) | LOW | FIXED | Docs say the lock serializes saves, but `create_item` takes only the in-process lock, so New Item creations are not serialized across processes. | CODE_READ |
| WRITE-CONCUR-007 | [#162](../.scratch/reviews/pr-162.md) | LOW | PRESENT | `serve/edit.py`'s `_disk_write_lock` docstring understates the guarantee now that it is the shared project write lock. | CODE_READ |

### SEAL-ORPHAN

A legacy seal record is misclassified and can be deleted.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| SEAL-ORPHAN-001 | [#157](../.scratch/reviews/pr-157.md) | HIGH | PRESENT | `_orphan_is_history_backed` mis-parses any hyphenated type prefix, so `build --reseal` drops a history-backed legacy seal record and `check` calls its deletion an error | REPRODUCED |
| SEAL-ORPHAN-002 | [#39](../.scratch/reviews/pr-39.md) | LOW | PRESENT | `migrate-seals` idempotency claim is unconditional, but derived event ids are only stable while a keyless sealed item still exists. | REPRODUCED |
| SEAL-ORPHAN-003 | [#40](../.scratch/reviews/pr-40.md) | LOW | PRESENT | "Hashes carried forward across stamped baselines **and** seal files" describes a path `calc-rewrite` can never take and contradicts the section. | REPRODUCED |
| SEAL-ORPHAN-004 | [#60](../.scratch/reviews/pr-60.md) | LOW | PRESENT | `_mark_sealed`'s "costs no disk read at all / cheap by construction" claim is false for append-only referrers: `is_sealed` re-reads seal YAML per board, once per row. | REPRODUCED |
| SEAL-ORPHAN-005 | [#81](../.scratch/reviews/pr-81.md) | LOW | PRESENT | A malformed `reseals:` list kills every command that reads a seal file with a bare `ValueError` traceback. | REPRODUCED |
| SEAL-ORPHAN-006 | [#81](../.scratch/reviews/pr-81.md) | LOW | PRESENT | An untracked `.refdes/.log-seal-*.tmp` can survive a hard kill, and `.gitignore` has no rule for it. | REPRODUCED |
| SEAL-ORPHAN-007 | [#92](../.scratch/reviews/pr-92.md) | LOW | PRESENT | New sentence says any build creates a seal; code requires a seal-writing build (`--no-write`/`--dry-run` build records none) | REPRODUCED |
| SEAL-ORPHAN-008 | [#92](../.scratch/reviews/pr-92.md) | LOW | PRESENT | `seal.py:376-395` — `verify()` reports nothing at any verbosity for an unsealed append-only entry, leaving the remedy prose-only where a diagnostic existed | REPRODUCED |
| SEAL-ORPHAN-009 | [#128](../.scratch/reviews/pr-128.md) | LOW | PRESENT | New prose says the board is bracketed "when the entry has one", but the label derives from the seal file name, including boards no longer declared. | REPRODUCED |
| SEAL-ORPHAN-010 | [#144](../.scratch/reviews/pr-144.md) | LOW | PRESENT | §1 N6's seal-record field list is wrong: `seal._reseal_event` writes eight fields, not six, for a keyed item. | REPRODUCED |
| SEAL-ORPHAN-011 | [#146](../.scratch/reviews/pr-146.md) | LOW | PRESENT | The new reseal loop runs before `_load_seal_data`'s own shape check, so `reseals: 5` raises `TypeError` instead of the written message. | REPRODUCED |
| SEAL-ORPHAN-012 | [#151](../.scratch/reviews/pr-151.md) | LOW | PRESENT | Guard consults baselines only, though the neighbouring guard treats seals/manifest/history as authoritative; `docs/design/keys.md` claims the hole is closed | CODE_READ |
| SEAL-ORPHAN-013 | [#157](../.scratch/reviews/pr-157.md) | LOW | PRESENT | `build.py:1339` comment still says "until history-backed resealing lands" — this PR is that landing, so it now states the opposite of the code | CODE_READ |
| SEAL-ORPHAN-014 | [#158](../.scratch/reviews/pr-158.md) | LOW | PRESENT | `docs/cli-reference.md` "files this project may have" table still calls `.refdes/log-seal*.yaml` locks, with no note that they are legacy-seal markers under bundled `hardware@3` | DOC_READ |
| SEAL-ORPHAN-015 | [#166](../.scratch/reviews/pr-166.md) | LOW | PRESENT | `docs/vocabulary.md:182` user-facing `log` entry still describes only the captured case, not the uncaptured one. | DOC_READ |
| SEAL-ORPHAN-016 | [#166](../.scratch/reviews/pr-166.md) | LOW | PRESENT | `history.py:751` `except ValueError` doesn't cover the YAML syntax error its comment describes; `ParserError` escapes instead. | REPRODUCED |
| SEAL-ORPHAN-017 | [#166](../.scratch/reviews/pr-166.md) | LOW | PRESENT | `history.py:746-750` duplicates `seal.py:587-590`'s scan and re-reads a seal file `seal.verify` loads one line later. | CODE_READ |
| SEAL-ORPHAN-018 | [#166](../.scratch/reviews/pr-166.md) | LOW | PRESENT | `history.py:741-745` re-reads the entire event store on every build, duplicating I/O `warn_edited_after_captured` already does. | REPRODUCED |
| SEAL-ORPHAN-019 | [#175](../.scratch/reviews/pr-175.md) | LOW | PRESENT | The note is scoped to `check`/`build`, so `release` reports the seal error without naming the overlay as its cause. | REPRODUCED |

### TXN-ROLLBACK

A rollback cannot undo what already landed.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| TXN-ROLLBACK-001 | [#163](../.scratch/reviews/pr-163.md) | HIGH | PRESENT | New rollback handler calls `_rollback()` while `refresh_rewrites` is still empty, so display-half refresh writes land and "rolled back." is printed falsely. | REPRODUCED |
| TXN-ROLLBACK-002 | [#82](../.scratch/reviews/pr-82.md) | LOW | FIXED | The version skew the new unversioned live URL introduces is real and undocumented (wheel 0.5.0 says `hardware@2`, live site serves `hardware@3`). | REPRODUCED |
| TXN-ROLLBACK-003 | [#104](../.scratch/reviews/pr-104.md) | LOW | PRESENT | New early return at `edit.py:412-415` is the only post-`_accept_pins` return that skips `_undo_accept(accept)` | CODE_READ |
| TXN-ROLLBACK-004 | [#171](../.scratch/reviews/pr-171.md) | LOW | PRESENT | A hand-written leading-slash image `src` now anchors at project root instead of resolving filesystem-absolute; change undocumented. | REPRODUCED |
| TXN-ROLLBACK-005 | [#171](../.scratch/reviews/pr-171.md) | LOW | PRESENT | `rewritten_images` can count a rewrite that its own parse guard rolled back, contradicting the "writes that landed" contract. | CODE_READ |

### KEY-GUARD

The parse guard's refusal is not reported to the caller that filters on it.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| KEY-GUARD-001 | [#113](../.scratch/reviews/pr-113.md) | HIGH | PRESENT | the "refused write means the write did not happen" invariant covers only two of three refusal channels; the parse-guard rollback leaves an in-memory key and a composite naming a key that never reached disk. | REPRODUCED |
| KEY-GUARD-002 | [#126](../.scratch/reviews/pr-126.md) | LOW | PRESENT | `docs/ids.md:146` and `docs/design/keys.md:1234` restate the id-reuse guarantee without the unwritable-tree exception the code documents. | REPRODUCED |
| KEY-GUARD-003 | [#130](../.scratch/reviews/pr-130.md) | LOW | PRESENT | `refdes id` writes into the duplicate-keyed file, shifting the line numbers the new error names. | REPRODUCED |

### DOC-DRIFT

Docs assert counts, citations, or inventories that the tree contradicts.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| DOC-DRIFT-001 | [#12](../.scratch/reviews/pr-12.md) | MEDIUM | FIXED | `schema-reference.md:328` still says `check_severity` must be scalar while this PR ships the first bundled standard using the mapping form. | DOC_READ |
| DOC-DRIFT-002 | [#40](../.scratch/reviews/pr-40.md) | MEDIUM | FIXED | Quoted tolerance-refusal transcript is a hybrid of the real run's and dry run's wording, matching neither. | DOC_READ |
| DOC-DRIFT-003 | [#41](../.scratch/reviews/pr-41.md) | MEDIUM | PRESENT | New `key` table row states keys are "minted on first `id` allocation"; they are minted by any writing load. | REPRODUCED |
| DOC-DRIFT-004 | [#82](../.scratch/reviews/pr-82.md) | MEDIUM | PRESENT | `cli.py:819` anchor half of the fix is unpinned — nothing ties the `#candidate-parts-…` fragment to the heading it names. | CODE_READ |
| DOC-DRIFT-005 | [#86](../.scratch/reviews/pr-86.md) | MEDIUM | PRESENT | The editor's free-text filter still matches title+tags only, now disagreeing with `refdes ls` and contradicting `filters.py`'s own docstring invariant. | REPRODUCED |
| DOC-DRIFT-006 | [#91](../.scratch/reviews/pr-91.md) | MEDIUM | PRESENT | `--version` reports the installed distribution's metadata, not the executing code, so the headline "prints the version you actually have" is false under PYTHONPATH shadowing, editable installs, or `python -m` from another checkout. | CODE_READ |
| DOC-DRIFT-007 | [#93](../.scratch/reviews/pr-93.md) | MEDIUM | FIXED | Page teaches the `check_severity` mapping form, then links to `schema-reference.md`/`checks.md`, which say it is illegal | DOC_READ |
| DOC-DRIFT-008 | [#106](../.scratch/reviews/pr-106.md) | MEDIUM | FIXED | README's "no automated or headless test coverage for this extension" is false — `tests/test_vscode_extension.py` is automated headless pytest coverage pinning five invariants. | DOC_READ |
| DOC-DRIFT-009 | [#111](../.scratch/reviews/pr-111.md) | MEDIUM | PRESENT | the `items/` corpus measurement covers 2 of 8 text files (3,391 bytes / 6 items) but is reported as the whole directory; actual is 9 files / 20 items. | CODE_READ |
| DOC-DRIFT-010 | [#114](../.scratch/reviews/pr-114.md) | MEDIUM | PRESENT | replacement §4.1 carries a wrong item count forward — "six dogfood items" where `items/` holds 19 across 8 prose files. | CODE_READ |
| DOC-DRIFT-011 | [#126](../.scratch/reviews/pr-126.md) | MEDIUM | FIXED | Remedy added to only one member of the diagnostic family; `run_checks`' bare-target branch still emits symptom-only text while the changelog promises the whole family. | REPRODUCED |
| DOC-DRIFT-012 | [#134](../.scratch/reviews/pr-134.md) | MEDIUM | PRESENT | `_atomic_create` (edit.py:1470) still uses the fixed shared staging-file name this PR removed from `_atomic_replace`, so two first-pin saves collide. | CODE_READ |
| DOC-DRIFT-013 | [#134](../.scratch/reviews/pr-134.md) | MEDIUM | FIXED | New persistent `.refdes/serve-write.lock` is written into a directory docs tell users to commit, but no docs row was added. | DOC_READ |
| DOC-DRIFT-014 | [#136](../.scratch/reviews/pr-136.md) | MEDIUM | PRESENT | `docs/standard-library.md:221` still says init writes a two-file `.gitignore`; init now writes four entries, so two docs pages disagree. | REPRODUCED |
| DOC-DRIFT-015 | [#146](../.scratch/reviews/pr-146.md) | MEDIUM | PRESENT | The "unrecoverable spelling" diagnostic relies only on the Damm check character, so ~3% of hex-key corruptions pass silently with `exit 0`. | REPRODUCED |
| DOC-DRIFT-016 | [#146](../.scratch/reviews/pr-146.md) | MEDIUM | PRESENT | `yaml_plain_scalar_is_string` does two full `yaml.load` parses per key, adding 66% to baseline load across 12–18 loads per command. | REPRODUCED |
| DOC-DRIFT-017 | [#146](../.scratch/reviews/pr-146.md) | MEDIUM | PRESENT | `docs/design/keys.md` §1 still shows the old non-retrying `mint()` and never states the new key-format invariant. | CODE_READ |
| DOC-DRIFT-018 | [#156](../.scratch/reviews/pr-156.md) | MEDIUM | HISTORICAL_ONLY | Inventory misses a Tier-A item-source-file writer — `former_ids.py` (`confirm`'s whole-file `textio.write_text`), a third line-inserting rewrite with no lock/temp+rename/parse guard | CODE_READ |
| DOC-DRIFT-019 | [#166](../.scratch/reviews/pr-166.md) | MEDIUM | PRESENT | New `LOG-001: edited while uncaptured` warning has no entry in `docs/troubleshooting.md`'s design-log catalogue, the page that exists to list it. | CODE_READ |
| DOC-DRIFT-020 | [#168](../.scratch/reviews/pr-168.md) | MEDIUM | HISTORICAL_ONLY | `docs/troubleshooting.md:459-460` and `README.md:229-234` still quote the pre-change warning; `docs_url.py:379-380` claims word-for-word. | CODE_READ |
| DOC-DRIFT-021 | [#8](../.scratch/reviews/pr-8.md) | LOW | PRESENT | Cites the markdown parser (`parse.py:601-627`) for list-file `defaults:`, and `build.py:1232` for `run_checks` (actual 1234). | CODE_READ |
| DOC-DRIFT-022 | [#8](../.scratch/reviews/pr-8.md) | LOW | PRESENT | "blocks are illegal in item bodies" — nothing rejects `{{...}}` in a body; blocks are merely never expanded there. | REPRODUCED |
| DOC-DRIFT-023 | [#8](../.scratch/reviews/pr-8.md) | LOW | PRESENT | "three of the four existing blocks" — registry holds three (`index`, `cascade`, `tree`), wording wrong. | CODE_READ |
| DOC-DRIFT-024 | [#8](../.scratch/reviews/pr-8.md) | LOW | PRESENT | Cites `docs/blocks.md §Scope`, which does not exist; the claim itself is correct. | CODE_READ |
| DOC-DRIFT-025 | [#9](../.scratch/reviews/pr-9.md) | LOW | PRESENT | Identity reasons (`id`/`key`/`type`) added to `edit.fields` but the table iterates `item.fields`, so they never render. | CODE_READ |
| DOC-DRIFT-026 | [#10](../.scratch/reviews/pr-10.md) | LOW | PRESENT | New oversized-upload test's teardown branch asserts `seen = 413` without ever observing a status. | CODE_READ |
| DOC-DRIFT-027 | [#11](../.scratch/reviews/pr-11.md) | LOW | PRESENT | Mapping validation doesn't require `status` be an enum, so a non-enum status yields "Declared choices: ." and never names the real defect. | REPRODUCED |
| DOC-DRIFT-028 | [#12](../.scratch/reviews/pr-12.md) | LOW | PRESENT | Oracle fixtures can only be regenerated by an out-of-repo script; nothing in `tools/`/`docs-site/` writes them and they had drifted. | CODE_READ |
| DOC-DRIFT-029 | [#13](../.scratch/reviews/pr-13.md) | LOW | PRESENT | `cmd_init` unconditionally advertises the candidates layout and `refdes new component --list`, which exits 1 for `standard: none` projects. | REPRODUCED |
| DOC-DRIFT-030 | [#13](../.scratch/reviews/pr-13.md) | LOW | FIXED | `docs/parts.md` justifies the layout with a `{{compare}}` block that did not exist at merge (forward reference, since landed). | CODE_READ |
| DOC-DRIFT-031 | [#14](../.scratch/reviews/pr-14.md) | LOW | PRESENT | `_plan_link` emits the target as a scalar then splices it into a flow list, so a comma-bearing target fails as a proof-mismatch message. | REPRODUCED |
| DOC-DRIFT-032 | [#15](../.scratch/reviews/pr-15.md) | LOW | PRESENT | `against=` resolves only via display-id lookup, so a `DISPLAY-ID@key` composite bound is reported as nonexistent despite checks accepting both spellings. | REPRODUCED |
| DOC-DRIFT-033 | [#16](../.scratch/reviews/pr-16.md) | LOW | PRESENT | In-prog-log Status still reads "Not pushed, not PR'd" above a pass describing the PR this file ships in. | DOC_READ |
| DOC-DRIFT-034 | [#17](../.scratch/reviews/pr-17.md) | LOW | PRESENT | Spec's own migration grep `^\`\`\`calc[^[:space:]]*$` cannot match the named fences it warns about; tells affected authors they're clean. | REPRODUCED |
| DOC-DRIFT-035 | [#17](../.scratch/reviews/pr-17.md) | LOW | PRESENT | Fence error set described four incompatible ways (§3.4, §7, §9, §10); one message specified for pinning has no wording. | DOC_READ |
| DOC-DRIFT-036 | [#17](../.scratch/reviews/pr-17.md) | LOW | HISTORICAL_ONLY | Surface list omits the second fence-line matcher `calc_rewrite.FENCE_OPEN_RE`, so YAML-list item bodies stay silently ignored. | REPRODUCED |
| DOC-DRIFT-037 | [#17](../.scratch/reviews/pr-17.md) | LOW | HISTORICAL_ONLY | PR body says `thread-workbench.md` is "not on `main`"; it is on main, added by the merge's own parent `87c32e5`. | DOC_READ |
| DOC-DRIFT-038 | [#17](../.scratch/reviews/pr-17.md) | LOW | PRESENT | Doc and body quote `CALC_BLOCK_RE` without the `\s*` before the closing fence that the code has. | CODE_READ |
| DOC-DRIFT-039 | [#18](../.scratch/reviews/pr-18.md) | LOW | PRESENT | Date default keys on a field *named* `date`, not on type `date`; other-named date fields get nothing and fail the delta gate. | CODE_READ |
| DOC-DRIFT-040 | [#20](../.scratch/reviews/pr-20.md) | LOW | PRESENT | §2 research-table row quotes `CALC_BLOCK_RE` without the `\s*` before the closing fence that `calc.py:824` actually has. | CODE_READ |
| DOC-DRIFT-041 | [#21](../.scratch/reviews/pr-21.md) | LOW | PRESENT | In-prog-log still lists the focus-loss bug under "Unverified / open" as "Left alone deliberately"; this PR adds no log of its own. | CODE_READ |
| DOC-DRIFT-042 | [#22](../.scratch/reviews/pr-22.md) | LOW | HISTORICAL_ONLY | Body and in-prog-log test totals don't add up across the chain (2047 here vs PR #21's 2048). | DOC_READ |
| DOC-DRIFT-043 | [#24](../.scratch/reviews/pr-24.md) | LOW | PRESENT | With `item.body_line is None`, both line numbers fall back to `source_line`, printing the same line twice. | REPRODUCED |
| DOC-DRIFT-044 | [#26](../.scratch/reviews/pr-26.md) | LOW | PRESENT | `if not item.calcs:` misdiagnoses an item in a calc reference cycle as "computes nothing". | REPRODUCED |
| DOC-DRIFT-045 | [#26](../.scratch/reviews/pr-26.md) | LOW | PRESENT | Design doc still lists an "empty state that is a paragraph rather than an error" convention the code does not implement. | DOC_READ |
| DOC-DRIFT-046 | [#27](../.scratch/reviews/pr-27.md) | LOW | PRESENT | "Anything else there is a build error at the fence line" is false for `calc` fences in narrative pages, which are never parsed. | REPRODUCED |
| DOC-DRIFT-047 | [#29](../.scratch/reviews/pr-29.md) | LOW | HISTORICAL_ONLY | Body attributes the dead-`defaults:` warning to `cli.py`/`scaffold.py`; it lives in `src/refdes/parse.py:590`. | CODE_READ |
| DOC-DRIFT-048 | [#30](../.scratch/reviews/pr-30.md) | LOW | PRESENT | `:272-277` states the same tests.yml fact twice in consecutive sentences — seam of two PRs editing one paragraph. | DOC_READ |
| DOC-DRIFT-049 | [#31](../.scratch/reviews/pr-31.md) | LOW | FIXED | Design D1 row and the new in-prog log still claim dotted `ITEM.NAME` sites get values; code covers bare `{{name}}` only. | CODE_READ |
| DOC-DRIFT-050 | [#32](../.scratch/reviews/pr-32.md) | LOW | PRESENT | §6 quotes a verbatim "no source reader for this file type" string that `reader_for` never emits. | REPRODUCED |
| DOC-DRIFT-051 | [#32](../.scratch/reviews/pr-32.md) | LOW | PRESENT | In-prog log records the PR as "not merged"; it merged as `9b1e133`. | DOC_READ |
| DOC-DRIFT-052 | [#33](../.scratch/reviews/pr-33.md) | LOW | PRESENT | Every `browser-editor.md` citation past line 432 is exactly 10 lines stale (PR 32 inserted 10 lines at `:432`). | DOC_READ |
| DOC-DRIFT-053 | [#34](../.scratch/reviews/pr-34.md) | LOW | PRESENT | New docstring claims the watcher can never "miss one it can [resolve]" — false; source-file-relative resolution is watched only if under a declared directory. | REPRODUCED |
| DOC-DRIFT-054 | [#36](../.scratch/reviews/pr-36.md) | LOW | FIXED | The cross-referenced `ids.md#choosing-your-own-number` section still documents the same broken flow as working, with no caveat. | REPRODUCED |
| DOC-DRIFT-055 | [#38](../.scratch/reviews/pr-38.md) | LOW | PRESENT | List of commands refreshing `.refdes/schema.json` still incomplete: `history capture`, `history redact`, `history migrate-seals` also rewrite it. | REPRODUCED |
| DOC-DRIFT-056 | [#38](../.scratch/reviews/pr-38.md) | LOW | PRESENT | "An unknown type exits 1 with a did-you-mean suggestion" overstates a conditional message; no suggestion when `difflib` finds nothing. | REPRODUCED |
| DOC-DRIFT-057 | [#38](../.scratch/reviews/pr-38.md) | LOW | PRESENT | `new --list` entry described as "empty" but emits `- id:` plus a full commented field/link skeleton. | REPRODUCED |
| DOC-DRIFT-058 | [#39](../.scratch/reviews/pr-39.md) | LOW | FIXED | Empty `old_title` documented as a property of the keyed path, but it is a lookup defect (`baseline.items.get(_key)` always misses). | REPRODUCED |
| DOC-DRIFT-059 | [#40](../.scratch/reviews/pr-40.md) | LOW | FIXED | Enumeration of what `revise` can rename alone omits link-verb renames, which do work alone (unvalidated). | REPRODUCED |
| DOC-DRIFT-060 | [#40](../.scratch/reviews/pr-40.md) | LOW | FIXED | `citation_keys:` is a fourth mapping category the reference never mentions. | DOC_READ |
| DOC-DRIFT-061 | [#40](../.scratch/reviews/pr-40.md) | LOW | FIXED | A missing mapping file crashes with a traceback and exit 1; the reference's exit-code table promises 2 for config errors and is silent. | REPRODUCED |
| DOC-DRIFT-062 | [#40](../.scratch/reviews/pr-40.md) | LOW | PRESENT | Two illustrative transcripts don't hold up: a dry-run header count of 6 over 3 listed lines, and an `unknown field 'label'` warning for a field the example makes required. | DOC_READ |
| DOC-DRIFT-063 | [#41](../.scratch/reviews/pr-41.md) | LOW | PRESENT | Reserved-keys caveat covers only `prefix`/`board` while the PR added `workspace`, which is in the same `OVERRIDABLE` set. | CODE_READ |
| DOC-DRIFT-064 | [#41](../.scratch/reviews/pr-41.md) | LOW | FIXED | `Use --dry-run to see what would be allocated without writing` left in place though reproduced as false (a `key:` was written). | REPRODUCED |
| DOC-DRIFT-065 | [#46](../.scratch/reviews/pr-46.md) | LOW | PRESENT | `_dimensionless(fn, name, fix)` accepts a `fix` argument it never uses; messages hardcode the logarithm/overflow fixes. | REPRODUCED |
| DOC-DRIFT-066 | [#46](../.scratch/reviews/pr-46.md) | LOW | HISTORICAL_ONLY | `PROTECTED_RE`'s `<a>…</a>` shields authored markdown link text from linkification page-wide; PR body does not call out this suppression. | DOC_READ |
| DOC-DRIFT-067 | [#48](../.scratch/reviews/pr-48.md) | LOW | PRESENT | Step comment claims 3.13 is "the newest version in pyproject.toml's requires-python range"; that range is `>=3.11`, an open range — 3.13 is only the newest classifier. | CODE_READ |
| DOC-DRIFT-068 | [#54](../.scratch/reviews/pr-54.md) | LOW | PRESENT | Doc cites `_source_drift()` at `citations.py:687-699`; the function is at line 700 — one stale source-line citation. | DOC_READ |
| DOC-DRIFT-069 | [#55](../.scratch/reviews/pr-55.md) | LOW | PRESENT | §2.4 static-UI inventory says 15 files in `serve/static/`; the directory holds 16 (13 .js + index.html + 2 CSS). | REPRODUCED |
| DOC-DRIFT-070 | [#55](../.scratch/reviews/pr-55.md) | LOW | PRESENT | §3.2/§9.2 say `EDITOR_CSP` "ends with `frame-ancestors 'none'`"; it continues with `base-uri 'none'; form-action 'none'`. | REPRODUCED |
| DOC-DRIFT-071 | [#56](../.scratch/reviews/pr-56.md) | LOW | PRESENT | PR body and in-prog log claim gate "2427 passed, 2 skipped"; at merge commit the suite reports 2456 passed, 2 skipped. | CODE_READ |
| DOC-DRIFT-072 | [#57](../.scratch/reviews/pr-57.md) | LOW | PRESENT | `page_payload` retry failure discards the assembled `cited["detail"]`, so the caller loses which cited page failed and why. | REPRODUCED |
| DOC-DRIFT-073 | [#58](../.scratch/reviews/pr-58.md) | LOW | FIXED | Fix ships with no regression guard: named `test_extension_activates_on_current_project_marker` does not exist in `tests/` (verified by grep). | REPRODUCED |
| DOC-DRIFT-074 | [#58](../.scratch/reviews/pr-58.md) | LOW | PRESENT | PR body/in-prog log report "2456 passed, 2 skipped"; at merge commit the suite gives 2499 passed, 2 skipped. | CODE_READ |
| DOC-DRIFT-075 | [#59](../.scratch/reviews/pr-59.md) | LOW | PRESENT | `stage_source_pins` filters `keep` by `_value_text(v)` truthiness, dropping and erasing an already-pinned empty-string value that `_refresh_pinned_sources` keeps via `is None`. | REPRODUCED |
| DOC-DRIFT-076 | [#59](../.scratch/reviews/pr-59.md) | LOW | PRESENT | `SourcePin` docstring claims unit/name must match the calc line, but `accept_plan` only checks the `(path, key)` pair. | CODE_READ |
| DOC-DRIFT-077 | [#61](../.scratch/reviews/pr-61.md) | LOW | PRESENT | Marker assertions use `in` substring checks, so `refdes-project.yaml.disabled` satisfies both and a dead `findRoot` passes. | REPRODUCED |
| DOC-DRIFT-078 | [#61](../.scratch/reviews/pr-61.md) | LOW | PRESENT | Test hardcodes `PROJECT_MARKER = "refdes-project.yaml"` instead of tying it to `schema.CONFIG_NAME`, so a Python-side rename leaves it green. | REPRODUCED |
| DOC-DRIFT-079 | [#71](../.scratch/reviews/pr-71.md) | LOW | PRESENT | `_open_pdf`'s `except Exception` wraps the `yield`, so any caller error is mislabelled `pypdf could not read the PDF: <exc>` | REPRODUCED |
| DOC-DRIFT-080 | [#72](../.scratch/reviews/pr-72.md) | LOW | PRESENT | Header dates the verification 2026-09-27 but cites a GH run created 2026-09-28T02:58:41Z — a run cannot be observed before it exists | REPRODUCED |
| DOC-DRIFT-081 | [#72](../.scratch/reviews/pr-72.md) | LOW | PRESENT | Corrected `part_of` to `docs/links.md:121` but left "verb table (`docs/links.md:130-143`, fourteen rows)"; table is at `:107-123` with fifteen rows | REPRODUCED |
| DOC-DRIFT-082 | [#72](../.scratch/reviews/pr-72.md) | LOW | PRESENT | `backlog.md:1482` cites the non-colour token block at `style.css:29+`; line 29 is blank (comment at `:30`, `:root` at `:34`) | REPRODUCED |
| DOC-DRIFT-083 | [#74](../.scratch/reviews/pr-74.md) | LOW | PRESENT | `docs-audit-batch1.fixed.md:13` says "Both examples were split"; `output.md` was collapsed, not split — and this PR left it the only trace | REPRODUCED |
| DOC-DRIFT-084 | [#74](../.scratch/reviews/pr-74.md) | LOW | PRESENT | in-prog-log's verification stat "2 files, 2 insertions, 2 deletions" doesn't match the merged commit (1 insertion, 2 deletions) | REPRODUCED |
| DOC-DRIFT-085 | [#75](../.scratch/reviews/pr-75.md) | LOW | PRESENT | `standard-library.md:714,721` still tell a project to write `field_sets:`, which the overlay loader now rejects as a hard error | REPRODUCED |
| DOC-DRIFT-086 | [#77](../.scratch/reviews/pr-77.md) | LOW | PRESENT | in-prog-log and PR body's four self-reported acceptance-check numbers do not reproduce under independent measurement; shipped page unaffected | REPRODUCED |
| DOC-DRIFT-087 | [#78](../.scratch/reviews/pr-78.md) | LOW | PRESENT | `changelog.d/markdown-parser-cache.changed.md:1` uses machine-specific absolute timings, unlike the precedent it cites. | DOC_READ |
| DOC-DRIFT-088 | [#79](../.scratch/reviews/pr-79.md) | LOW | PRESENT | The committed verification log cites `item.js` for the read-only panel expression that actually lives in `editor.js:349`; PR body repeats it. | CODE_READ |
| DOC-DRIFT-089 | [#79](../.scratch/reviews/pr-79.md) | LOW | PRESENT | `Status: **proposed**` survives on line 1 though every §11 slice now carries a LANDED marker. | DOC_READ |
| DOC-DRIFT-090 | [#79](../.scratch/reviews/pr-79.md) | LOW | PRESENT | New "(§6, §9 Q6)" cross-reference is only half anchored — §6 is "Path confinement" and never discusses sealed/imported items. | DOC_READ |
| DOC-DRIFT-091 | [#81](../.scratch/reviews/pr-81.md) | LOW | PRESENT | `audit` prints the stamp-time label and never resolves it to the item's current display id. | REPRODUCED |
| DOC-DRIFT-092 | [#81](../.scratch/reviews/pr-81.md) | LOW | PRESENT | `docs/cli-reference.md:24` flag table is now behind the help text it mirrors. | REPRODUCED |
| DOC-DRIFT-093 | [#82](../.scratch/reviews/pr-82.md) | LOW | PRESENT | Changelog states the old repo-relative path was broken unconditionally, while the PR's own log says it only affected the install path, not the checkout. | DOC_READ |
| DOC-DRIFT-094 | [#83](../.scratch/reviews/pr-83.md) | LOW | PRESENT | The new comment over `target_ref` at `build.py:566-570` overstates what it rules out — the stale-label state is reachable via `links._planned_target`. | REPRODUCED |
| DOC-DRIFT-095 | [#85](../.scratch/reviews/pr-85.md) | LOW | PRESENT | The destination Markdown file's front-matter parse errors are discarded, so a broken `defaults:` block silently yields the bare type prefix. | REPRODUCED |
| DOC-DRIFT-096 | [#87](../.scratch/reviews/pr-87.md) | LOW | PRESENT | The publish test's last assertion `partition("<table")[0]` cuts at the fields table, not the calc table, so it checks the wrong region and its comment overstates it. | REPRODUCED |
| DOC-DRIFT-097 | [#87](../.scratch/reviews/pr-87.md) | LOW | PRESENT | The log cites `.scratch/w3_smoke.py` as kept, but `.scratch/` is gitignored and the file is not in the repo — the repro pointer leads nowhere. | REPRODUCED |
| DOC-DRIFT-098 | [#88](../.scratch/reviews/pr-88.md) | LOW | PRESENT | `tests/test_message_prose.py:1` states a codebase-wide no-repr invariant that nothing enforces — true today only by audit. | REPRODUCED |
| DOC-DRIFT-099 | [#88](../.scratch/reviews/pr-88.md) | LOW | PRESENT | `test_project_settings.py:256` asserts both bracket characters, not the repr prefix `['`, a latent false failure. | REPRODUCED |
| DOC-DRIFT-100 | [#89](../.scratch/reviews/pr-89.md) | LOW | PRESENT | One bad `defaults:` block produces one ~300-character error per inheriting item, all at the same file:line. | REPRODUCED |
| DOC-DRIFT-101 | [#89](../.scratch/reviews/pr-89.md) | LOW | PRESENT | `NON_SCALAR_FIELD_TYPES` is still a hand-maintained literal rather than derived from `_FIELD_TYPE_MAP`, and the identity test pins it against another literal. | REPRODUCED |
| DOC-DRIFT-102 | [#89](../.scratch/reviews/pr-89.md) | LOW | PRESENT | `docs/schema-reference.md:479-483`'s example diagnostic is abridged with no ellipsis, so read verbatim it matches no possible output. | REPRODUCED |
| DOC-DRIFT-103 | [#90](../.scratch/reviews/pr-90.md) | LOW | PRESENT | The PR body's verification `grep -n "Scripts/python"` returns zero hits, not the two claimed — the surviving occurrences use backslashes. | REPRODUCED |
| DOC-DRIFT-104 | [#91](../.scratch/reviews/pr-91.md) | LOW | PRESENT | The drift guard compares `refdes.__version__` against the same metadata it derives from, so a re-hardcoded constant passes, and it silently skips in a raw checkout. | REPRODUCED |
| DOC-DRIFT-105 | [#91](../.scratch/reviews/pr-91.md) | LOW | PRESENT | `lifecycle.py:424-431` keeps a second hand-rolled metadata lookup with a different fallback string, missed by the PR's `__version__` grep survey. | CODE_READ |
| DOC-DRIFT-106 | [#92](../.scratch/reviews/pr-92.md) | LOW | PRESENT | Cited repro `.scratch/f6_probe.py` is gitignored/absent, so the verification behind the doc change cannot be repeated | DOC_READ |
| DOC-DRIFT-107 | [#98](../.scratch/reviews/pr-98.md) | LOW | PRESENT | Section-wide caveat on unevaluable checks is now nested inside the new `### Severity per status` subsection, narrowing its apparent scope | DOC_READ |
| DOC-DRIFT-108 | [#99](../.scratch/reviews/pr-99.md) | LOW | PRESENT | Scratch work recorded under `/tmp/opencode/...` instead of `.scratch/`, contrary to AGENTS.md | DOC_READ |
| DOC-DRIFT-109 | [#100](../.scratch/reviews/pr-100.md) | LOW | PRESENT | `amends`-twice guard runs after link resolution, so a doubly-named request with a bad target is refused with the wrong reason | CODE_READ |
| DOC-DRIFT-110 | [#100](../.scratch/reviews/pr-100.md) | LOW | PRESENT | Create path writes flow-sequence `verb: [A@k]` while the patcher's brand-new-verb path writes bare scalar `verb: A@k` — two on-disk shapes for one link | CODE_READ |
| DOC-DRIFT-111 | [#100](../.scratch/reviews/pr-100.md) | LOW | PRESENT | A composite whose label half names a different item resolves by key half and is accepted silently; response never returns the links written | CODE_READ |
| DOC-DRIFT-112 | [#101](../.scratch/reviews/pr-101.md) | LOW | PRESENT | §3.4 says 23 `difflib.get_close_matches` call sites; live count is 21 | REPRODUCED |
| DOC-DRIFT-113 | [#101](../.scratch/reviews/pr-101.md) | LOW | PRESENT | §4.1's quoted `"target: requirement"` is not what `schema_json.build_schema` emits (it appends subtypes, e.g. `requirement, bound`) | REPRODUCED |
| DOC-DRIFT-114 | [#102](../.scratch/reviews/pr-102.md) | LOW | PRESENT | §4 phase table header states one total (198 ms) while the before-column percentages use the plan's 389 ms denominator, so the column isn't comparable | DOC_READ |
| DOC-DRIFT-115 | [#102](../.scratch/reviews/pr-102.md) | LOW | PRESENT | One row of §5's "% of build wall" column uses the uninstrumented 1592.6 ms denominator instead of the section's stated 1685 ms | DOC_READ |
| DOC-DRIFT-116 | [#102](../.scratch/reviews/pr-102.md) | LOW | PRESENT | §5's write-call attribution claims to be "exact" but 1609 + 197266 leaves 1614 calls unaccounted, and 197,266 is one off the profile's count | DOC_READ |
| DOC-DRIFT-117 | [#102](../.scratch/reviews/pr-102.md) | LOW | PRESENT | Plan citation attributes step 4's wording to step 3 | DOC_READ |
| DOC-DRIFT-118 | [#104](../.scratch/reviews/pr-104.md) | LOW | PRESENT | `_has_gate_errors` is a hand-copy of `_errors`' filter rather than derived from it, with silent asymmetric drift | CODE_READ |
| DOC-DRIFT-119 | [#105](../.scratch/reviews/pr-105.md) | LOW | PRESENT | New intro says soft rows "stay **warnings** at `check` and never fail it", but the first soft row is `info` and hidden unless `-v` | DOC_READ |
| DOC-DRIFT-120 | [#105](../.scratch/reviews/pr-105.md) | LOW | PRESENT | The same bare-flag phrasing that was fixed in `markdown.md` still stands in `output.md` and `math.md`, keeping the ambiguity alive | DOC_READ |
| DOC-DRIFT-121 | [#107](../.scratch/reviews/pr-107.md) | LOW | PRESENT | the eight release gate rule names are a static literal in help while the authoritative list is `lifecycle.RULE_NAMES`, so renames leave `--help` stale. | HELP_ONLY |
| DOC-DRIFT-122 | [#108](../.scratch/reviews/pr-108.md) | LOW | PRESENT | README's "automated coverage … static rather than live" mis-describes the contract suite it cites two sentences later as driving a real `refdes serve` over real sockets. | DOC_READ |
| DOC-DRIFT-123 | [#109](../.scratch/reviews/pr-109.md) | LOW | PRESENT | `docs/design/standard-library.md:1768` still shows the relative `"./.refdes/schema.json"` form under "init writes this file as part of its scaffold". | DOC_READ |
| DOC-DRIFT-124 | [#111](../.scratch/reviews/pr-111.md) | LOW | PRESENT | §6 Q7 says `docs/index.md` has "one `design` hit"; it has two case-sensitive hits (only the no-`design/`-path claim is true). | REPRODUCED |
| DOC-DRIFT-125 | [#112](../.scratch/reviews/pr-112.md) | LOW | PRESENT | the table omits `keys restore` → 1, a case this same PR's test and changelog both name. | DOC_READ |
| DOC-DRIFT-126 | [#112](../.scratch/reviews/pr-112.md) | LOW | PRESENT | the changelog says `ls --board` is "called out in the same table"; it is prose below the table, not a row. | DOC_READ |
| DOC-DRIFT-127 | [#114](../.scratch/reviews/pr-114.md) | LOW | PRESENT | the restated `in-prog-logs/` figure ("32 after filtering") is not reproducible from this tree; the corpus has moved to 182 files / 149 raw `?`. | REPRODUCED |
| DOC-DRIFT-128 | [#114](../.scratch/reviews/pr-114.md) | LOW | PRESENT | "Resolve the item from the current document using the existing index/source mapping" overstates what exists; the mapping is item→file, one-to-many, and import pseudo-paths. | CODE_READ |
| DOC-DRIFT-129 | [#114](../.scratch/reviews/pr-114.md) | LOW | PRESENT | `cli.py` citations are ~80 lines stale (`cmd_ls` is at `:504`, not the cited `:441-447`) in the two paragraphs this PR edited. | CODE_READ |
| DOC-DRIFT-130 | [#115](../.scratch/reviews/pr-115.md) | LOW | PRESENT | the new clause states as fact "written into your file by refdes on a load, not typed by hand", but nothing records provenance and a hand-written composite reaches the same sentence. | CODE_READ |
| DOC-DRIFT-131 | [#115](../.scratch/reviews/pr-115.md) | LOW | PRESENT | `docs/troubleshooting.md` hardens the same claim into an instruction, closing off the one branch the code cannot rule out. | DOC_READ |
| DOC-DRIFT-132 | [#115](../.scratch/reviews/pr-115.md) | LOW | PRESENT | `docs/multi-board.md`'s quoted diagnostic is not the real output shape — prettified six-line wrap instead of the shipped single-line formatter. | CODE_READ |
| DOC-DRIFT-133 | [#116](../.scratch/reviews/pr-116.md) | LOW | PRESENT | the constructor's failure path leaks the listening socket when the token file is refused (`except BaseException` never calls `httpd.server_close()`). | CODE_READ |
| DOC-DRIFT-134 | [#116](../.scratch/reviews/pr-116.md) | LOW | PRESENT | the PR body and in-progress log understate the diff (say six and three tests; the diff adds 8 and 10, omitting the no-`os.fchmod` test). | DOC_READ |
| DOC-DRIFT-135 | [#116](../.scratch/reviews/pr-116.md) | LOW | PRESENT | the two design docs that forbid token persistence are left saying it is forbidden, with no pointer to the shipped exception. | DOC_READ |
| DOC-DRIFT-136 | [#118](../.scratch/reviews/pr-118.md) | LOW | PRESENT | the repro harness the log tells the next person to run (`.scratch/scale/gen.py`, `run.py`, `verify.py`) was never committed, leaving the timings unreproducible. | DOC_READ |
| DOC-DRIFT-137 | [#118](../.scratch/reviews/pr-118.md) | LOW | PRESENT | the log header still reads `Status: in progress` while the body reads `Status: complete`. | DOC_READ |
| DOC-DRIFT-138 | [#120](../.scratch/reviews/pr-120.md) | LOW | PRESENT | Evidence for both data-loss bugs (F1, F2) is not reproducible from the repository; harness lives in gitignored `.scratch/`. | DOC_READ |
| DOC-DRIFT-139 | [#121](../.scratch/reviews/pr-121.md) | LOW | PRESENT | `changelog.d/diagnostics-docs-url.fixed.md:3` says "six other messages" then enumerates eight. | DOC_READ |
| DOC-DRIFT-140 | [#121](../.scratch/reviews/pr-121.md) | LOW | PRESENT | Stale line citations for the one literal left alone — cited `cli.py:796`/`:797`, actually `:825-830` (`:829`). | DOC_READ |
| DOC-DRIFT-141 | [#122](../.scratch/reviews/pr-122.md) | LOW | PRESENT | Report quotes `docs/troubleshooting.md`'s remedy text inaccurately inside quotation marks. | DOC_READ |
| DOC-DRIFT-142 | [#122](../.scratch/reviews/pr-122.md) | LOW | FIXED | Severity line calling F3.2 cosmetic understates it: retired id resolves in prose but `refdes ls` answers "no items match" with exit 0. | REPRODUCED |
| DOC-DRIFT-143 | [#122](../.scratch/reviews/pr-122.md) | LOW | PRESENT | None of the four findings is reproducible from the repository; all scenarios run through gitignored scratch. | DOC_READ |
| DOC-DRIFT-144 | [#123](../.scratch/reviews/pr-123.md) | LOW | PRESENT | Report claims two diagnostics print repo-relative `docs/*.md` paths; they already print published URLs at this commit. | CODE_READ |
| DOC-DRIFT-145 | [#123](../.scratch/reviews/pr-123.md) | LOW | PRESENT | "All twelve writable-load commands announce" undercounts by two — omits `history redact` and `history migrate-seals`. | CODE_READ |
| DOC-DRIFT-146 | [#123](../.scratch/reviews/pr-123.md) | LOW | PRESENT | "All eighteen invocations it names" does not match the cited `docs/cli-reference.md` table, which names 16. | DOC_READ |
| DOC-DRIFT-147 | [#124](../.scratch/reviews/pr-124.md) | LOW | PRESENT | Log and PR body cite `build.py:2276` and `:2826`; the changed expression is at `:2280` and the page-body call site at `:2831`. | DOC_READ |
| DOC-DRIFT-148 | [#125](../.scratch/reviews/pr-125.md) | LOW | PRESENT | The added sentence at `:135-136` is wrong in both halves — the notice is about writes not keys, and it appears at §2 *and* §5. | DOC_READ |
| DOC-DRIFT-149 | [#125](../.scratch/reviews/pr-125.md) | LOW | FIXED | `:74-77` understates what `init` lands on disk for `.gitignore` (five-line block, conditional append). | DOC_READ |
| DOC-DRIFT-150 | [#127](../.scratch/reviews/pr-127.md) | LOW | PRESENT | SIGTERM guarantee starts only after the launch file is written; the pre-`with` span (stdout flush, browser spawn) still exits `-15` with the credential on disk. | CODE_READ |
| DOC-DRIFT-151 | [#129](../.scratch/reviews/pr-129.md) | LOW | PRESENT | `revise.py:183` non-mapping refusal still names four sections, outside the `ACCEPTED_SECTIONS` single-source-of-truth the PR established. | REPRODUCED |
| DOC-DRIFT-152 | [#129](../.scratch/reviews/pr-129.md) | LOW | PRESENT | `docs/checks.md:269` still gives the old cause for `check against 'BND-X', which does not exist`, less complete than the shipped message. | REPRODUCED |
| DOC-DRIFT-153 | [#130](../.scratch/reviews/pr-130.md) | LOW | PRESENT | `_duplicate_keys`' docstring claims an explicit `? key` node is skipped; it is not — such repeats are reported. | REPRODUCED |
| DOC-DRIFT-154 | [#130](../.scratch/reviews/pr-130.md) | LOW | FIXED | "Self-healing once the `- ` is restored" overstates: the graph self-heals, the stale display half never refreshes, and nothing reports it. | REPRODUCED |
| DOC-DRIFT-155 | [#131](../.scratch/reviews/pr-131.md) | LOW | PRESENT | Log credits refdes with setting `Accept-Encoding: identity` as a deliberate product decision; it is added by CPython, not refdes. | REPRODUCED |
| DOC-DRIFT-156 | [#132](../.scratch/reviews/pr-132.md) | LOW | PRESENT | `refdes revise` answers a malformed mapping file (type named at the wrong depth) with an `AttributeError` traceback. | REPRODUCED |
| DOC-DRIFT-157 | [#132](../.scratch/reviews/pr-132.md) | LOW | PRESENT | `cmd_build`'s new `except OSError` blames the output directory for any `OSError` raised anywhere inside the render. | REPRODUCED |
| DOC-DRIFT-158 | [#133](../.scratch/reviews/pr-133.md) | LOW | PRESENT | `init --no-write`'s refusal message names only two of the three files `init` now writes (omits `.gitignore`). | REPRODUCED |
| DOC-DRIFT-159 | [#133](../.scratch/reviews/pr-133.md) | LOW | PRESENT | New doc sentence states `.gitignore` covers `.vscode/settings.json` unconditionally, but init writes no entry when a settings file already existed. | REPRODUCED |
| DOC-DRIFT-160 | [#135](../.scratch/reviews/pr-135.md) | LOW | PRESENT | Fixture table says `ds-manynums.pdf` has 182 numeric tokens "to cross the candidate caps", but 182 cannot cross the 200-candidate cap. | REPRODUCED |
| DOC-DRIFT-161 | [#135](../.scratch/reviews/pr-135.md) | LOW | PRESENT | Stale cross-reference "That limitation is recorded in §6" — the limitation is actually in §10 "What I could not test, and why". | DOC_READ |
| DOC-DRIFT-162 | [#136](../.scratch/reviews/pr-136.md) | LOW | PRESENT | `docs/standard-library.md:299` wording is subtly wrong for a new project — a pre-existing project following only it still gets the lock line. | REPRODUCED |
| DOC-DRIFT-163 | [#136](../.scratch/reviews/pr-136.md) | LOW | PRESENT | `test_init_explains_the_serve_write_lock_it_ignores` asserts only three substrings, not attachment to its own pattern nor the "next save makes it again" clause. | REPRODUCED |
| DOC-DRIFT-164 | [#137](../.scratch/reviews/pr-137.md) | LOW | PRESENT | Extension sniffing on `os.path.splitext(canon)` misses a remote PDF URL carrying a query string, so the page check silently never runs. | REPRODUCED |
| DOC-DRIFT-165 | [#137](../.scratch/reviews/pr-137.md) | LOW | PRESENT | Docs describe one fetch as recording the count; neither mentions that an already-pinned path is skipped or that `--update` re-establishes it. | REPRODUCED |
| DOC-DRIFT-166 | [#138](../.scratch/reviews/pr-138.md) | LOW | PRESENT | `_record_problem` validates only known keys, so a mistyped `page_cout`/`sections_sha26` is silently sound and the check it guards stops running. | REPRODUCED |
| DOC-DRIFT-167 | [#138](../.scratch/reviews/pr-138.md) | LOW | PRESENT | `cmd_audit`'s project-wide filter uses `Diagnostic.__eq__`, so two distinct-but-identical errors collapse as "already printed". | CODE_READ |
| DOC-DRIFT-168 | [#138](../.scratch/reviews/pr-138.md) | LOW | PRESENT | The "fourth refusal" paragraph sits under one that says "three", so a reader checking `case $?` meets "three" first. | DOC_READ |
| DOC-DRIFT-169 | [#139](../.scratch/reviews/pr-139.md) | LOW | PRESENT | `docs/cli-reference.md` says destination refusals are uniformly path-first, but the stored-hash rewrite row is not. | REPRODUCED |
| DOC-DRIFT-170 | [#142](../.scratch/reviews/pr-142.md) | LOW | PRESENT | The relaxed `startswith` assertion no longer proves any OS reason is present after the prefix. | REPRODUCED |
| DOC-DRIFT-171 | [#143](../.scratch/reviews/pr-143.md) | LOW | PRESENT | The empty-title guard does not cover `want`, so a whitespace-only `section:` makes every non-blank outline title tier 1. | REPRODUCED |
| DOC-DRIFT-172 | [#144](../.scratch/reviews/pr-144.md) | LOW | PRESENT | F2 cites `docs/markdown.md:402-404` for the refused `page:` shapes; they are at `:411-419`. | DOC_READ |
| DOC-DRIFT-173 | [#145](../.scratch/reviews/pr-145.md) | LOW | PRESENT | `_page_remedy`'s no-digits branch fires on a boolean `page:`, so a YAML bool gets advice about printed page numbers. | REPRODUCED |
| DOC-DRIFT-174 | [#146](../.scratch/reviews/pr-146.md) | LOW | PRESENT | Four new `StorageKeyError` messages have no `troubleshooting.md` entry and no docs URL, unlike every other key diagnostic. | REPRODUCED |
| DOC-DRIFT-175 | [#146](../.scratch/reviews/pr-146.md) | LOW | PRESENT | Retagging is shape-only with no field gate on mapping keys, so an unrelated 11-character key is silently retyped to str. | REPRODUCED |
| DOC-DRIFT-176 | [#147](../.scratch/reviews/pr-147.md) | LOW | PRESENT | `docs/cli-reference.md:713` still says `state` is "what verification found", unchanged, though the changelog says this PR fixed it. | REPRODUCED |
| DOC-DRIFT-177 | [#147](../.scratch/reviews/pr-147.md) | LOW | PRESENT | The stated reason for excluding `check --refresh` is wrong: it downloads the same bytes unbounded, so size is knowable there. | REPRODUCED |
| DOC-DRIFT-178 | [#148](../.scratch/reviews/pr-148.md) | LOW | PRESENT | Help text/docstring state the gate as "only on a project that declares `workspaces:`", but `ws_w == 0` drops the column even when a registry exists | REPRODUCED |
| DOC-DRIFT-179 | [#149](../.scratch/reviews/pr-149.md) | LOW | PRESENT | `check --refresh --board X` exits 1 on a citation cited only by an item outside board X; unattributable diagnostics survive the report filter | REPRODUCED |
| DOC-DRIFT-180 | [#150](../.scratch/reviews/pr-150.md) | LOW | PRESENT | Changelog says the built item page lists former ids "under the title" but the template inserts the paragraph before `<p class="item-title">` | REPRODUCED |
| DOC-DRIFT-181 | [#151](../.scratch/reviews/pr-151.md) | LOW | PRESENT | When the recorded hash can't be reconstructed (bad/newer `hash_format`) the decisive signal is dropped silently — user gets no note; a future-format baseline becomes a title-only guard | REPRODUCED |
| DOC-DRIFT-182 | [#153](../.scratch/reviews/pr-153.md) | LOW | PRESENT | `yaml_safe_load_checked` retry branch discards duplicate records unconditionally, relying on an unenforced assumption the pure-Python parse always raises | REPRODUCED |
| DOC-DRIFT-183 | [#153](../.scratch/reviews/pr-153.md) | LOW | PRESENT | `configcheck.py:167` docstring says the check is "Called from the two places a config file is read"; there are four | CODE_READ |
| DOC-DRIFT-184 | [#153](../.scratch/reviews/pr-153.md) | LOW | PRESENT | `schema.py` comment claims the check runs "before the legacy-config check"; the first legacy check runs ahead of it | REPRODUCED |
| DOC-DRIFT-185 | [#153](../.scratch/reviews/pr-153.md) | LOW | PRESENT | The "Also:" clause double-`so`s on the identical-values case, producing a garbled message | REPRODUCED |
| DOC-DRIFT-186 | [#153](../.scratch/reviews/pr-153.md) | LOW | PRESENT | A repeat nested in a config block names no block path — `context` is always empty on the config path | REPRODUCED |
| DOC-DRIFT-187 | [#153](../.scratch/reviews/pr-153.md) | LOW | PRESENT | Changelog and troubleshooting page say the config message is "the item-file one verbatim" / "unchanged" though the remedy sentence deliberately differs | DOC_READ |
| DOC-DRIFT-188 | [#154](../.scratch/reviews/pr-154.md) | LOW | PRESENT | Range is `[cursor - typed.length, cursor)`, so completing with the cursor inside a typed id leaves the tail behind, corrupting the id | REPRODUCED |
| DOC-DRIFT-189 | [#155](../.scratch/reviews/pr-155.md) | LOW | PRESENT | Docstring attributes this PR's ~37%/1600-item figure to PR #78's write-up, which measured a 303-item corpus and reported −59% | CODE_READ |
| DOC-DRIFT-190 | [#155](../.scratch/reviews/pr-155.md) | LOW | PRESENT | `.scratch/mkperfproj.py` (corpus, bench harness, byte-identity gate) is referenced from a committed docstring and is not in the repository, so the headline verification isn't reproducible | CODE_READ |
| DOC-DRIFT-191 | [#156](../.scratch/reviews/pr-156.md) | LOW | PRESENT | `scaffold.py:396` is cited twice as a "scratch" writer and is a blank line — the only citation resolving to no code | CODE_READ |
| DOC-DRIFT-192 | [#156](../.scratch/reviews/pr-156.md) | LOW | PRESENT | `serve/server.py:393-427` is cited for a refusal check that lives 14 lines above the range (`379-392`) | CODE_READ |
| DOC-DRIFT-193 | [#156](../.scratch/reviews/pr-156.md) | LOW | PRESENT | `cli.py:785-794` is cited as where `fetch` writes the lockfile and contains no write | CODE_READ |
| DOC-DRIFT-194 | [#157](../.scratch/reviews/pr-157.md) | LOW | PRESENT | New `audit` section folds a `HistoryKeyError` corruption into a "could not be read" bucket that `build`/`check` deliberately keep separate as `project.error` | REPRODUCED |
| DOC-DRIFT-195 | [#158](../.scratch/reviews/pr-158.md) | LOW | PRESENT | `README.md:232` example's line number (`log.yaml:47`) is stale in the merged tree; a real run emits `:48` | REPRODUCED |
| DOC-DRIFT-196 | [#159](../.scratch/reviews/pr-159.md) | LOW | PRESENT | `keys.py:249` citation does not resolve (blank line; `def` at 250, `project.error(` at 258) — every other citation checked is exact | CODE_READ |
| DOC-DRIFT-197 | [#161](../.scratch/reviews/pr-161.md) | LOW | PRESENT | An option mapping with a typo'd key still passes `check` green and renders `(unnamed)` | REPRODUCED |
| DOC-DRIFT-198 | [#162](../.scratch/reviews/pr-162.md) | LOW | PRESENT | Lock key is `normcase(abspath(root))`, not `realpath`, so two spellings of one project get separate locks and don't exclude each other. | REPRODUCED |
| DOC-DRIFT-199 | [#163](../.scratch/reviews/pr-163.md) | LOW | HISTORICAL_ONLY | PR body's suite figures (3282/3280) don't match the merge commit (3293 passed, 2 skipped). | REPRODUCED |
| DOC-DRIFT-200 | [#163](../.scratch/reviews/pr-163.md) | LOW | PRESENT | `on_error=None` is the only default, so the two hooks differ by truthiness and a fourth caller can pick a third behaviour unnoticed. | REPRODUCED |
| DOC-DRIFT-201 | [#164](../.scratch/reviews/pr-164.md) | LOW | PRESENT | `docs/design/threads.md:673` cross-reference points at §4 where the statement it supersedes lives in §4.7. | DOC_READ |
| DOC-DRIFT-202 | [#165](../.scratch/reviews/pr-165.md) | LOW | PRESENT | `serve/edit.py:619` docstring claims three accepted spellings while `_find_item` now accepts four (adds a retired id). | REPRODUCED |
| DOC-DRIFT-203 | [#165](../.scratch/reviews/pr-165.md) | LOW | HISTORICAL_ONLY | `in-prog-logs/perf-editor-save-single-build.md:105` names `keys.report_deleted_keys`, which this PR deleted. | REPRODUCED |
| DOC-DRIFT-204 | [#167](../.scratch/reviews/pr-167.md) | LOW | PRESENT | `docs/design/living-notes-plan.md:59,70` still describe the old event schema and `uuid5` derivation, omitting `fingerprint`. | DOC_READ |
| DOC-DRIFT-205 | [#167](../.scratch/reviews/pr-167.md) | LOW | PRESENT | `append_event`'s both-fields refusal exists only on the write path; `load_events` silently reads a file carrying both. | REPRODUCED |
| DOC-DRIFT-206 | [#168](../.scratch/reviews/pr-168.md) | LOW | PRESENT | The unknown-key diagnostic reports `item.source_line` (front matter), landing ~7 lines above the offending key. | REPRODUCED |
| DOC-DRIFT-207 | [#168](../.scratch/reviews/pr-168.md) | LOW | PRESENT | `tests/test_history_edited.py:242-268` leaves a stray double blank line and silently deletes the `# --- read-only-ness` section banner. | REPRODUCED |
| DOC-DRIFT-208 | [#170](../.scratch/reviews/pr-170.md) | LOW | PRESENT | A sheet-qualified key never restricts which sheet the cell comes from; a `Sheet1!`-scoped name resolves `Sheet2!$B$2` with no diagnostic. | REPRODUCED |
| DOC-DRIFT-209 | [#170](../.scratch/reviews/pr-170.md) | LOW | PRESENT | `docs/design/backlog.md:873-874` keeps two stale line citations (`sources.py:230`, `:465` are now 232 and 472). | REPRODUCED |
| DOC-DRIFT-210 | [#171](../.scratch/reviews/pr-171.md) | LOW | PRESENT | Writable loads now rewrite files outside the project root (e.g. `site.pages: ../docs`), with no containment check or documentation. | REPRODUCED |

### TEST-GAP

A test cannot fail, or the behaviour it should pin is untested.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| TEST-GAP-001 | [#21](../.scratch/reviews/pr-21.md) | MEDIUM | PRESENT | Changelog's blanket "no longer drops focus and the caret" is false for the link picker's filter input (no `data-edit-key`, rebuilt each render). | CODE_READ |
| TEST-GAP-002 | [#21](../.scratch/reviews/pr-21.md) | MEDIUM | PRESENT | New focus/caret logic asserted only by substring greps over source; a real regression passes while a rename fails the suite. | CODE_READ |
| TEST-GAP-003 | [#22](../.scratch/reviews/pr-22.md) | MEDIUM | PRESENT | The "Coda" net-effect check is vacuous — `moved` compares two identical snapshots and uses `<=` where steps use `==`. | CODE_READ |
| TEST-GAP-004 | [#112](../.scratch/reviews/pr-112.md) | MEDIUM | PRESENT | the new paragraph calls `ls --board` "the one command" reporting `no items match` and exiting 0; five `ls` filters behave that way, and the file already says so. | REPRODUCED |
| TEST-GAP-005 | [#112](../.scratch/reviews/pr-112.md) | MEDIUM | PRESENT | the changelog/body claim `tests/test_exit_codes.py` "pins every code in that table" is false for 4 of 16 entries (`revise`, `release`, `check --workspace`, `build --reseal`). | CODE_READ |
| TEST-GAP-006 | [#155](../.scratch/reviews/pr-155.md) | MEDIUM | PRESENT | `"<s>" not in html` is dead code — the fixture never emits `~~…~~`, and the docstring's strikethrough claim is false | CODE_READ |
| TEST-GAP-007 | [#157](../.scratch/reviews/pr-157.md) | MEDIUM | PRESENT | No test uses a hyphenated prefix (`LOG`, `ENT`, `NTE` only), so the HIGH finding is invisible to the new 24-test suite | CODE_READ |
| TEST-GAP-008 | [#163](../.scratch/reviews/pr-163.md) | MEDIUM | PRESENT | New test passes only because its fixture has one read-only-reference file; a second writable referencing file fails its "rolled back" assertion. | REPRODUCED |
| TEST-GAP-009 | [#165](../.scratch/reviews/pr-165.md) | MEDIUM | PRESENT | Pre-existing hand-deleted-key test still asserts the load-time WARNING this PR deleted, so it now passes on two unrelated warnings. | REPRODUCED |
| TEST-GAP-010 | [#167](../.scratch/reviews/pr-167.md) | MEDIUM | PRESENT | Second node spawn in `test_vscode_extension.py:438-440` still capped at `timeout=10`, so the PR's "only node spawn in the suite" premise is false. | CODE_READ |
| TEST-GAP-011 | [#167](../.scratch/reviews/pr-167.md) | MEDIUM | PRESENT | `history.py:481-485` read-side discriminator is load-bearing (two redactions of one target) and completely untested. | REPRODUCED |
| TEST-GAP-012 | [#22](../.scratch/reviews/pr-22.md) | LOW | PRESENT | The fixture declares an `amends` link type no step ever posts, leaving that inverse untested. | CODE_READ |
| TEST-GAP-013 | [#31](../.scratch/reviews/pr-31.md) | LOW | PRESENT | The `<pre>` badge-suppression guard is unreachable — markdown-it always appends a trailing newline to fenced code. | REPRODUCED |
| TEST-GAP-014 | [#46](../.scratch/reviews/pr-46.md) | LOW | FIXED | New try/except around `format_value`/`format_bounds` has no test and is nearly unreachable. | REPRODUCED |
| TEST-GAP-015 | [#86](../.scratch/reviews/pr-86.md) | LOW | PRESENT | Nothing in the suite or user docs would notice that divergence — the parity rule is documentation-only, and the editor's `'title or tags'` placeholder is unpinned. | REPRODUCED |
| TEST-GAP-016 | [#91](../.scratch/reviews/pr-91.md) | LOW | PRESENT | The module-level `0.0.0+unknown` fallback branch is untested — deleting it leaves the suite green while `import refdes` raises in a raw checkout. | REPRODUCED |
| TEST-GAP-017 | [#94](../.scratch/reviews/pr-94.md) | LOW | PRESENT | The `lead` terminator guard the log describes is covered by no test — deleting it still yields 55 passed | REPRODUCED |
| TEST-GAP-018 | [#95](../.scratch/reviews/pr-95.md) | LOW | PRESENT | `expanded_checks` and `expanded_calc_refs` terms of the tally have no test; removing them leaves the suite fully green | REPRODUCED |
| TEST-GAP-019 | [#115](../.scratch/reviews/pr-115.md) | LOW | PRESENT | two of the three call sites printing the new clause (calc references, `checks: against:`) have no committed test; the in-prog-log cites stale pre-change line numbers. | CODE_READ |
| TEST-GAP-020 | [#125](../.scratch/reviews/pr-125.md) | LOW | PRESENT | No test added although `tests/test_docs_examples.py` provides the pattern; second drift of these blocks (first was PR 123's N3). | CODE_READ |
| TEST-GAP-021 | [#126](../.scratch/reviews/pr-126.md) | LOW | PRESENT | Nothing pins the docs the new message points at — no test references `docs_url`/`DOCS_URL`; the `## Links` anchor can die silently. | CODE_READ |
| TEST-GAP-022 | [#127](../.scratch/reviews/pr-127.md) | LOW | PRESENT | The two branches making the handler safe (second-SIGTERM self-kill, registration-failure fallback) are untested; the double-signal probe stayed in `.scratch/`. | CODE_READ |
| TEST-GAP-023 | [#140](../.scratch/reviews/pr-140.md) | LOW | PRESENT | `hash_mismatch kept` is newly documented as deliberate but no test pins it, leaving the one non-`ok` state that still honestly says `kept` unprotected. | CODE_READ |
| TEST-GAP-024 | [#149](../.scratch/reviews/pr-149.md) | LOW | PRESENT | Summary message's plural/number agreement is an inline f-string conditional with no test exercising the `n >= 2` branch | CODE_READ |
| TEST-GAP-025 | [#154](../.scratch/reviews/pr-154.md) | LOW | PRESENT | Behavioral harness always sets `position.character = before.length`, so the mid-word case is untested, and it asserts covered text only, never resulting document text | CODE_READ |
| TEST-GAP-026 | [#158](../.scratch/reviews/pr-158.md) | LOW | PRESENT | The one genuinely stricter effect of the flip (retired calc unit spelling becomes a build error) has no test; dropping `build.py:1332`'s branch would still pass everything | CODE_READ |
| TEST-GAP-027 | [#161](../.scratch/reviews/pr-161.md) | LOW | PRESENT | With `--keep-going` the bad option is dropped from the panel with no trace there, and nothing pins it | REPRODUCED |
| TEST-GAP-028 | [#175](../.scratch/reviews/pr-175.md) | LOW | PRESENT | The "overlay only restates the standard" guard at `standards.py:149-150` has no test; mutating it out changes nothing. | REPRODUCED |
| TEST-GAP-029 | [#175](../.scratch/reviews/pr-175.md) | LOW | PRESENT | The `types.<name>: null` `isinstance` guard at `standards.py:141-142` is untested dead weight, unreachable in a loading project. | REPRODUCED |

### EDITOR-API

Preview and edit endpoints disagree about the same question.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| EDITOR-API-001 | [#9](../.scratch/reviews/pr-9.md) | MEDIUM | PRESENT | 409 retry re-posts the whole original `ops` array, bypassing optimistic concurrency for already-applied ops. | CODE_READ |
| EDITOR-API-002 | [#9](../.scratch/reviews/pr-9.md) | MEDIUM | PRESENT | `postAll` persists draft revision before dropping the applied op and never persists the removal; sessionStorage keeps stale ops. | REPRODUCED |
| EDITOR-API-003 | [#9](../.scratch/reviews/pr-9.md) | MEDIUM | PRESENT | Edit service rebuilds config as `refdes-project.yaml`, so a project started with `-c <other>` can never save from the UI. | REPRODUCED |
| EDITOR-API-004 | [#14](../.scratch/reviews/pr-14.md) | MEDIUM | PRESENT | Undoing a pending link add converts it into a pending remove; save then refuses and the bogus op persists in the draft. | REPRODUCED |
| EDITOR-API-005 | [#14](../.scratch/reviews/pr-14.md) | MEDIUM | PRESENT | `_plan_key_line_removal` silently destroys comments on inner lines of a multi-line flow list when the last target leaves. | REPRODUCED |
| EDITOR-API-006 | [#14](../.scratch/reviews/pr-14.md) | MEDIUM | PRESENT | `candidatesFor` yields no candidates when `target_types` is empty (e.g. `decision.blocked_by`), though the server treats empty as unrestricted. | REPRODUCED |
| EDITOR-API-007 | [#18](../.scratch/reviews/pr-18.md) | MEDIUM | PRESENT | `create_item` reads destination bytes then `os.replace`s with no revision check, silently discarding a concurrent external write. | REPRODUCED |
| EDITOR-API-008 | [#18](../.scratch/reviews/pr-18.md) | MEDIUM | PRESENT | Workspace half of the destination contract is unreachable — no workspace control in the form, preview/suggest ignore workspace. | CODE_READ |
| EDITOR-API-009 | [#85](../.scratch/reviews/pr-85.md) | MEDIUM | PRESENT | The editor-injected `date` value defeats the fix's own `inherited` skip predicate, so `date:` is written over the file's `defaults:` date. | REPRODUCED |
| EDITOR-API-010 | [#18](../.scratch/reviews/pr-18.md) | LOW | PRESENT | Preview and create endpoints disagree on empty-string id: preview auto-plans, POST refuses it as not shaped like a display id. | REPRODUCED |
| EDITOR-API-011 | [#18](../.scratch/reviews/pr-18.md) | LOW | PRESENT | `refreshPreview` has no in-flight guard, so out-of-order fetches can show a superseded "would be" id. | CODE_READ |
| EDITOR-API-012 | [#19](../.scratch/reviews/pr-19.md) | LOW | PRESENT | Launch token now injected into every preview HTML response including author-supplied assets — a live credential in project-controlled documents. | REPRODUCED |
| EDITOR-API-013 | [#31](../.scratch/reviews/pr-31.md) | LOW | PRESENT | `_preview` reads page bytes and `state.snapshot.project` from different generations; positional decoration makes this a wrong attribution. | CODE_READ |
| EDITOR-API-014 | [#67](../.scratch/reviews/pr-67.md) | LOW | PRESENT | `pdf_pick` decided by query *presence* in api.py vs *non-emptiness* in `propose_payload`; `?page=` present-but-empty yields 400 key is required, contradicting new docstring | REPRODUCED |
| EDITOR-API-015 | [#71](../.scratch/reviews/pr-71.md) | LOW | PRESENT | `serve/edit.py` keys the session digest by path, so two PDF picks of one file keep only the last digest; the first pick's byte guard is dropped | CODE_READ |
| EDITOR-API-016 | [#85](../.scratch/reviews/pr-85.md) | LOW | PRESENT | `preview_creation` discards `_resolve_destination`'s refusal reason, previewing a wrong-series id with `reason: None`. | REPRODUCED |
| EDITOR-API-017 | [#111](../.scratch/reviews/pr-111.md) | LOW | PRESENT | `_item_view` cited at `serve/api.py:227`; the `def` is at `:228`. | DOC_READ |
| EDITOR-API-018 | [#151](../.scratch/reviews/pr-151.md) | LOW | PRESENT | Title signal can disagree purely from a display-id rename, because `item.title` falls back to `self.id` | REPRODUCED |

### REPORT-DRIFT

A PR body, changelog, or in-prog log states figures that do not reproduce.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| REPORT-DRIFT-001 | [#29](../.scratch/reviews/pr-29.md) | MEDIUM | HISTORICAL_ONLY | PR body's "2112 passed" does not reproduce: test hard-codes U+00B5 while pint 0.26.1 emits U+03BC; suite is red at this commit. | REPRODUCED |
| REPORT-DRIFT-002 | [#30](../.scratch/reviews/pr-30.md) | MEDIUM | PRESENT | `:1080-1081` still claims the repo has no test CI — one of three occurrences left, contradicting the rewritten paragraph. | DOC_READ |
| REPORT-DRIFT-003 | [#30](../.scratch/reviews/pr-30.md) | MEDIUM | PRESENT | `:1240-1242` says `.github/workflows/` "holds only `docs.yml`"; `tests.yml` is present (Pages half UNVERIFIED). | DOC_READ |
| REPORT-DRIFT-004 | [#30](../.scratch/reviews/pr-30.md) | MEDIUM | HISTORICAL_ONLY | Suite is red at this commit while the recorded gate claims `pytest -q -x` passing — micro-sign vs pint 0.26.1. | REPRODUCED |
| REPORT-DRIFT-005 | [#80](../.scratch/reviews/pr-80.md) | MEDIUM | FIXED | The gate's output has no home in the tracked backlog, so nothing is obliged to fix the three confirmed HIGH defects it found. | CODE_READ |
| REPORT-DRIFT-006 | [#8](../.scratch/reviews/pr-8.md) | LOW | HISTORICAL_ONLY | PR body claims "Full suite: 1885 passed"; merge commit is 1921 passed + 1 skipped — does not reproduce. | DOC_READ |
| REPORT-DRIFT-007 | [#9](../.scratch/reviews/pr-9.md) | LOW | HISTORICAL_ONLY | PR body counts wrong: "22"/"10" tests (actual 26/11), "twelve refusing" vs 7, "1922 passed" is the collected count. (4 sub-claims in this block.) | DOC_READ |
| REPORT-DRIFT-008 | [#10](../.scratch/reviews/pr-10.md) | LOW | PRESENT | Body's verification figures describe the pre-merge base; the skip is never mentioned; AGENTS.md's "~99 findings" is 193 under CI ruff. | REPRODUCED |
| REPORT-DRIFT-009 | [#27](../.scratch/reviews/pr-27.md) | LOW | PRESENT | "same shape as citation ids and figure ids" is wrong — citation ids allow uppercase/no cap, figure ids are unchecked. | CODE_READ |
| REPORT-DRIFT-010 | [#28](../.scratch/reviews/pr-28.md) | LOW | HISTORICAL_ONLY | Body claims fence-order vs sorted ordering "is documented with each surface's real output"; `links.md` documents neither. | DOC_READ |
| REPORT-DRIFT-011 | [#42](../.scratch/reviews/pr-42.md) | LOW | PRESENT | Changelog says `add-preset`/`remove-preset` "no longer append CRLF"; neither appends — they do an in-place span replacement and whole-file write. | REPRODUCED |
| REPORT-DRIFT-012 | [#72](../.scratch/reviews/pr-72.md) | LOW | PRESENT | Changelog fragment claims "Nine `Status:` lines" but the diff rewrites three `**Status:` lines plus six prose claims | DOC_READ |
| REPORT-DRIFT-013 | [#73](../.scratch/reviews/pr-73.md) | LOW | HISTORICAL_ONLY | PR body's "pre-existing 81-char line at `:284`" does not reproduce — 79 chars at merge, 73 in `HEAD~1`; intended line UNVERIFIED | DOC_READ |
| REPORT-DRIFT-014 | [#76](../.scratch/reviews/pr-76.md) | LOW | HISTORICAL_ONLY | PR body says the `Item.links`/`Item.resolved_links` warning and its `model.py` cross-reference are "untouched"; the diff reflows those two lines | REPRODUCED |
| REPORT-DRIFT-015 | [#78](../.scratch/reviews/pr-78.md) | LOW | HISTORICAL_ONLY | PR body's reported full-suite count (2548 passed) does not reproduce at the merge commit (2625 passed). | DOC_READ |
| REPORT-DRIFT-016 | [#80](../.scratch/reviews/pr-80.md) | LOW | HISTORICAL_ONLY | One code citation in BUG 3 is off by three lines — report says `seal.py:323`, message is built at `:325-326`. | CODE_READ |
| REPORT-DRIFT-017 | [#83](../.scratch/reviews/pr-83.md) | LOW | PRESENT | Changelog fragment claims "Three user-facing messages" but gives exactly two (three reprs in two messages). | DOC_READ |
| REPORT-DRIFT-018 | [#83](../.scratch/reviews/pr-83.md) | LOW | HISTORICAL_ONLY | PR body's stated test run (`2611 passed`, `test_schema_json.py` ignored) does not reproduce in the review environment (`2644 passed`, 2644 environment has jsonschema). | REPRODUCED |
| REPORT-DRIFT-019 | [#95](../.scratch/reviews/pr-95.md) | LOW | HISTORICAL_ONLY | PR body and work log both report `2719 passed, 2 skipped`; actual at merge commit is 2723 | DOC_READ |
| REPORT-DRIFT-020 | [#96](../.scratch/reviews/pr-96.md) | LOW | HISTORICAL_ONLY | PR body claims `2722 passed, 2 skipped` with baseline 2713; actual is 2732 | DOC_READ |
| REPORT-DRIFT-021 | [#97](../.scratch/reviews/pr-97.md) | LOW | HISTORICAL_ONLY | Work log's reproduction prose says two `key:` lines minted; the fixture mints three | REPRODUCED |
| REPORT-DRIFT-022 | [#97](../.scratch/reviews/pr-97.md) | LOW | PRESENT | Read-only tests' `rglob("*.md")` byte-identity snapshot cannot see `.yaml` items or `.refdes/` writes, yet docstring claims "byte-identical" | CODE_READ |
| REPORT-DRIFT-023 | [#111](../.scratch/reviews/pr-111.md) | LOW | FIXED | every `base.yaml` line citation in §4.4 (and §10's precedent table) is off by one, a consistent +1 offset. | CODE_READ |
| REPORT-DRIFT-024 | [#111](../.scratch/reviews/pr-111.md) | LOW | PRESENT | the `difflib` survey claims "only for did-you-mean and title similarity", missing `difflib.unified_diff` in `serve/edit.py`. | CODE_READ |
| REPORT-DRIFT-025 | [#112](../.scratch/reviews/pr-112.md) | LOW | HISTORICAL_ONLY | PR body's suite count (2781 passed) does not match the merge commit (2821 passed). | DOC_READ |
| REPORT-DRIFT-026 | [#113](../.scratch/reviews/pr-113.md) | LOW | HISTORICAL_ONLY | PR body's suite count (2793 passed) does not match the merge commit (2851 passed). | DOC_READ |
| REPORT-DRIFT-027 | [#115](../.scratch/reviews/pr-115.md) | LOW | PRESENT | the changelog claims `tests/test_keys_restore.py` "reproduces the whole two-project scenario through the CLI"; it hand-writes the upstream artifact as JSON. | CODE_READ |
| REPORT-DRIFT-028 | [#126](../.scratch/reviews/pr-126.md) | LOW | HISTORICAL_ONLY | PR body's "After" blocks are stale against the merged diff — shipped messages dropped the re-mint clause, audit parenthetical, and any `revise` mention. | CODE_READ |
| REPORT-DRIFT-029 | [#135](../.scratch/reviews/pr-135.md) | LOW | HISTORICAL_ONLY | Fixture count off by one: table has 18 rows but 19 distinct filenames (`ds-dense.pdf` and `ds-manynums.pdf` share one). | DOC_READ |
| REPORT-DRIFT-030 | [#139](../.scratch/reviews/pr-139.md) | LOW | HISTORICAL_ONLY | PR body's site-survey line numbers are off by one for `cli.py` (526 vs 525). | REPRODUCED |
| REPORT-DRIFT-031 | [#141](../.scratch/reviews/pr-141.md) | LOW | HISTORICAL_ONLY | The in-prog-log's ruff baseline count is off by two, missing both `B905` findings. | REPRODUCED |
| REPORT-DRIFT-032 | [#143](../.scratch/reviews/pr-143.md) | LOW | HISTORICAL_ONLY | The test table has 14 cases, not 15 (body and log both say 15), and the body's full-suite count does not reproduce at the merge commit. | REPRODUCED |
| REPORT-DRIFT-033 | [#144](../.scratch/reviews/pr-144.md) | LOW | HISTORICAL_ONLY | The scope statement is a stale snapshot: the merge adds PRs 141/142/143, so the delta is 21 commits, not the claimed 17. | REPRODUCED |
| REPORT-DRIFT-034 | [#151](../.scratch/reviews/pr-151.md) | LOW | HISTORICAL_ONLY | PR body claims "Six new tests"; the diff adds five test functions | REPRODUCED |
| REPORT-DRIFT-035 | [#154](../.scratch/reviews/pr-154.md) | LOW | PRESENT | Changelog and test docstring overstate the mechanism for the second symptom (VS Code filtering); the stronger causal claim is unverifiable | DOC_READ |
| REPORT-DRIFT-036 | [#154](../.scratch/reviews/pr-154.md) | LOW | HISTORICAL_ONLY | `in-prog-logs/vscode-id-completion-range.txt` was committed still saying the suite run was pending, with an unedited self-correction and a gitignored probe citation | DOC_READ |
| REPORT-DRIFT-037 | [#162](../.scratch/reviews/pr-162.md) | LOW | HISTORICAL_ONLY | PR body's suite counts (3283/3280) don't match the merge commit (3291 passed, 2 skipped). | REPRODUCED |

### SCHEMA-VALID

Validation accepts a shape the rest of the system cannot handle.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| SCHEMA-VALID-001 | [#71](../.scratch/reviews/pr-71.md) | MEDIUM | PRESENT | `accept_supported` derived only from `authorize_source_path`, so Accept is enabled for an all-numeric row whose identity is the empty tuple → `ambiguous quoted row` | REPRODUCED |
| SCHEMA-VALID-002 | [#84](../.scratch/reviews/pr-84.md) | MEDIUM | PRESENT | `keys restore` was added to the docs' `--no-write` table but not to the flag's own help string, and the guard test compares against a duplicated set literal. | REPRODUCED |
| SCHEMA-VALID-003 | [#84](../.scratch/reviews/pr-84.md) | MEDIUM | PRESENT | `run_checks` gates the shared unknown-key diagnostic on `"@" in target_id` only, so a bare key in `checks: against:` still gets the pre-PR message. | REPRODUCED |
| SCHEMA-VALID-004 | [#89](../.scratch/reviews/pr-89.md) | MEDIUM | PRESENT | The scalar-for-list check does not cover a list-typed field's declared `default:`, so one schema line poisons every item with no diagnostic and exit 0. | REPRODUCED |
| SCHEMA-VALID-005 | [#96](../.scratch/reviews/pr-96.md) | MEDIUM | PRESENT | Confident-match rule fires on unrelated short words (`datasheet:`→`date`, `order:`→`owner`, `description:`→`citations`), and following the prescribed fix silently misfiles the value | REPRODUCED |
| SCHEMA-VALID-006 | [#10](../.scratch/reviews/pr-10.md) | LOW | PRESENT | Deterministic 413 probe parses one `sock.recv(1024)`; a short read raises ValueError/IndexError. | CODE_READ |
| SCHEMA-VALID-007 | [#11](../.scratch/reviews/pr-11.md) | LOW | FIXED | `schema-reference.md:319,328` and `checks.md` still describe `check_severity` as scalar-only, contradicting the mapping documented in this same PR. | DOC_READ |
| SCHEMA-VALID-008 | [#18](../.scratch/reviews/pr-18.md) | LOW | PRESENT | A legal unindented `items:` block sequence is refused as "not the last block in the file" though nothing follows. | REPRODUCED |
| SCHEMA-VALID-009 | [#42](../.scratch/reviews/pr-42.md) | LOW | PRESENT | Byte-for-byte fidelity contract holds only for `equal` lines; a `delete` opcode on a repeated line silently drops its terminator, falsifying the absolute docstring. | REPRODUCED |
| SCHEMA-VALID-010 | [#79](../.scratch/reviews/pr-79.md) | LOW | PRESENT | New status paragraph says the panel shipped while the sentence above still says "This document still changes no authoring behaviour" — self-contradicting. | DOC_READ |
| SCHEMA-VALID-011 | [#80](../.scratch/reviews/pr-80.md) | LOW | PRESENT | L1's "no published docs URL anywhere in the repo" is contradicted by `pyproject.toml:62`'s `[project.urls] Documentation`. | DOC_READ |
| SCHEMA-VALID-012 | [#114](../.scratch/reviews/pr-114.md) | LOW | PRESENT | the marker-scope rule reads as a corpus rule and then contradicts itself (search the current item's body only, yet exclude the current item). | DOC_READ |
| SCHEMA-VALID-013 | [#122](../.scratch/reviews/pr-122.md) | LOW | PRESENT | §4b heading contradicts the finding it introduces — it says "nothing re-attaches" for a case where all four bare references re-attached silently. | DOC_READ |
| SCHEMA-VALID-014 | [#129](../.scratch/reviews/pr-129.md) | LOW | PRESENT | The whitelist in shared `mapping_from_dict` also gates bundled `migration.yaml` files, aborting an `apply_standard_upgrade` chain mid-way with `configuration error`/exit 2. | REPRODUCED |
| SCHEMA-VALID-015 | [#133](../.scratch/reviews/pr-133.md) | LOW | PRESENT | `scaffold.py:198` `_joined_blocks` indexes `entries[0]` with no guard; an empty list raises `IndexError` out of `refdes init`. | REPRODUCED |
| SCHEMA-VALID-016 | [#144](../.scratch/reviews/pr-144.md) | LOW | PRESENT | §0 and §1 N2 quote the long clause string as byte-identical, contradicting the report's own evidence and docs. | DOC_READ |
| SCHEMA-VALID-017 | [#155](../.scratch/reviews/pr-155.md) | LOW | PRESENT | Pending changelog fragment's absolutes ("~320 ms to ~132 ms") are contradicted by this PR's own re-measurement (551.7 → 343.3 ms) and the PR leaves it unchanged | DOC_READ |

### DIAG-TRACE

A diagnostic promises no traceback and delivers one.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| DIAG-TRACE-001 | [#67](../.scratch/reviews/pr-67.md) | MEDIUM | PRESENT | `int()` on unbounded-length query `page`/`row`/`token` raises ValueError, killing the handler thread — client gets RemoteDisconnected, no 422 | REPRODUCED |
| DIAG-TRACE-002 | [#132](../.scratch/reviews/pr-132.md) | MEDIUM | FIXED | `refdes revise` still prints a raw `PermissionError` traceback when the item files — the write it exists for — are unwritable. | REPRODUCED |
| DIAG-TRACE-003 | [#132](../.scratch/reviews/pr-132.md) | MEDIUM | FIXED | `refdes id` still prints a raw `PermissionError` traceback, and is not in the PR's "Deliberately left alone" list. | REPRODUCED |
| DIAG-TRACE-004 | [#139](../.scratch/reviews/pr-139.md) | MEDIUM | PRESENT | The changelog fragment puts `index` on the summary-only side, contradicting `cli.py:582` and the same PR's own docs and body. | REPRODUCED |
| DIAG-TRACE-005 | [#139](../.scratch/reviews/pr-139.md) | MEDIUM | PRESENT | The changelog fragment still ships the "never printed twice" claim the PR body says it corrected, and `stub-tests` prints both shapes. | REPRODUCED |
| DIAG-TRACE-006 | [#109](../.scratch/reviews/pr-109.md) | LOW | PRESENT | unguarded `.gitignore` read runs after `init` wrote files; a non-UTF-8/unreadable file raises out of `init`, leaving a traceback and a half-created project where the command previously exited 0. | REPRODUCED |
| DIAG-TRACE-007 | [#139](../.scratch/reviews/pr-139.md) | LOW | FIXED | `stub-tests` raises a raw `PermissionError` on a read-only tree, contradicting the `keys.md` no-traceback invariant two paragraphs below. | REPRODUCED |
| DIAG-TRACE-008 | [#141](../.scratch/reviews/pr-141.md) | LOW | PRESENT | The declined repo-wide grep confirms ~20 more `except OSError`-composing sites; `pages.py:59` reaches `check`/`build` stdout with an absolute path. | REPRODUCED |

### CALC-ANCHOR

Calc-block anchors and fragments are specified or emitted inconsistently.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| CALC-ANCHOR-001 | [#28](../.scratch/reviews/pr-28.md) | MEDIUM | PRESENT | `{{calcblock}}` matches rows, not fences, so a named fence with zero rows exists for the link surface and not the directive — error message denies a real block. | REPRODUCED |
| CALC-ANCHOR-002 | [#31](../.scratch/reviews/pr-31.md) | MEDIUM | PRESENT | The parallel walk consumes a reference on any text match, so an author's own `<code>` span or a skipped-unit ref steals the attribution. | REPRODUCED |
| CALC-ANCHOR-003 | [#143](../.scratch/reviews/pr-143.md) | MEDIUM | PRESENT | Tiers 1 and 2 bound only the outline title, not the needle's length, so a 2-char outline entry outranks a 0.974 near-exact match. | REPRODUCED |
| CALC-ANCHOR-004 | [#12](../.scratch/reviews/pr-12.md) | LOW | PRESENT | Changelog files a gate-weakening change under `.added` rather than `.changed`/`.breaking`; fragment lacks a trailing newline. | DOC_READ |
| CALC-ANCHOR-005 | [#15](../.scratch/reviews/pr-15.md) | LOW | PRESENT | Comment promises `calc:` column validation on empty selections, but `if rows and not any(...)` short-circuits so nothing is reported. | REPRODUCED |
| CALC-ANCHOR-006 | [#17](../.scratch/reviews/pr-17.md) | LOW | PRESENT | §3.6 cites §5.3 for `{{calcblock}}`; it is §5.4 — and the two sections carry opposite failure rules. | DOC_READ |
| CALC-ANCHOR-007 | [#25](../.scratch/reviews/pr-25.md) | LOW | PRESENT | Fragment group allows at most one colon, so `[[ID#calc:]]` and `[[ID#calc:a:b]]` render as mangled linkified hybrids with no diagnostic. | REPRODUCED |
| CALC-ANCHOR-008 | [#25](../.scratch/reviews/pr-25.md) | LOW | PRESENT | The "has no calc blocks … this item computes nothing" message also fires for imported items, which have no `body` here. | REPRODUCED |
| CALC-ANCHOR-009 | [#25](../.scratch/reviews/pr-25.md) | LOW | FIXED | `docs/links.md` still describes undeclared fragments as one warning; code now has four message shapes. | DOC_READ |
| CALC-ANCHOR-010 | [#27](../.scratch/reviews/pr-27.md) | LOW | PRESENT | The "Not a key" bullet omits that adding/renaming a fence name moves the owner's own `content_hash` (and invalidates history). | DOC_READ |
| CALC-ANCHOR-011 | [#27](../.scratch/reviews/pr-27.md) | LOW | FIXED | `docs/links.md`/`docs/blocks.md` gained no `#calc:`/`{{calcblock}}` section, so the fragment grammar is half-documented. | DOC_READ |
| CALC-ANCHOR-012 | [#28](../.scratch/reviews/pr-28.md) | LOW | PRESENT | The failure-mode list omits `{id} does not exist. Did you mean …?` and the rowless-named-block case. | REPRODUCED |
| CALC-ANCHOR-013 | [#28](../.scratch/reviews/pr-28.md) | LOW | PRESENT | "re-renders the same table — same anchor, caption, rows" is stated with no caveat; two directives emit duplicate anchors. | REPRODUCED |
| CALC-ANCHOR-014 | [#28](../.scratch/reviews/pr-28.md) | LOW | PRESENT | New changelog fragment ends without a trailing newline (same as PR 27's). | DOC_READ |
| CALC-ANCHOR-015 | [#31](../.scratch/reviews/pr-31.md) | LOW | PRESENT | Changelog fragment promises "an author's own code spans are left untouched", a guarantee the walk does not make. | DOC_READ |
| CALC-ANCHOR-016 | [#41](../.scratch/reviews/pr-41.md) | LOW | PRESENT | The identical dead `#blocked-by-and-the-cascade-report` anchor survives in three other files; the "61 links, 0 broken" check was page-scoped only. | DOC_READ |
| CALC-ANCHOR-017 | [#73](../.scratch/reviews/pr-73.md) | LOW | PRESENT | Changelog fragment asserts "all 135 inline code spans … are byte-identical" but the rewrite changed one span's text | REPRODUCED |
| CALC-ANCHOR-018 | [#93](../.scratch/reviews/pr-93.md) | LOW | PRESENT | Changelog fragment's `checks.md#...` doc link will be dead once folded into `CHANGELOG.md` verbatim (missing `docs/` prefix) | CODE_READ |
| CALC-ANCHOR-019 | [#98](../.scratch/reviews/pr-98.md) | LOW | PRESENT | Changelog fragment's summary says "the two places that claimed it did not exist are corrected"; only one page made a false claim | DOC_READ |
| CALC-ANCHOR-020 | [#144](../.scratch/reviews/pr-144.md) | LOW | PRESENT | §8 item 4 says "three breaking fragments in `[Unreleased]`" then names ten. | DOC_READ |
| CALC-ANCHOR-021 | [#154](../.scratch/reviews/pr-154.md) | LOW | PRESENT | Test extraction is anchored to literal source text, so renaming `typed` or removing the blank line causes a false failure | REPRODUCED |
| CALC-ANCHOR-022 | [#170](../.scratch/reviews/pr-170.md) | LOW | PRESENT | No `changelog.d/` fragment for a new user-facing capability, so XLSX sources won't appear in release notes. | CODE_READ |

### DIAG-WORD

The same condition is worded differently at each site.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| DIAG-WORD-001 | [#130](../.scratch/reviews/pr-130.md) | MEDIUM | PRESENT | A top-level repeat in a list file is mislabeled as being in `defaults:` whenever `defaults:` is an inline flow mapping on line 1. | REPRODUCED |
| DIAG-WORD-002 | [#141](../.scratch/reviews/pr-141.md) | MEDIUM | PRESENT | `_local_read_failure` keys on `FileNotFoundError`, so a directory at the cited path makes `check` and `fetch` word it differently. | REPRODUCED |
| DIAG-WORD-003 | [#141](../.scratch/reviews/pr-141.md) | MEDIUM | PRESENT | `stage_source_pins` (citations.py:1839) has the same condition in a third wording, "is not on disk", and its errors return to the browser. | CODE_READ |
| DIAG-WORD-004 | [#60](../.scratch/reviews/pr-60.md) | LOW | PRESENT | The three `kind="sealed"` refusals put three different key shapes into `details` (`{item,source_file,sealed}` / `+srcs` / `src,resolves_to,why`), so clients can't read one shape. | CODE_READ |
| DIAG-WORD-005 | [#130](../.scratch/reviews/pr-130.md) | LOW | PRESENT | A repeat nested one level inside a `defaults:` block loses the defaults context entirely — no owner, no item id. | REPRODUCED |
| DIAG-WORD-006 | [#130](../.scratch/reviews/pr-130.md) | LOW | PRESENT | `refdes id` prints every load error twice when it has pending items, so the new duplicate-key error appears twice (pre-existing). | REPRODUCED |
| DIAG-WORD-007 | [#150](../.scratch/reviews/pr-150.md) | LOW | PRESENT | `_print_reuse_note` uses one wording for both collision shapes, so a self-referential `former_ids:` reads as though two items were involved | REPRODUCED |
| DIAG-WORD-008 | [#152](../.scratch/reviews/pr-152.md) | LOW | PRESENT | Every new handler hard-codes `(read-only tree?)` via `model.destination_refusal`, making that claim for ENOSPC/EIO/ENAMETOOLONG too — contradicting the PR's own two-exceptions docs rationale | REPRODUCED |

### WRITE-ATOMIC

A write can be half-applied while reporting a clean refusal.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| WRITE-ATOMIC-001 | [#37](../.scratch/reviews/pr-37.md) | MEDIUM | FIXED | Mixed line endings cause every line in the file to be rewritten; this PR flipped which style wins (first CRLF anywhere wins). | REPRODUCED |
| WRITE-ATOMIC-002 | [#152](../.scratch/reviews/pr-152.md) | MEDIUM | FIXED | New `except OSError` claims "nothing in this file was touched", but non-atomic truncate-on-open `write_text` leaves item files empty/half-written on ENOSPC/EDQUOT/EIO while reporting a clean refusal | CODE_READ |
| WRITE-ATOMIC-003 | [#152](../.scratch/reviews/pr-152.md) | MEDIUM | PRESENT | Scaffold's config-write refusal prints "Nothing changed" while a partial write can leave a truncated `refdes-project.yaml`; the `.scratch` refusal has the same wording problem | CODE_READ |
| WRITE-ATOMIC-004 | [#32](../.scratch/reviews/pr-32.md) | LOW | PRESENT | §6's 1 MiB/5000-row cap is specified contradictorily (refuse vs truncate-and-flag). | DOC_READ |
| WRITE-ATOMIC-005 | [#37](../.scratch/reviews/pr-37.md) | LOW | FIXED | `splitlines()` breaks on exotic separators (\x0c, \u2028, …) silently rewriting prose, and a trailing newline is appended to files that lacked one — both falsify the changelog. | REPRODUCED |
| WRITE-ATOMIC-006 | [#93](../.scratch/reviews/pr-93.md) | LOW | PRESENT | Work log has a truncated anchor `checks.md#candidates-vs-decision` (missing `s`) | DOC_READ |
| WRITE-ATOMIC-007 | [#154](../.scratch/reviews/pr-154.md) | LOW | PRESENT | `_provide_completion_items_body` counts braces without skipping strings/comments/regex and can IndexError past EOF; a future `}` in a string would silently truncate the extracted region | CODE_READ |

### PERF

A stated cost or performance claim is wrong or overstated.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| PERF-001 | [#34](../.scratch/reviews/pr-34.md) | MEDIUM | PRESENT | The changelog/design cost story is wrong: a differing stat costs three full sha256 passes over every asset, synchronously under the lock on every save and create. | REPRODUCED |
| PERF-002 | [#102](../.scratch/reviews/pr-102.md) | MEDIUM | PRESENT | Every number is unreproducible from the repo; the cited baseline `refdes-optimization-plan.txt` is untracked/gitignored and §14's inventory doesn't match the shared scratch | DOC_READ |
| PERF-003 | [#171](../.scratch/reviews/pr-171.md) | MEDIUM | PRESENT | Every page diagnostic is reported twice on a writable load: `freeze_images` calls `load_pages`, then `build()` calls it again. | REPRODUCED |
| PERF-004 | [#78](../.scratch/reviews/pr-78.md) | LOW | PRESENT | Shipped comment attributes ~45% of model-build time to a measurement the PR's own body and log put at ~59%. | CODE_READ |
| PERF-005 | [#147](../.scratch/reviews/pr-147.md) | LOW | PRESENT | `_size_label` rounds to one decimal, so the warning reads "fetched 100.0 MB, over the 100.0 MB" at the threshold. | REPRODUCED |
| PERF-006 | [#162](../.scratch/reviews/pr-162.md) | LOW | PRESENT | `_THREAD_LOCKS` never shrinks, and the read-only-root branch `os.walk`s the whole tree (`.git`, `_site`, `node_modules`) on every command. | REPRODUCED |

### RENDER-ANCHOR

Rendered output contains duplicate or misplaced anchors.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| RENDER-ANCHOR-001 | [#24](../.scratch/reviews/pr-24.md) | MEDIUM | PRESENT | `id="calc-<name>"` emitted per block but names are unique only per item, so `document.html` renders duplicate DOM ids. | REPRODUCED |
| RENDER-ANCHOR-002 | [#26](../.scratch/reviews/pr-26.md) | MEDIUM | PRESENT | `block=""` is accepted and renders the item's unnamed calc block, though the spec says block must be a named existing block. | REPRODUCED |
| RENDER-ANCHOR-003 | [#26](../.scratch/reviews/pr-26.md) | MEDIUM | PRESENT | Two directives naming blocks of the same name on one page emit two identical `id="calc-<name>"` anchors. | REPRODUCED |

### IMAGE-ASSET

Image and asset paths resolve or freeze more than intended.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| IMAGE-ASSET-001 | [#35](../.scratch/reviews/pr-35.md) | MEDIUM | PRESENT | `sorted()` over mixed `(str, digest)`/`(str, None)` pairs raises `TypeError`, killing the build before the render pass reports the image error. | REPRODUCED |
| IMAGE-ASSET-002 | [#35](../.scratch/reviews/pr-35.md) | MEDIUM | PRESENT | Hash pass reads src off the markdown-it token while the render pass reads HTML-escaped `src`, so an `&` src hashes bytes the build refuses to publish. | REPRODUCED |
| IMAGE-ASSET-003 | [#23](../.scratch/reviews/pr-23.md) | LOW | PRESENT | `_SRC_ATTR_RE`'s `\bsrc=` also matches `data-src="…"`; first hit in tag wins. | CODE_READ |
| IMAGE-ASSET-004 | [#23](../.scratch/reviews/pr-23.md) | LOW | PRESENT | `_HASH_LEAF_RE` requires a trailing extension, so `_hashed_leaf`'s extensionless `leaf.<digest>` loses its provenance title. | REPRODUCED |
| IMAGE-ASSET-005 | [#34](../.scratch/reviews/pr-34.md) | LOW | PRESENT | Design §2 claims an image change "moves the revision token, so a body save can detect" a swap; saves check the item file's revision only. | DOC_READ |
| IMAGE-ASSET-006 | [#34](../.scratch/reviews/pr-34.md) | LOW | PRESENT | `site.assets` entries are unvalidated raw strings, so `[".."]` makes the poller hash an arbitrary outside tree on a timer. | REPRODUCED |
| IMAGE-ASSET-007 | [#35](../.scratch/reviews/pr-35.md) | LOW | PRESENT | `except OSError: digest = None` silently records an unreadable image the same as "unresolved", with no diagnostic. | REPRODUCED |
| IMAGE-ASSET-008 | [#53](../.scratch/reviews/pr-53.md) | LOW | PRESENT | `_capture_refusal` only matches bare `src == leaf`, so a `./name.png` relative ref is skipped and an upload can silently capture a dangling same-directory reference. | CODE_READ |
| IMAGE-ASSET-009 | [#171](../.scratch/reviews/pr-171.md) | LOW | PRESENT | Three shapes are silently never frozen: EOF block scalar without trailing newline, two `body:` scalars on one line, Unicode line breaks `splitlines()` splits but the parser doesn't. | REPRODUCED |
| IMAGE-ASSET-010 | [#171](../.scratch/reviews/pr-171.md) | LOW | PRESENT | `_freeze_span` re-parses the span prefix per image match (quadratic) and `freeze_images` re-runs on every writable load. | CODE_READ |

### PERM-OWNER

A rewrite changes a file's mode or owner.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| PERM-OWNER-001 | [#81](../.scratch/reviews/pr-81.md) | MEDIUM | PRESENT | A newly created seal file is mode 0600, not the usual 0644/0666&~umask — the chmod is inside `if os.path.exists(path):`. | REPRODUCED |
| PERM-OWNER-002 | [#162](../.scratch/reviews/pr-162.md) | MEDIUM | PRESENT | `atomic_write_text` creates new files 0600 because `mkstemp` mode is only copied when target exists; old `write_text` was umask-respecting. | REPRODUCED |
| PERM-OWNER-003 | [#162](../.scratch/reviews/pr-162.md) | LOW | PRESENT | `os.replace` hands the file to the writing process; the old in-place `open(path,"w")` preserved the original uid/gid. | CODE_READ |

### EDITOR-DRAFT

The browser editor's draft op lifecycle loses or invents operations.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| EDITOR-DRAFT-001 | [#150](../.scratch/reviews/pr-150.md) | MEDIUM | PRESENT | Reuse note prints from the empty-listing branch too, so it claims the live item "is listed above" when the listing is empty (contradicts the line above it and the docs) | REPRODUCED |
| EDITOR-DRAFT-002 | [#9](../.scratch/reviews/pr-9.md) | LOW | PRESENT | `coerce` silently returns raw string on NaN / non-`true` booleans, writing strings where YAML held numbers/bools. | REPRODUCED |
| EDITOR-DRAFT-003 | [#9](../.scratch/reviews/pr-9.md) | LOW | PRESENT | `load()` wraps getItem and JSON.parse in one try; a corrupt draft mirror is discarded with no message. | REPRODUCED |
| EDITOR-DRAFT-004 | [#9](../.scratch/reviews/pr-9.md) | LOW | PRESENT | `test_served_js_parses_as_es2020_modules` tracks strings not comments; drafts.js already half-scanned. | REPRODUCED |
| EDITOR-DRAFT-005 | [#13](../.scratch/reviews/pr-13.md) | LOW | PRESENT | Dead-status warning fires even when every entry failed to build, pointing at the wrong line on top of a real error. | REPRODUCED |
| EDITOR-DRAFT-006 | [#71](../.scratch/reviews/pr-71.md) | LOW | PRESENT | Cap-skipped page is reported, then the per-key loop adds a second wrong message: `gone — the text you confirmed no longer exists` | REPRODUCED |
| EDITOR-DRAFT-007 | [#88](../.scratch/reviews/pr-88.md) | LOW | PRESENT | `test_check_severity_status.py:222-229` builds its fixture by `.replace()` of a comment-bearing substring; reformatting a `#` comment makes it a silent no-op. | REPRODUCED |
| EDITOR-DRAFT-008 | [#126](../.scratch/reviews/pr-126.md) | LOW | FIXED | `docs/troubleshooting.md:226-229` describes `revise`'s limit but not the silent no-op it verified for an `ids:` mapping. | REPRODUCED |
| EDITOR-DRAFT-009 | [#127](../.scratch/reviews/pr-127.md) | LOW | PRESENT | "A signal that lands during teardown is still caught" only holds for a teardown a SIGTERM started; a first SIGTERM during a Ctrl+C stop interrupts teardown and escapes as a traceback. | REPRODUCED |
| EDITOR-DRAFT-010 | [#161](../.scratch/reviews/pr-161.md) | LOW | PRESENT | Template guard is keyed on the field *name* `options`, validator on `fspec.type`, so an overlay declaring `options: { type: list }` turns the crash into a silent drop on every rendered page | REPRODUCED |
| EDITOR-DRAFT-011 | [#170](../.scratch/reviews/pr-170.md) | LOW | PRESENT | The workbook is re-opened with `data_only=False` once per blank key inside the per-key loop (8 blank keys → 9 `load_workbook` calls). | REPRODUCED |

### EDITOR-REVISION

A save is accepted or refused without the check it advertises.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| EDITOR-REVISION-001 | [#60](../.scratch/reviews/pr-60.md) | MEDIUM | PRESENT | `_sealed_target_refusal` runs before the `existing == data` no-op, so identical bytes are 422 with `item=<sealed>` — the changelog's blanket "identical bytes stay a no-op" is wrong. | REPRODUCED |
| EDITOR-REVISION-002 | [#19](../.scratch/reviews/pr-19.md) | LOW | PRESENT | Serial is read after the page bytes in `_preview`/`_decorate`, so a rebuild in between labels a stale generation as current and the tab never reloads. | CODE_READ |
| EDITOR-REVISION-003 | [#22](../.scratch/reviews/pr-22.md) | LOW | PRESENT | `assert loser["current_text"] is not None` never compares the 409's text against the file, so stale-text answers pass. | CODE_READ |
| EDITOR-REVISION-004 | [#57](../.scratch/reviews/pr-57.md) | LOW | PRESENT | `files_payload` remote branch never surfaces problems/detail for a stale-bytes section, so `open_page: null` silently falls back in a clean-looking list. | REPRODUCED |
| EDITOR-REVISION-005 | [#120](../.scratch/reviews/pr-120.md) | LOW | HISTORICAL_ONLY | Report's promise table and §2e overstate F4 — the 409 body *does* carry a `path` field; only item/span-level detail is missing. | CODE_READ |

### YAML-EDGE

YAML edge cases in keys and duplicate detection.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| YAML-EDGE-001 | [#153](../.scratch/reviews/pr-153.md) | MEDIUM | PRESENT | `_construct_mapping_dupes` drops `_preserve_surrogate_scalars`, so an 11-digit config key crashes the config path with uncaught `TypeError` instead of a configuration error | REPRODUCED |
| YAML-EDGE-002 | [#167](../.scratch/reviews/pr-167.md) | LOW | PRESENT | The leading-zero-all-octal YAML ambiguity branch the docs name is never exercised (only the all-decimal case is forced). | REPRODUCED |

### CI-LINT

The lint/CI gate is weaker or broader than claimed.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| CI-LINT-001 | [#10](../.scratch/reviews/pr-10.md) | LOW | PRESENT | CLI `--select E9,F` replaces configured `extend-select = ["I"]`, so import sorting is checked nowhere; the file this PR touches still has I001. | REPRODUCED |
| CI-LINT-002 | [#108](../.scratch/reviews/pr-108.md) | LOW | PRESENT | skip message says "the flag half below still did", but `pytest.skip()` raises so the flag half never runs — the skip line itself is the false claim. | CODE_READ |
| CI-LINT-003 | [#142](../.scratch/reviews/pr-142.md) | LOW | PRESENT | The added `skipif` duplicates the identical root clause of the `skipif` directly above it. | CODE_READ |
| CI-LINT-004 | [#175](../.scratch/reviews/pr-175.md) | LOW | HISTORICAL_ONLY | PR body's `ruff check … --select I,F,E9` clean claim is false: it reports `I001` on touched `src/refdes/schema.py` (pre-existing). | REPRODUCED |

### VSCODE

The VS Code extension's behaviour does not match its own contract or tests.

| ID | PR | Severity | Baseline status | Finding | Evidence level |
|---|---:|---|---|---|---|
| VSCODE-001 | [#61](../.scratch/reviews/pr-61.md) | LOW | PRESENT | `FIND_ROOT` regex captures the body by brace formatting; an indented closing brace over-captures and a doc comment satisfies the marker assertion. | REPRODUCED |
| VSCODE-002 | [#154](../.scratch/reviews/pr-154.md) | LOW | PRESENT | `docs/design/editor-vscode-adapter.md:84` cites `extension.js:237-314` for completion; the provider now lives at 562-658 and this PR shifted it further | CODE_READ |

## Fix planning boundary

Use the HIGH fixes as completed corrective work. Reconcile each MEDIUM and
LOW marked PRESENT against the current commit before assigning a fix; the
repository advanced after the baseline, and several sweep PRs have already
corrected review nits. Keep the archive guard in its separate project.
