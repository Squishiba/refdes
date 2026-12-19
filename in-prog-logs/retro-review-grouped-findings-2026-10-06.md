# Grouped refdes review findings — 2026-10-06

Consolidation of the 167 per-PR retrospective reviews indexed by
`in-prog-logs/retro-review-consolidated-2026-10-05.md` (untracked, read
from `/home/jorb/work/refdes/`). This document deduplicates those reviews
into issue groups; it does not re-review the code.

**Every raw finding appears exactly once below.** HIGH and MEDIUM findings
are written out in full. LOW findings are given one compact line each, with
the PR and the affected site, because they are individually traceable but
not individually actionable. The per-group totals at the end of each
section add up to the coverage table, which is the check that nothing was
dropped.

## Scope and counts

| | PRs | with findings | HIGH | MEDIUM | LOW | raw total |
|---|---:|---:|---:|---:|---:|---:|
| Refdes (this document) | 163 | 145 | 10 | 122 | 370 | **502** |
| Paseo archive guard (separate doc) | 4 | 4 | 2 | 8 | 9 | **19** |
| Total | 167 | 149 | 12 | 130 | 379 | **521** |

The archive guard is a Paseo workflow add-on that happens to live in this
repository. It is a different project with a different risk profile, so its
findings, severities, and status live in
`in-prog-logs/paseo-archive-guard-review-findings-2026-10-06.md`. Nothing
about it is mixed in below except this row.

### The index undercounts by one LOW

The index states 12 HIGH / 130 MEDIUM / 378 LOW = 520. The reports' own
bodies give **12 HIGH / 130 MEDIUM / 379 LOW = 521**. The gap is PR 8:
its body states six numbered LOW findings (items 4–9) while its `VERDICT:`
line says five, and the index copied the verdict line. PR 9 has the same
shape (five LOWs in the body, four on the verdict line). Both were checked
by reading the bodies directly. 521 is the figure used throughout.

These are bookkeeping errors in the review reports, not findings against
the code, so they are not grouped with the rest. For the record:

| PR | Body says | `VERDICT:` line says | Note |
|---|---|---|---|
| #8 | 6 LOW (items 4–9) | 5 LOW | The index inherited the verdict line, so the index's LOW total is one short. |
| #9 | 5 LOW (five `### LOW` headings) | 4 LOW | Same shape; the index's per-PR column says 4 while its grand total absorbs the difference. |
| #17 | 6 LOW | 6 LOW | Agrees. The first extraction pass missed one because of a `(cosmetic)` qualifier after the severity word. |
| #21 | 1 LOW | 2 LOW | Verdict line overcounts. |
| #55 | 2 LOW | 2 LOW | Agrees. The first extraction pass counted a parenthetical the report explicitly excludes. |
| #80 | 2 LOW | 3 LOW | Verdict line overcounts; the report itself says its third item "is not a second defect". |
| #121 | 2 LOW | 1 LOW | Verdict line undercounts. |
| #138 | 5 LOW | 4 LOW | Verdict line undercounts. |
| #157 | 2 LOW | 3 LOW | Verdict line overcounts. |

Only PR 8 and PR 9 change the totals; the other seven are internal to their
own report and net to zero across the set. The extraction reconciled exactly
for all 167 PRs once these were accounted for.

## HIGH findings: current-main status

All ten refdes HIGHs were examined against `main` at `8ff0cc8` (the merge of
PR 175), the tip of the checkout. Two were resolved, one remains unverified,
and seven have reproduced behavior or matching code and docs. A matching code
path is weaker evidence than a current end-to-end reproduction.

| PR | Finding | Status on main | How it was checked |
|---|---|---|---|
| [#97](#h-97) | `former-ids propose` writes item files while three places promise it writes none | **CODE PATH PRESENT** | Running the command without flags regenerated `.refdes/schema.json`; `--no-write` prevented that side effect. Item-file rewrites were reproduced in the original review, but not re-run on current main. |
| [#113](#h-113) | A parse-guard rollback leaves another file linking to a key never written | **CODE PATH PRESENT** | `revise.py:919` restores the file on a guard rollback but never adds it to the returned refused set, and `keys.mint_missing` filters `landed` on that set. |
| [#134](#h-134) | A losing save restores an old citation lockfile over a successful writer's pins | **CODE PATH PRESENT** | `serve/edit.py:397` writes the lockfile *before* the `_disk_write_lock` block opened at `:435`; the conflict path at `:438` calls `_undo_accept`, restoring pre-write bytes. Code read, not executed. |
| [#140](#h-140) | The documented remedy for a missing kept copy cannot work | **CODE/DOC PATH PRESENT** | `docs/cli-reference.md:831` still says to re-run `refdes fetch --path <path>`; `citations.py:2285` short-circuits an already-pinned path unless `--update` is given. The current command behavior was not re-run; `refdes fetch --help` was checked. |
| [#157](#h-157) | A hyphenated type prefix makes reseal delete a protected legacy seal record | **REPRODUCED** | With prefix `WRK-NOTE` (history-backed) plus one build-sealed append-only type, `check` errors on the orphan; `build --reseal` then warns that legacy records "are kept as they are" *and* drops the record, deleting it from `sealed:`. |
| [#163](#h-163) | A refused refresh leaves a written reference on disk despite "rolled back" | **CODE PATH PRESENT** | `revise.py:1639` populates `refresh_rewrites` *after* the `_refresh_display_halves` handler at `:1628` calls `_rollback()`. Code read, not executed. |
| [#168](#h-168) | The `amends:` remedy is emitted for non-log items | **REPRODUCED** | Captured a `requirement`, edited it, and got the `amends: [REQ-001]` remedy from `build.py:3091`; following it errors with "amends may point at log, but REQ-001 is a requirement". |
| [#8](#h-8) | A design doc recommends a list-file layout the parser rejects | **NOT VERIFIED** | The defect is in `docs/design/candidate-parts.md`, and PRs 24–30 are the implementation phases that doc was written for. Whether its worked examples are still wrong is not established; treat as historical pending a read of the current doc. |
| [#15](#h-15) | The compare-block test fails on a pint-dependent micro-sign codepoint | **RESOLVED** | `tests/test_compare_block.py` is unchanged since PR 15 and now passes (12 passed). PR 47 (`6bb1363`, "pin the displayed micro sign instead of taking pint's") added `_MICRO_SIGN`, removing the pint-version dependence. |
| [#59](#h-59) | A PDF source can trigger an uncaught `TypeError` in fetch | **RESOLVED** | The report names PR 68 as the fix. `f0fb0f6` ("fix(sources): `PdfReader.extract()` accepts the protocol's `label` keyword (#68)") is on main, and `citations.py:1798` passes `label=label`, which every reader signature accepts. |

**On verification strength.** #134 needs two concurrent `refdes serve`
instances to reproduce and #163 needs a read-only item file among several
referencing one. Their current status rests on code reading. #97's current
run established a writable-load side effect, not the item-file rewrite.
#140's current status rests on docs, code, and command help. #157 and #168
were reproduced end to end.

**No MEDIUM was verified against current main.** The HIGHs were checked
because they are the ones that lose data or refuse a correct tree. The
MEDIUMs below are the reviews' findings as of their merge commits.

## Issue groups

Ordered by severity weight. These are issue families for triage, not 26 fix
tickets: a broad family such as `DOC-DRIFT` can contain many independent
changes. Group membership preserves where to look; individual findings
still need current-main verification before a fix is assigned.

| Group | Root cause | H | M | L | Total |
|---|---|---:|---:|---:|---:|
| [`DOC-REMEDY`](#doc-remedy) | Docs prescribe a remedy or behaviour that does not exist | 3 | 13 | 4 | 20 |
| [`DOC-SCOPE`](#doc-scope) | A design doc states a false premise about the surrounding system | 1 | 18 | 1 | 20 |
| [`TEST-PORT`](#test-port) | A test or CI leg is not portable or not actually exercised | 1 | 7 | 4 | 12 |
| [`CITE-LOCK`](#cite-lock) | The citation lockfile's recorded state is trusted over the disk | 1 | 5 | 8 | 14 |
| [`WRITE-CONCUR`](#write-concur) | Two cooperating writers are not actually excluded | 1 | 2 | 4 | 7 |
| [`SEAL-ORPHAN`](#seal-orphan) | A legacy seal record is misclassified and can be deleted | 1 | 0 | 18 | 19 |
| [`TXN-ROLLBACK`](#txn-rollback) | A rollback cannot undo what already landed | 1 | 0 | 4 | 5 |
| [`KEY-GUARD`](#key-guard) | The parse guard's refusal is not reported to the caller that filters on it | 1 | 0 | 2 | 3 |
| [`DOC-DRIFT`](#doc-drift) | Docs assert counts, citations, or inventories that the tree contradicts | 0 | 20 | 190 | 210 |
| [`TEST-GAP`](#test-gap) | A test cannot fail, or the behaviour it should pin is untested | 0 | 11 | 18 | 29 |
| [`EDITOR-API`](#editor-api) | Preview and edit endpoints disagree about the same question | 0 | 9 | 9 | 18 |
| [`REPORT-DRIFT`](#report-drift) | A PR body, changelog, or in-prog log states figures that do not reproduce | 0 | 5 | 32 | 37 |
| [`SCHEMA-VALID`](#schema-valid) | Validation accepts a shape the rest of the system cannot handle | 0 | 5 | 12 | 17 |
| [`DIAG-TRACE`](#diag-trace) | A diagnostic promises no traceback and delivers one | 0 | 5 | 3 | 8 |
| [`CALC-ANCHOR`](#calc-anchor) | Calc-block anchors and fragments are specified or emitted inconsistently | 0 | 3 | 19 | 22 |
| [`DIAG-WORD`](#diag-word) | The same condition is worded differently at each site | 0 | 3 | 5 | 8 |
| [`WRITE-ATOMIC`](#write-atomic) | A write can be half-applied while reporting a clean refusal | 0 | 3 | 4 | 7 |
| [`PERF`](#perf) | A stated cost or performance claim is wrong or overstated | 0 | 3 | 3 | 6 |
| [`RENDER-ANCHOR`](#render-anchor) | Rendered output contains duplicate or misplaced anchors | 0 | 3 | 0 | 3 |
| [`IMAGE-ASSET`](#image-asset) | Image and asset paths resolve or freeze more than intended | 0 | 2 | 8 | 10 |
| [`PERM-OWNER`](#perm-owner) | A rewrite changes a file's mode or owner | 0 | 2 | 1 | 3 |
| [`EDITOR-DRAFT`](#editor-draft) | The browser editor's draft op lifecycle loses or invents operations | 0 | 1 | 10 | 11 |
| [`EDITOR-REVISION`](#editor-revision) | A save is accepted or refused without the check it advertises | 0 | 1 | 4 | 5 |
| [`YAML-EDGE`](#yaml-edge) | YAML edge cases in keys and duplicate detection | 0 | 1 | 1 | 2 |
| [`CI-LINT`](#ci-lint) | The lint/CI gate is weaker or broader than claimed | 0 | 0 | 4 | 4 |
| [`VSCODE`](#vscode) | The VS Code extension's behaviour does not match its own contract or tests | 0 | 0 | 2 | 2 |
| | **10 HIGH, 122 MEDIUM, 370 LOW** | **10** | **122** | **370** | **502** |

### `DOC-REMEDY`

**Docs prescribe a remedy or behaviour that does not exist.** The doc tells the reader what to do, and following it does not work or does not do what it says.

3 HIGH · 13 MEDIUM · 4 LOW · PRs #8, #11, #13, #36, #39, #43, #84, #94, #97, #109, #121, #140, #145, #168

<a id="h-97"></a>
- **HIGH · PR #97** — `former-ids propose` rewrites item files silently (even on exit=1) while three places promise it writes none without `--confirm`

<a id="h-140"></a>
- **HIGH · PR #140** — The documented remedy `refdes fetch --path <path>` cannot restore a missing kept copy — it skips, makes no network call, and still prints `kept`.

<a id="h-168"></a>
- **HIGH · PR #168** — The new `amends: [...]` remedy is emitted for every captured item, but `amends:` is a `log`-only link, so following it errors.

- **MEDIUM · PR #8** — §7.2 entries end with bare `---` plus a fenced ```calc inside YAML; invalid YAML and not the `body: |` list-file spelling.

- **MEDIUM · PR #8** — §7.2 citation `{path: datasheets/mp1584.pdf, keep_copy: true}` is a build error; the "clean" example fails its own build.

- **MEDIUM · PR #11** — Item with no `status` silently escalates to `error` via `_severity_for`'s default fallback — exactly the failure §4.4 rejects.

- **MEDIUM · PR #11** — `docs/lifecycle.md` claims the diff view reports the status change; `diff_against` is hash-only and never field-level.

- **MEDIUM · PR #13** — Docs and changelog promise a "project-suppressible" warning; refdes has no project suppression key and no quiet flag, yet the body says the opposite.

- **MEDIUM · PR #36** — New "Known issue" note names the wrong trigger (minted `key:` line, not quoting) and recommends a blank-`id:` workaround that silently burns one id per run.

- **MEDIUM · PR #39** — Docs never say title-similarity matching is skipped entirely once the baseline carries surrogate keys, while the general sentence still promises it.

- **MEDIUM · PR #43** — New target-verb check bypassed by a two-hop link rename (`new not in mapping.links`); data lands with only a warning, chain applied one hop, no rollback.

- **MEDIUM · PR #43** — "No traceback" fix is one exception short: `UnicodeDecodeError` escapes `load_mapping`; and `except OSError` misreports `PermissionError` as a missing file.

- **MEDIUM · PR #43** — `build --dry-run` documented as skipping only sealing, which the `_load` change made false (now also suppresses key minting/link expansion, diverging from a real build).

- **MEDIUM · PR #94** — New doc pointer `docs/multi-board.md`/`docs/workspaces.md` is a repo-relative path that doesn't exist for installed users (docs not packaged)

- **MEDIUM · PR #121** — Sweep's inventory is wrong: eleven surviving `docs/...` literals, not seven; three omitted ones in `serve/upload.py` are the same user-facing category.

- **MEDIUM · PR #121** — The four `--no-write` info lines and `refdes check --help` now point at a Troubleshooting section that documents error shapes, not the keyless/unexpanded state.

LOW (4), one line each:

- #84 — The new "Losing a `key:` line…" troubleshooting remedy tells the user to diagnose with `refdes check`, which is itself a writable load that already minted the replacement key.
- #109 — "already covered" is a literal whitelist of seven spellings, so `.vscode/*`, `settings.json`, or a negated glob is missed — and appending after a negated glob wins git's last-match rule.
- #109 — the printed note tells the author to add a machine-specific absolute `yaml.schemas` path to their own `.vscode/settings.json` — the exact leak the PR exists to prevent, with no caveat.
- #145 — `docs/getting-started.md:83`'s "add those same four lines" has a second exception: `init` writes three when `.vscode/settings.json` already exists.

### `DOC-SCOPE`

**A design doc states a false premise about the surrounding system.** The spec's argument rests on a claim about code or behaviour that is not true.

1 HIGH · 18 MEDIUM · 1 LOW · PRs #8, #16, #32, #33, #73, #74, #99, #101, #144, #159, #164, #175

<a id="h-8"></a>
- **HIGH · PR #8** — Recommended list file uses `defaults:` + top-level sequence; `parse_list_file` hard-rejects it, so skeleton and §7.2 fixture don't load.

- **MEDIUM · PR #16** — PR body/in-prog-log claim "2011 passed"; at merge the same 2011 tests include one red (PR 15's micro-sign failure).

- **MEDIUM · PR #16** — §1 says a local `src` is "searched across `site.assets`", but resolution is source-relative-first and only bare filenames search.

- **MEDIUM · PR #16** — §7.3/§7.5 records "Architecture decided" without citing living-notes §6, which calls serve an optional client proposal.

- **MEDIUM · PR #16** — §4 claims "adds no new surface" while D2 puts resolved absolute source path + hash on hover, which `shown()` project-relativises deliberately.

- **MEDIUM · PR #32** — §4 grounds the two-file transaction on the write lock, but that lock is in-process only and the lockfile's revision is never checked, so a concurrent `refdes fetch` is silently overwritten.

- **MEDIUM · PR #32** — §7's stated guard (`parse_source_call` returns what it was given) can never succeed — the function returns `None` for any line carrying a unit, which §7 requires.

- **MEDIUM · PR #33** — §9.2's bare-reference capture scan is specified over `Project.image_results`, which by construction holds no page references, so page captures go through.

- **MEDIUM · PR #33** — §9.1's ambiguity check is keyed on "a different declared directory"; the build errors on any two distinct resolved paths, including nested copies in one directory.

- **MEDIUM · PR #73** — Rewritten paragraph claims an item with no cross-item calc reference hashes as under format 3; `source()` lines also changed at the 3→4 bump

- **MEDIUM · PR #74** — Replacement bullet claims "every stored hash records the format it was computed under"; pre-keys baselines and legacy scalar seals record none — format is inferred

- **MEDIUM · PR #99** — Premise "a type that does not exist" is false under the bundled `design-debate` preset — `option` exists there, contradicting a pinned test

- **MEDIUM · PR #101** — §2.1's premise "every mutation path already gates on a human" is false — only `former-ids propose` and `history redact` confirm; a plain `refdes check` rewrites the tree

- **MEDIUM · PR #101** — §3.1 lists a nonexistent `refdes` field type, and the doc's own quoted `creatable` rule implies it would be `true`, contradicting the work log

- **MEDIUM · PR #144** — F1's "falsifies a claim the delta makes twice" misrepresents both cited documents, since each names the exception 30–55 lines later.

- **MEDIUM · PR #159** — Report's B2 section stops one step short of the cause, and `revise.py:1473-1477`'s comment contradicts it (the rollback does answer, via a different pass that only warns)

- **MEDIUM · PR #164** — Merged docs claim `design-debate` has a "grouping capability" in seven places, but the preset declares no grouping link or set.

- **MEDIUM · PR #175** — The note claims the edit is a build error "not the history-backed 'edited after captured' warning", but both fire for any entry with a capture.

- **MEDIUM · PR #175** — `standards.py:134` docstring says subtypes never inherit `sealing:` (contradicted by its own cited doc and by `standards.py:641`), hiding a real opt-in.

LOW (1), one line each:

- #8 — Calls the 0%-margin check "tightest in this project"; `summary.html` sorts all evaluated checks tightest-first, so failures rank above.

### `TEST-PORT`

**A test or CI leg is not portable or not actually exercised.** Windows-only failures, skip guards that never skip, and matrix axes that do not match requires-python.

1 HIGH · 7 MEDIUM · 4 LOW · PRs #10, #15, #90, #116, #134, #142, #152, #170

<a id="h-15"></a>
- **HIGH · PR #15** — `test_compare_renders_pass_and_fail_columns` failed at the merge commit because the assertion expected U+00B5 µ while pint 0.26.1 rendered U+03BC μ. Resolved later by PR #47; the current test passes.

- **MEDIUM · PR #10** — "Four mechanical ruff fixes" framing hides rewrites to `Client.request` for every serve test and a real 3.13-only `Path.read_text(newline=)` bug fixed silently.

- **MEDIUM · PR #10** — Windows leg silently runs a different subset than ubuntu: symlink security check skips there, the skip-on-Linux check runs first time only there.

- **MEDIUM · PR #10** — Matrix pins only 3.11 while the package declares 3.11/3.12/3.13; the version axis is still unproven.

- **MEDIUM · PR #116** — `app.stop()`'s token-file cleanup is installed only after the startup prints, so a Ctrl+C in that window leaves the credential on disk and emits a traceback, breaking both the notice and the docs' promise.

- **MEDIUM · PR #116** — the test added for that promise is the repo's known load-flake — it signals into exactly that window, fails on `returncode == 0`, and stalls60 s; also `skipif`-ed on Windows.

- **MEDIUM · PR #142** — The sibling test at :313/:321 still pins the POSIX `strerror` verbatim from the same helper, so the PR's portability purpose is unmet.

- **MEDIUM · PR #170** — `openpyxl` is added only to the `xlsx` extra, so 8 of 9 new tests skip themselves into a green run for `.[dev]` installers.

LOW (4), one line each:

- #90 — `README.md:24` and `:391` still lead with the Windows-only command, and the two documents now disagree with no cross-reference.
- #134 — The `except OSError` refusal names the item file, not the lock; POSIX flock blocks forever while Windows retries ~10s then raises.
- #142 — The PR body's claim of "the same guard `tests/test_load_time_writes.py` uses" is wrong — that file uses `os.name == "nt"` alone, no root clause.
- #152 — PR body says all 14 new tests are chmod-based/skipped on Windows and root; 13 are — `test_keys_adopt_still_reports_the_operating_system_s_own_reason` is not

### `CITE-LOCK`

**The citation lockfile's recorded state is trusted over the disk.** pins, page_count, and kept-copy flags are read from the lockfile without checking the bytes.

1 HIGH · 5 MEDIUM · 8 LOW · PRs #57, #59, #117, #123, #137, #138, #140, #151

<a id="h-59"></a>
- **HIGH · PR #59** — `_extract_source_values` passes `label=` to `PdfReader.extract`, which lacks the kwarg — `refdes fetch` dies with uncaught TypeError on any PDF `source()` line.

- **MEDIUM · PR #117** — the pin column still lies on three other rows (`invalid`/`missing` print `hash-only`, `cache_missing` prints `kept`) while the new docs assert the columns "never contradict each other."

- **MEDIUM · PR #137** — A plain `refdes fetch` on an already-pinned record without `page_count` never counts, so `check` is permanently silent about a wrong `page:`.

- **MEDIUM · PR #137** — `page_count` is trusted with no check that it belongs to the pinned sha256 — a merge can pair one side's hash with the other's count.

- **MEDIUM · PR #138** — The picker's `SourceRefusal` is unreachable on every real `serve` request: `build` already memoized `{}` into `project._source_lock`.

- **MEDIUM · PR #151** — Hash comparison runs against pre-restore identity state, so a genuine restore is refused whenever the target links to an item whose key is currently lost

LOW (8), one line each:

- #57 — `serve/sources.py:361` unguarded `int(resolved)` on lockfile `sections` value raises uncaught ValueError instead of SourceRefusal 422.
- #117 — `kept`/`hash-only` are defined as disk facts but computed from the lockfile's `kept_copy` flag, and a pinned repo-local citation prints `ok hash-only` where "no local copy" is false.
- #123 — Report calls `.refdes/citations.yaml` "a committed file here"; it is not tracked in this repo.
- #137 — `isinstance(count, int)` is true for `bool`, so a lockfile `page_count: true` is read as a count of 1.
- #137 — A recorded `page_count: 0` folds into the same branch as a missing count, so a claimed-but-unusable count is silently skipped.
- #138 — On the skip path an invalid recorded count (e.g. `page_count: -3`) is trusted where `_apply_page` would have refused it.
- #138 — `_key_line` can report a line number for a different record than the message names; also re-parses once per bad record.
- #140 — The same "kept means the bytes are here" lie survives in `references.html.j2` (`copied`) and `refdes index`'s JSON `kept_copy: true`.

### `WRITE-CONCUR`

**Two cooperating writers are not actually excluded.** The lock in place is in-process, or does not span both files, so concurrent saves lose data.

1 HIGH · 2 MEDIUM · 4 LOW · PRs #23, #59, #120, #134, #136, #162

<a id="h-134"></a>
- **HIGH · PR #134** — A losing writer's `_undo_accept` rollback of `.refdes/citations.yaml` restores base bytes, destroying the winner's pins; project then fails `refdes check`.

- **MEDIUM · PR #23** — Image decoration pairs HTML from one preview generation with model data from the previous build — no shared lock.

- **MEDIUM · PR #120** — Fix 2 names one of two shared-staging-name sites; `_atomic_create` at `serve/edit.py:1426` derives the same name, so two `serve` processes collide on create.

LOW (4), one line each:

- #59 — `_accept_pins` reads and whole-file `os.replace`s the lockfile under only an in-process `threading.Lock`, no expected-revision guard; a concurrent CLI fetch is silently lost.
- #134 — `_accept_pins` docstring's "Called under the write lock" is now ambiguous and, read as the cross-process lock, false.
- #136 — Docs say the lock serializes saves, but `create_item` takes only the in-process lock, so New Item creations are not serialized across processes.
- #162 — `serve/edit.py`'s `_disk_write_lock` docstring understates the guarantee now that it is the shared project write lock.

### `SEAL-ORPHAN`

**A legacy seal record is misclassified and can be deleted.** Prefix parsing and orphan handling disagree about which type a seal record came from.

1 HIGH · 0 MEDIUM · 18 LOW · PRs #39, #40, #60, #81, #92, #128, #144, #146, #151, #157, #158, #166, #175

<a id="h-157"></a>
- **HIGH · PR #157** — `_orphan_is_history_backed` mis-parses any hyphenated type prefix, so `build --reseal` drops a history-backed legacy seal record and `check` calls its deletion an error

LOW (18), one line each:

- #39 — `migrate-seals` idempotency claim is unconditional, but derived event ids are only stable while a keyless sealed item still exists.
- #40 — "Hashes carried forward across stamped baselines **and** seal files" describes a path `calc-rewrite` can never take and contradicts the section.
- #60 — `_mark_sealed`'s "costs no disk read at all / cheap by construction" claim is false for append-only referrers: `is_sealed` re-reads seal YAML per board, once per row.
- #81 — A malformed `reseals:` list kills every command that reads a seal file with a bare `ValueError` traceback.
- #81 — An untracked `.refdes/.log-seal-*.tmp` can survive a hard kill, and `.gitignore` has no rule for it.
- #92 — New sentence says any build creates a seal; code requires a seal-writing build (`--no-write`/`--dry-run` build records none)
- #92 — `seal.py:376-395` — `verify()` reports nothing at any verbosity for an unsealed append-only entry, leaving the remedy prose-only where a diagnostic existed
- #128 — New prose says the board is bracketed "when the entry has one", but the label derives from the seal file name, including boards no longer declared.
- #144 — §1 N6's seal-record field list is wrong: `seal._reseal_event` writes eight fields, not six, for a keyed item.
- #146 — The new reseal loop runs before `_load_seal_data`'s own shape check, so `reseals: 5` raises `TypeError` instead of the written message.
- #151 — Guard consults baselines only, though the neighbouring guard treats seals/manifest/history as authoritative; `docs/design/keys.md` claims the hole is closed
- #157 — `build.py:1339` comment still says "until history-backed resealing lands" — this PR is that landing, so it now states the opposite of the code
- #158 — `docs/cli-reference.md` "files this project may have" table still calls `.refdes/log-seal*.yaml` locks, with no note that they are legacy-seal markers under bundled `hardware@3`
- #166 — `docs/vocabulary.md:182` user-facing `log` entry still describes only the captured case, not the uncaptured one.
- #166 — `history.py:751` `except ValueError` doesn't cover the YAML syntax error its comment describes; `ParserError` escapes instead.
- #166 — `history.py:746-750` duplicates `seal.py:587-590`'s scan and re-reads a seal file `seal.verify` loads one line later.
- #166 — `history.py:741-745` re-reads the entire event store on every build, duplicating I/O `warn_edited_after_captured` already does.
- #175 — The note is scoped to `check`/`build`, so `release` reports the seal error without naming the overlay as its cause.

### `TXN-ROLLBACK`

**A rollback cannot undo what already landed.** The undo list is populated after the handler that needs it runs.

1 HIGH · 0 MEDIUM · 4 LOW · PRs #82, #104, #163, #171

<a id="h-163"></a>
- **HIGH · PR #163** — New rollback handler calls `_rollback()` while `refresh_rewrites` is still empty, so display-half refresh writes land and "rolled back." is printed falsely.

LOW (4), one line each:

- #82 — The version skew the new unversioned live URL introduces is real and undocumented (wheel 0.5.0 says `hardware@2`, live site serves `hardware@3`).
- #104 — New early return at `edit.py:412-415` is the only post-`_accept_pins` return that skips `_undo_accept(accept)`
- #171 — A hand-written leading-slash image `src` now anchors at project root instead of resolving filesystem-absolute; change undocumented.
- #171 — `rewritten_images` can count a rewrite that its own parse guard rolled back, contradicting the "writes that landed" contract.

### `KEY-GUARD`

**The parse guard's refusal is not reported to the caller that filters on it.** A file rolled back by the guard is absent from the refused set that key minting filters on.

1 HIGH · 0 MEDIUM · 2 LOW · PRs #113, #126, #130

<a id="h-113"></a>
- **HIGH · PR #113** — the "refused write means the write did not happen" invariant covers only two of three refusal channels; the parse-guard rollback leaves an in-memory key and a composite naming a key that never reached disk.

LOW (2), one line each:

- #126 — `docs/ids.md:146` and `docs/design/keys.md:1234` restate the id-reuse guarantee without the unwritable-tree exception the code documents.
- #130 — `refdes id` writes into the duplicate-keyed file, shifting the line numbers the new error names.

### `DOC-DRIFT`

**Docs assert counts, citations, or inventories that the tree contradicts.** A doc claims a number, a file:line, or a list of files that no longer matches the tree.

0 HIGH · 20 MEDIUM · 190 LOW · PRs #8, #9, #10, #11, #12, #13, #14, #15, #16, #17, #18, #20, #21, #22, #24, #26, #27, #29, #30, #31, #32, #33, #34, #36, #38, #39, #40, #41, #46, #48, #54, #55, #56, #57, #58, #59, #61, #71, #72, #74, #75, #77, #78, #79, #81, #82, #83, #85, #86, #87, #88, #89, #90, #91, #92, #93, #98, #99, #100, #101, #102, #104, #105, #106, #107, #108, #109, #111, #112, #114, #115, #116, #118, #120, #121, #122, #123, #124, #125, #126, #127, #129, #130, #131, #132, #133, #134, #135, #136, #137, #138, #139, #142, #143, #144, #145, #146, #147, #148, #149, #150, #151, #153, #154, #155, #156, #157, #158, #159, #161, #162, #163, #164, #165, #166, #167, #168, #170, #171

- **MEDIUM · PR #12** — `schema-reference.md:328` still says `check_severity` must be scalar while this PR ships the first bundled standard using the mapping form.

- **MEDIUM · PR #40** — Quoted tolerance-refusal transcript is a hybrid of the real run's and dry run's wording, matching neither.

- **MEDIUM · PR #41** — New `key` table row states keys are "minted on first `id` allocation"; they are minted by any writing load.

- **MEDIUM · PR #82** — `cli.py:819` anchor half of the fix is unpinned — nothing ties the `#candidate-parts-…` fragment to the heading it names.

- **MEDIUM · PR #86** — The editor's free-text filter still matches title+tags only, now disagreeing with `refdes ls` and contradicting `filters.py`'s own docstring invariant.

- **MEDIUM · PR #91** — `--version` reports the installed distribution's metadata, not the executing code, so the headline "prints the version you actually have" is false under PYTHONPATH shadowing, editable installs, or `python -m` from another checkout.

- **MEDIUM · PR #93** — Page teaches the `check_severity` mapping form, then links to `schema-reference.md`/`checks.md`, which say it is illegal

- **MEDIUM · PR #106** — README's "no automated or headless test coverage for this extension" is false — `tests/test_vscode_extension.py` is automated headless pytest coverage pinning five invariants.

- **MEDIUM · PR #111** — the `items/` corpus measurement covers 2 of 8 text files (3,391 bytes / 6 items) but is reported as the whole directory; actual is 9 files / 20 items.

- **MEDIUM · PR #114** — replacement §4.1 carries a wrong item count forward — "six dogfood items" where `items/` holds 19 across 8 prose files.

- **MEDIUM · PR #126** — Remedy added to only one member of the diagnostic family; `run_checks`' bare-target branch still emits symptom-only text while the changelog promises the whole family.

- **MEDIUM · PR #134** — `_atomic_create` (edit.py:1470) still uses the fixed shared staging-file name this PR removed from `_atomic_replace`, so two first-pin saves collide.

- **MEDIUM · PR #134** — New persistent `.refdes/serve-write.lock` is written into a directory docs tell users to commit, but no docs row was added.

- **MEDIUM · PR #136** — `docs/standard-library.md:221` still says init writes a two-file `.gitignore`; init now writes four entries, so two docs pages disagree.

- **MEDIUM · PR #146** — The "unrecoverable spelling" diagnostic relies only on the Damm check character, so ~3% of hex-key corruptions pass silently with `exit 0`.

- **MEDIUM · PR #146** — `yaml_plain_scalar_is_string` does two full `yaml.load` parses per key, adding 66% to baseline load across 12–18 loads per command.

- **MEDIUM · PR #146** — `docs/design/keys.md` §1 still shows the old non-retrying `mint()` and never states the new key-format invariant.

- **MEDIUM · PR #156** — Inventory misses a Tier-A item-source-file writer — `former_ids.py` (`confirm`'s whole-file `textio.write_text`), a third line-inserting rewrite with no lock/temp+rename/parse guard

- **MEDIUM · PR #166** — New `LOG-001: edited while uncaptured` warning has no entry in `docs/troubleshooting.md`'s design-log catalogue, the page that exists to list it.

- **MEDIUM · PR #168** — `docs/troubleshooting.md:459-460` and `README.md:229-234` still quote the pre-change warning; `docs_url.py:379-380` claims word-for-word.

LOW (190), one line each:

- #8 — Cites the markdown parser (`parse.py:601-627`) for list-file `defaults:`, and `build.py:1232` for `run_checks` (actual 1234).
- #8 — "blocks are illegal in item bodies" — nothing rejects `{{...}}` in a body; blocks are merely never expanded there.
- #8 — "three of the four existing blocks" — registry holds three (`index`, `cascade`, `tree`), wording wrong.
- #8 — Cites `docs/blocks.md §Scope`, which does not exist; the claim itself is correct.
- #9 — Identity reasons (`id`/`key`/`type`) added to `edit.fields` but the table iterates `item.fields`, so they never render.
- #10 — New oversized-upload test's teardown branch asserts `seen = 413` without ever observing a status.
- #11 — Mapping validation doesn't require `status` be an enum, so a non-enum status yields "Declared choices: ." and never names the real defect.
- #12 — Oracle fixtures can only be regenerated by an out-of-repo script; nothing in `tools/`/`docs-site/` writes them and they had drifted.
- #13 — `cmd_init` unconditionally advertises the candidates layout and `refdes new component --list`, which exits 1 for `standard: none` projects.
- #13 — `docs/parts.md` justifies the layout with a `{{compare}}` block that did not exist at merge (forward reference, since landed).
- #14 — `_plan_link` emits the target as a scalar then splices it into a flow list, so a comma-bearing target fails as a proof-mismatch message.
- #15 — `against=` resolves only via display-id lookup, so a `DISPLAY-ID@key` composite bound is reported as nonexistent despite checks accepting both spellings.
- #16 — In-prog-log Status still reads "Not pushed, not PR'd" above a pass describing the PR this file ships in.
- #17 — Spec's own migration grep `^\`\`\`calc[^[:space:]]*$` cannot match the named fences it warns about; tells affected authors they're clean.
- #17 — Fence error set described four incompatible ways (§3.4, §7, §9, §10); one message specified for pinning has no wording.
- #17 — Surface list omits the second fence-line matcher `calc_rewrite.FENCE_OPEN_RE`, so YAML-list item bodies stay silently ignored.
- #17 — PR body says `thread-workbench.md` is "not on `main`"; it is on main, added by the merge's own parent `87c32e5`.
- #17 — Doc and body quote `CALC_BLOCK_RE` without the `\s*` before the closing fence that the code has.
- #18 — Date default keys on a field *named* `date`, not on type `date`; other-named date fields get nothing and fail the delta gate.
- #20 — §2 research-table row quotes `CALC_BLOCK_RE` without the `\s*` before the closing fence that `calc.py:824` actually has.
- #21 — In-prog-log still lists the focus-loss bug under "Unverified / open" as "Left alone deliberately"; this PR adds no log of its own.
- #22 — Body and in-prog-log test totals don't add up across the chain (2047 here vs PR #21's 2048).
- #24 — With `item.body_line is None`, both line numbers fall back to `source_line`, printing the same line twice.
- #26 — `if not item.calcs:` misdiagnoses an item in a calc reference cycle as "computes nothing".
- #26 — Design doc still lists an "empty state that is a paragraph rather than an error" convention the code does not implement.
- #27 — "Anything else there is a build error at the fence line" is false for `calc` fences in narrative pages, which are never parsed.
- #29 — Body attributes the dead-`defaults:` warning to `cli.py`/`scaffold.py`; it lives in `src/refdes/parse.py:590`.
- #30 — `:272-277` states the same tests.yml fact twice in consecutive sentences — seam of two PRs editing one paragraph.
- #31 — Design D1 row and the new in-prog log still claim dotted `ITEM.NAME` sites get values; code covers bare `{{name}}` only.
- #32 — §6 quotes a verbatim "no source reader for this file type" string that `reader_for` never emits.
- #32 — In-prog log records the PR as "not merged"; it merged as `9b1e133`.
- #33 — Every `browser-editor.md` citation past line 432 is exactly 10 lines stale (PR 32 inserted 10 lines at `:432`).
- #34 — New docstring claims the watcher can never "miss one it can [resolve]" — false; source-file-relative resolution is watched only if under a declared directory.
- #36 — The cross-referenced `ids.md#choosing-your-own-number` section still documents the same broken flow as working, with no caveat.
- #38 — List of commands refreshing `.refdes/schema.json` still incomplete: `history capture`, `history redact`, `history migrate-seals` also rewrite it.
- #38 — "An unknown type exits 1 with a did-you-mean suggestion" overstates a conditional message; no suggestion when `difflib` finds nothing.
- #38 — `new --list` entry described as "empty" but emits `- id:` plus a full commented field/link skeleton.
- #39 — Empty `old_title` documented as a property of the keyed path, but it is a lookup defect (`baseline.items.get(_key)` always misses).
- #40 — Enumeration of what `revise` can rename alone omits link-verb renames, which do work alone (unvalidated).
- #40 — `citation_keys:` is a fourth mapping category the reference never mentions.
- #40 — A missing mapping file crashes with a traceback and exit 1; the reference's exit-code table promises 2 for config errors and is silent.
- #40 — Two illustrative transcripts don't hold up: a dry-run header count of 6 over 3 listed lines, and an `unknown field 'label'` warning for a field the example makes required.
- #41 — Reserved-keys caveat covers only `prefix`/`board` while the PR added `workspace`, which is in the same `OVERRIDABLE` set.
- #41 — `Use --dry-run to see what would be allocated without writing` left in place though reproduced as false (a `key:` was written).
- #46 — `_dimensionless(fn, name, fix)` accepts a `fix` argument it never uses; messages hardcode the logarithm/overflow fixes.
- #46 — `PROTECTED_RE`'s `<a>…</a>` shields authored markdown link text from linkification page-wide; PR body does not call out this suppression.
- #48 — Step comment claims 3.13 is "the newest version in pyproject.toml's requires-python range"; that range is `>=3.11`, an open range — 3.13 is only the newest classifier.
- #54 — Doc cites `_source_drift()` at `citations.py:687-699`; the function is at line 700 — one stale source-line citation.
- #55 — §2.4 static-UI inventory says 15 files in `serve/static/`; the directory holds 16 (13 .js + index.html + 2 CSS).
- #55 — §3.2/§9.2 say `EDITOR_CSP` "ends with `frame-ancestors 'none'`"; it continues with `base-uri 'none'; form-action 'none'`.
- #56 — PR body and in-prog log claim gate "2427 passed, 2 skipped"; at merge commit the suite reports 2456 passed, 2 skipped.
- #57 — `page_payload` retry failure discards the assembled `cited["detail"]`, so the caller loses which cited page failed and why.
- #58 — Fix ships with no regression guard: named `test_extension_activates_on_current_project_marker` does not exist in `tests/` (verified by grep).
- #58 — PR body/in-prog log report "2456 passed, 2 skipped"; at merge commit the suite gives 2499 passed, 2 skipped.
- #59 — `stage_source_pins` filters `keep` by `_value_text(v)` truthiness, dropping and erasing an already-pinned empty-string value that `_refresh_pinned_sources` keeps via `is None`.
- #59 — `SourcePin` docstring claims unit/name must match the calc line, but `accept_plan` only checks the `(path, key)` pair.
- #61 — Marker assertions use `in` substring checks, so `refdes-project.yaml.disabled` satisfies both and a dead `findRoot` passes.
- #61 — Test hardcodes `PROJECT_MARKER = "refdes-project.yaml"` instead of tying it to `schema.CONFIG_NAME`, so a Python-side rename leaves it green.
- #71 — `_open_pdf`'s `except Exception` wraps the `yield`, so any caller error is mislabelled `pypdf could not read the PDF: <exc>`
- #72 — Header dates the verification 2026-09-27 but cites a GH run created 2026-09-28T02:58:41Z — a run cannot be observed before it exists
- #72 — Corrected `part_of` to `docs/links.md:121` but left "verb table (`docs/links.md:130-143`, fourteen rows)"; table is at `:107-123` with fifteen rows
- #72 — `backlog.md:1482` cites the non-colour token block at `style.css:29+`; line 29 is blank (comment at `:30`, `:root` at `:34`)
- #74 — `docs-audit-batch1.fixed.md:13` says "Both examples were split"; `output.md` was collapsed, not split — and this PR left it the only trace
- #74 — in-prog-log's verification stat "2 files, 2 insertions, 2 deletions" doesn't match the merged commit (1 insertion, 2 deletions)
- #75 — `standard-library.md:714,721` still tell a project to write `field_sets:`, which the overlay loader now rejects as a hard error
- #77 — in-prog-log and PR body's four self-reported acceptance-check numbers do not reproduce under independent measurement; shipped page unaffected
- #78 — `changelog.d/markdown-parser-cache.changed.md:1` uses machine-specific absolute timings, unlike the precedent it cites.
- #79 — The committed verification log cites `item.js` for the read-only panel expression that actually lives in `editor.js:349`; PR body repeats it.
- #79 — `Status: **proposed**` survives on line 1 though every §11 slice now carries a LANDED marker.
- #79 — New "(§6, §9 Q6)" cross-reference is only half anchored — §6 is "Path confinement" and never discusses sealed/imported items.
- #81 — `audit` prints the stamp-time label and never resolves it to the item's current display id.
- #81 — `docs/cli-reference.md:24` flag table is now behind the help text it mirrors.
- #82 — Changelog states the old repo-relative path was broken unconditionally, while the PR's own log says it only affected the install path, not the checkout.
- #83 — The new comment over `target_ref` at `build.py:566-570` overstates what it rules out — the stale-label state is reachable via `links._planned_target`.
- #85 — The destination Markdown file's front-matter parse errors are discarded, so a broken `defaults:` block silently yields the bare type prefix.
- #87 — The publish test's last assertion `partition("<table")[0]` cuts at the fields table, not the calc table, so it checks the wrong region and its comment overstates it.
- #87 — The log cites `.scratch/w3_smoke.py` as kept, but `.scratch/` is gitignored and the file is not in the repo — the repro pointer leads nowhere.
- #88 — `tests/test_message_prose.py:1` states a codebase-wide no-repr invariant that nothing enforces — true today only by audit.
- #88 — `test_project_settings.py:256` asserts both bracket characters, not the repr prefix `['`, a latent false failure.
- #89 — One bad `defaults:` block produces one ~300-character error per inheriting item, all at the same file:line.
- #89 — `NON_SCALAR_FIELD_TYPES` is still a hand-maintained literal rather than derived from `_FIELD_TYPE_MAP`, and the identity test pins it against another literal.
- #89 — `docs/schema-reference.md:479-483`'s example diagnostic is abridged with no ellipsis, so read verbatim it matches no possible output.
- #90 — The PR body's verification `grep -n "Scripts/python"` returns zero hits, not the two claimed — the surviving occurrences use backslashes.
- #91 — The drift guard compares `refdes.__version__` against the same metadata it derives from, so a re-hardcoded constant passes, and it silently skips in a raw checkout.
- #91 — `lifecycle.py:424-431` keeps a second hand-rolled metadata lookup with a different fallback string, missed by the PR's `__version__` grep survey.
- #92 — Cited repro `.scratch/f6_probe.py` is gitignored/absent, so the verification behind the doc change cannot be repeated
- #98 — Section-wide caveat on unevaluable checks is now nested inside the new `### Severity per status` subsection, narrowing its apparent scope
- #99 — Scratch work recorded under `/tmp/opencode/...` instead of `.scratch/`, contrary to AGENTS.md
- #100 — `amends`-twice guard runs after link resolution, so a doubly-named request with a bad target is refused with the wrong reason
- #100 — Create path writes flow-sequence `verb: [A@k]` while the patcher's brand-new-verb path writes bare scalar `verb: A@k` — two on-disk shapes for one link
- #100 — A composite whose label half names a different item resolves by key half and is accepted silently; response never returns the links written
- #101 — §3.4 says 23 `difflib.get_close_matches` call sites; live count is 21
- #101 — §4.1's quoted `"target: requirement"` is not what `schema_json.build_schema` emits (it appends subtypes, e.g. `requirement, bound`)
- #102 — §4 phase table header states one total (198 ms) while the before-column percentages use the plan's 389 ms denominator, so the column isn't comparable
- #102 — One row of §5's "% of build wall" column uses the uninstrumented 1592.6 ms denominator instead of the section's stated 1685 ms
- #102 — §5's write-call attribution claims to be "exact" but 1609 + 197266 leaves 1614 calls unaccounted, and 197,266 is one off the profile's count
- #102 — Plan citation attributes step 4's wording to step 3
- #104 — `_has_gate_errors` is a hand-copy of `_errors`' filter rather than derived from it, with silent asymmetric drift
- #105 — New intro says soft rows "stay **warnings** at `check` and never fail it", but the first soft row is `info` and hidden unless `-v`
- #105 — The same bare-flag phrasing that was fixed in `markdown.md` still stands in `output.md` and `math.md`, keeping the ambiguity alive
- #107 — the eight release gate rule names are a static literal in help while the authoritative list is `lifecycle.RULE_NAMES`, so renames leave `--help` stale.
- #108 — README's "automated coverage … static rather than live" mis-describes the contract suite it cites two sentences later as driving a real `refdes serve` over real sockets.
- #109 — `docs/design/standard-library.md:1768` still shows the relative `"./.refdes/schema.json"` form under "init writes this file as part of its scaffold".
- #111 — §6 Q7 says `docs/index.md` has "one `design` hit"; it has two case-sensitive hits (only the no-`design/`-path claim is true).
- #112 — the table omits `keys restore` → 1, a case this same PR's test and changelog both name.
- #112 — the changelog says `ls --board` is "called out in the same table"; it is prose below the table, not a row.
- #114 — the restated `in-prog-logs/` figure ("32 after filtering") is not reproducible from this tree; the corpus has moved to 182 files / 149 raw `?`.
- #114 — "Resolve the item from the current document using the existing index/source mapping" overstates what exists; the mapping is item→file, one-to-many, and import pseudo-paths.
- #114 — `cli.py` citations are ~80 lines stale (`cmd_ls` is at `:504`, not the cited `:441-447`) in the two paragraphs this PR edited.
- #115 — the new clause states as fact "written into your file by refdes on a load, not typed by hand", but nothing records provenance and a hand-written composite reaches the same sentence.
- #115 — `docs/troubleshooting.md` hardens the same claim into an instruction, closing off the one branch the code cannot rule out.
- #115 — `docs/multi-board.md`'s quoted diagnostic is not the real output shape — prettified six-line wrap instead of the shipped single-line formatter.
- #116 — the constructor's failure path leaks the listening socket when the token file is refused (`except BaseException` never calls `httpd.server_close()`).
- #116 — the PR body and in-progress log understate the diff (say six and three tests; the diff adds 8 and 10, omitting the no-`os.fchmod` test).
- #116 — the two design docs that forbid token persistence are left saying it is forbidden, with no pointer to the shipped exception.
- #118 — the repro harness the log tells the next person to run (`.scratch/scale/gen.py`, `run.py`, `verify.py`) was never committed, leaving the timings unreproducible.
- #118 — the log header still reads `Status: in progress` while the body reads `Status: complete`.
- #120 — Evidence for both data-loss bugs (F1, F2) is not reproducible from the repository; harness lives in gitignored `.scratch/`.
- #121 — `changelog.d/diagnostics-docs-url.fixed.md:3` says "six other messages" then enumerates eight.
- #121 — Stale line citations for the one literal left alone — cited `cli.py:796`/`:797`, actually `:825-830` (`:829`).
- #122 — Report quotes `docs/troubleshooting.md`'s remedy text inaccurately inside quotation marks.
- #122 — Severity line calling F3.2 cosmetic understates it: retired id resolves in prose but `refdes ls` answers "no items match" with exit 0.
- #122 — None of the four findings is reproducible from the repository; all scenarios run through gitignored scratch.
- #123 — Report claims two diagnostics print repo-relative `docs/*.md` paths; they already print published URLs at this commit.
- #123 — "All twelve writable-load commands announce" undercounts by two — omits `history redact` and `history migrate-seals`.
- #123 — "All eighteen invocations it names" does not match the cited `docs/cli-reference.md` table, which names 16.
- #124 — Log and PR body cite `build.py:2276` and `:2826`; the changed expression is at `:2280` and the page-body call site at `:2831`.
- #125 — The added sentence at `:135-136` is wrong in both halves — the notice is about writes not keys, and it appears at §2 *and* §5.
- #125 — `:74-77` understates what `init` lands on disk for `.gitignore` (five-line block, conditional append).
- #127 — SIGTERM guarantee starts only after the launch file is written; the pre-`with` span (stdout flush, browser spawn) still exits `-15` with the credential on disk.
- #129 — `revise.py:183` non-mapping refusal still names four sections, outside the `ACCEPTED_SECTIONS` single-source-of-truth the PR established.
- #129 — `docs/checks.md:269` still gives the old cause for `check against 'BND-X', which does not exist`, less complete than the shipped message.
- #130 — `_duplicate_keys`' docstring claims an explicit `? key` node is skipped; it is not — such repeats are reported.
- #130 — "Self-healing once the `- ` is restored" overstates: the graph self-heals, the stale display half never refreshes, and nothing reports it.
- #131 — Log credits refdes with setting `Accept-Encoding: identity` as a deliberate product decision; it is added by CPython, not refdes.
- #132 — `refdes revise` answers a malformed mapping file (type named at the wrong depth) with an `AttributeError` traceback.
- #132 — `cmd_build`'s new `except OSError` blames the output directory for any `OSError` raised anywhere inside the render.
- #133 — `init --no-write`'s refusal message names only two of the three files `init` now writes (omits `.gitignore`).
- #133 — New doc sentence states `.gitignore` covers `.vscode/settings.json` unconditionally, but init writes no entry when a settings file already existed.
- #135 — Fixture table says `ds-manynums.pdf` has 182 numeric tokens "to cross the candidate caps", but 182 cannot cross the 200-candidate cap.
- #135 — Stale cross-reference "That limitation is recorded in §6" — the limitation is actually in §10 "What I could not test, and why".
- #136 — `docs/standard-library.md:299` wording is subtly wrong for a new project — a pre-existing project following only it still gets the lock line.
- #136 — `test_init_explains_the_serve_write_lock_it_ignores` asserts only three substrings, not attachment to its own pattern nor the "next save makes it again" clause.
- #137 — Extension sniffing on `os.path.splitext(canon)` misses a remote PDF URL carrying a query string, so the page check silently never runs.
- #137 — Docs describe one fetch as recording the count; neither mentions that an already-pinned path is skipped or that `--update` re-establishes it.
- #138 — `_record_problem` validates only known keys, so a mistyped `page_cout`/`sections_sha26` is silently sound and the check it guards stops running.
- #138 — `cmd_audit`'s project-wide filter uses `Diagnostic.__eq__`, so two distinct-but-identical errors collapse as "already printed".
- #138 — The "fourth refusal" paragraph sits under one that says "three", so a reader checking `case $?` meets "three" first.
- #139 — `docs/cli-reference.md` says destination refusals are uniformly path-first, but the stored-hash rewrite row is not.
- #142 — The relaxed `startswith` assertion no longer proves any OS reason is present after the prefix.
- #143 — The empty-title guard does not cover `want`, so a whitespace-only `section:` makes every non-blank outline title tier 1.
- #144 — F2 cites `docs/markdown.md:402-404` for the refused `page:` shapes; they are at `:411-419`.
- #145 — `_page_remedy`'s no-digits branch fires on a boolean `page:`, so a YAML bool gets advice about printed page numbers.
- #146 — Four new `StorageKeyError` messages have no `troubleshooting.md` entry and no docs URL, unlike every other key diagnostic.
- #146 — Retagging is shape-only with no field gate on mapping keys, so an unrelated 11-character key is silently retyped to str.
- #147 — `docs/cli-reference.md:713` still says `state` is "what verification found", unchanged, though the changelog says this PR fixed it.
- #147 — The stated reason for excluding `check --refresh` is wrong: it downloads the same bytes unbounded, so size is knowable there.
- #148 — Help text/docstring state the gate as "only on a project that declares `workspaces:`", but `ws_w == 0` drops the column even when a registry exists
- #149 — `check --refresh --board X` exits 1 on a citation cited only by an item outside board X; unattributable diagnostics survive the report filter
- #150 — Changelog says the built item page lists former ids "under the title" but the template inserts the paragraph before `<p class="item-title">`
- #151 — When the recorded hash can't be reconstructed (bad/newer `hash_format`) the decisive signal is dropped silently — user gets no note; a future-format baseline becomes a title-only guard
- #153 — `yaml_safe_load_checked` retry branch discards duplicate records unconditionally, relying on an unenforced assumption the pure-Python parse always raises
- #153 — `configcheck.py:167` docstring says the check is "Called from the two places a config file is read"; there are four
- #153 — `schema.py` comment claims the check runs "before the legacy-config check"; the first legacy check runs ahead of it
- #153 — The "Also:" clause double-`so`s on the identical-values case, producing a garbled message
- #153 — A repeat nested in a config block names no block path — `context` is always empty on the config path
- #153 — Changelog and troubleshooting page say the config message is "the item-file one verbatim" / "unchanged" though the remedy sentence deliberately differs
- #154 — Range is `[cursor - typed.length, cursor)`, so completing with the cursor inside a typed id leaves the tail behind, corrupting the id
- #155 — Docstring attributes this PR's ~37%/1600-item figure to PR #78's write-up, which measured a 303-item corpus and reported −59%
- #155 — `.scratch/mkperfproj.py` (corpus, bench harness, byte-identity gate) is referenced from a committed docstring and is not in the repository, so the headline verification isn't reproducible
- #156 — `scaffold.py:396` is cited twice as a "scratch" writer and is a blank line — the only citation resolving to no code
- #156 — `serve/server.py:393-427` is cited for a refusal check that lives 14 lines above the range (`379-392`)
- #156 — `cli.py:785-794` is cited as where `fetch` writes the lockfile and contains no write
- #157 — New `audit` section folds a `HistoryKeyError` corruption into a "could not be read" bucket that `build`/`check` deliberately keep separate as `project.error`
- #158 — `README.md:232` example's line number (`log.yaml:47`) is stale in the merged tree; a real run emits `:48`
- #159 — `keys.py:249` citation does not resolve (blank line; `def` at 250, `project.error(` at 258) — every other citation checked is exact
- #161 — An option mapping with a typo'd key still passes `check` green and renders `(unnamed)`
- #162 — Lock key is `normcase(abspath(root))`, not `realpath`, so two spellings of one project get separate locks and don't exclude each other.
- #163 — PR body's suite figures (3282/3280) don't match the merge commit (3293 passed, 2 skipped).
- #163 — `on_error=None` is the only default, so the two hooks differ by truthiness and a fourth caller can pick a third behaviour unnoticed.
- #164 — `docs/design/threads.md:673` cross-reference points at §4 where the statement it supersedes lives in §4.7.
- #165 — `serve/edit.py:619` docstring claims three accepted spellings while `_find_item` now accepts four (adds a retired id).
- #165 — `in-prog-logs/perf-editor-save-single-build.md:105` names `keys.report_deleted_keys`, which this PR deleted.
- #167 — `docs/design/living-notes-plan.md:59,70` still describe the old event schema and `uuid5` derivation, omitting `fingerprint`.
- #167 — `append_event`'s both-fields refusal exists only on the write path; `load_events` silently reads a file carrying both.
- #168 — The unknown-key diagnostic reports `item.source_line` (front matter), landing ~7 lines above the offending key.
- #168 — `tests/test_history_edited.py:242-268` leaves a stray double blank line and silently deletes the `# --- read-only-ness` section banner.
- #170 — A sheet-qualified key never restricts which sheet the cell comes from; a `Sheet1!`-scoped name resolves `Sheet2!$B$2` with no diagnostic.
- #170 — `docs/design/backlog.md:873-874` keeps two stale line citations (`sources.py:230`, `:465` are now 232 and 472).
- #171 — Writable loads now rewrite files outside the project root (e.g. `site.pages: ../docs`), with no containment check or documentation.

### `TEST-GAP`

**A test cannot fail, or the behaviour it should pin is untested.** Vacuous assertions, dead fixtures, and unpinned guarantees.

0 HIGH · 11 MEDIUM · 18 LOW · PRs #21, #22, #31, #46, #86, #91, #94, #95, #112, #115, #125, #126, #127, #140, #149, #154, #155, #157, #158, #161, #163, #165, #167, #175

- **MEDIUM · PR #21** — Changelog's blanket "no longer drops focus and the caret" is false for the link picker's filter input (no `data-edit-key`, rebuilt each render).

- **MEDIUM · PR #21** — New focus/caret logic asserted only by substring greps over source; a real regression passes while a rename fails the suite.

- **MEDIUM · PR #22** — The "Coda" net-effect check is vacuous — `moved` compares two identical snapshots and uses `<=` where steps use `==`.

- **MEDIUM · PR #112** — the new paragraph calls `ls --board` "the one command" reporting `no items match` and exiting 0; five `ls` filters behave that way, and the file already says so.

- **MEDIUM · PR #112** — the changelog/body claim `tests/test_exit_codes.py` "pins every code in that table" is false for 4 of 16 entries (`revise`, `release`, `check --workspace`, `build --reseal`).

- **MEDIUM · PR #155** — `"<s>" not in html` is dead code — the fixture never emits `~~…~~`, and the docstring's strikethrough claim is false

- **MEDIUM · PR #157** — No test uses a hyphenated prefix (`LOG`, `ENT`, `NTE` only), so the HIGH finding is invisible to the new 24-test suite

- **MEDIUM · PR #163** — New test passes only because its fixture has one read-only-reference file; a second writable referencing file fails its "rolled back" assertion.

- **MEDIUM · PR #165** — Pre-existing hand-deleted-key test still asserts the load-time WARNING this PR deleted, so it now passes on two unrelated warnings.

- **MEDIUM · PR #167** — Second node spawn in `test_vscode_extension.py:438-440` still capped at `timeout=10`, so the PR's "only node spawn in the suite" premise is false.

- **MEDIUM · PR #167** — `history.py:481-485` read-side discriminator is load-bearing (two redactions of one target) and completely untested.

LOW (18), one line each:

- #22 — The fixture declares an `amends` link type no step ever posts, leaving that inverse untested.
- #31 — The `<pre>` badge-suppression guard is unreachable — markdown-it always appends a trailing newline to fenced code.
- #46 — New try/except around `format_value`/`format_bounds` has no test and is nearly unreachable.
- #86 — Nothing in the suite or user docs would notice that divergence — the parity rule is documentation-only, and the editor's `'title or tags'` placeholder is unpinned.
- #91 — The module-level `0.0.0+unknown` fallback branch is untested — deleting it leaves the suite green while `import refdes` raises in a raw checkout.
- #94 — The `lead` terminator guard the log describes is covered by no test — deleting it still yields 55 passed
- #95 — `expanded_checks` and `expanded_calc_refs` terms of the tally have no test; removing them leaves the suite fully green
- #115 — two of the three call sites printing the new clause (calc references, `checks: against:`) have no committed test; the in-prog-log cites stale pre-change line numbers.
- #125 — No test added although `tests/test_docs_examples.py` provides the pattern; second drift of these blocks (first was PR 123's N3).
- #126 — Nothing pins the docs the new message points at — no test references `docs_url`/`DOCS_URL`; the `## Links` anchor can die silently.
- #127 — The two branches making the handler safe (second-SIGTERM self-kill, registration-failure fallback) are untested; the double-signal probe stayed in `.scratch/`.
- #140 — `hash_mismatch kept` is newly documented as deliberate but no test pins it, leaving the one non-`ok` state that still honestly says `kept` unprotected.
- #149 — Summary message's plural/number agreement is an inline f-string conditional with no test exercising the `n >= 2` branch
- #154 — Behavioral harness always sets `position.character = before.length`, so the mid-word case is untested, and it asserts covered text only, never resulting document text
- #158 — The one genuinely stricter effect of the flip (retired calc unit spelling becomes a build error) has no test; dropping `build.py:1332`'s branch would still pass everything
- #161 — With `--keep-going` the bad option is dropped from the panel with no trace there, and nothing pins it
- #175 — The "overlay only restates the standard" guard at `standards.py:149-150` has no test; mutating it out changes nothing.
- #175 — The `types.<name>: null` `isinstance` guard at `standards.py:141-142` is untested dead weight, unreachable in a loading project.

### `EDITOR-API`

**Preview and edit endpoints disagree about the same question.** Two surfaces answer differently about ids, destinations, dates, or paths.

0 HIGH · 9 MEDIUM · 9 LOW · PRs #9, #14, #18, #19, #31, #67, #71, #85, #111, #151

- **MEDIUM · PR #9** — 409 retry re-posts the whole original `ops` array, bypassing optimistic concurrency for already-applied ops.

- **MEDIUM · PR #9** — `postAll` persists draft revision before dropping the applied op and never persists the removal; sessionStorage keeps stale ops.

- **MEDIUM · PR #9** — Edit service rebuilds config as `refdes-project.yaml`, so a project started with `-c <other>` can never save from the UI.

- **MEDIUM · PR #14** — Undoing a pending link add converts it into a pending remove; save then refuses and the bogus op persists in the draft.

- **MEDIUM · PR #14** — `_plan_key_line_removal` silently destroys comments on inner lines of a multi-line flow list when the last target leaves.

- **MEDIUM · PR #14** — `candidatesFor` yields no candidates when `target_types` is empty (e.g. `decision.blocked_by`), though the server treats empty as unrestricted.

- **MEDIUM · PR #18** — `create_item` reads destination bytes then `os.replace`s with no revision check, silently discarding a concurrent external write.

- **MEDIUM · PR #18** — Workspace half of the destination contract is unreachable — no workspace control in the form, preview/suggest ignore workspace.

- **MEDIUM · PR #85** — The editor-injected `date` value defeats the fix's own `inherited` skip predicate, so `date:` is written over the file's `defaults:` date.

LOW (9), one line each:

- #18 — Preview and create endpoints disagree on empty-string id: preview auto-plans, POST refuses it as not shaped like a display id.
- #18 — `refreshPreview` has no in-flight guard, so out-of-order fetches can show a superseded "would be" id.
- #19 — Launch token now injected into every preview HTML response including author-supplied assets — a live credential in project-controlled documents.
- #31 — `_preview` reads page bytes and `state.snapshot.project` from different generations; positional decoration makes this a wrong attribution.
- #67 — `pdf_pick` decided by query *presence* in api.py vs *non-emptiness* in `propose_payload`; `?page=` present-but-empty yields 400 key is required, contradicting new docstring
- #71 — `serve/edit.py` keys the session digest by path, so two PDF picks of one file keep only the last digest; the first pick's byte guard is dropped
- #85 — `preview_creation` discards `_resolve_destination`'s refusal reason, previewing a wrong-series id with `reason: None`.
- #111 — `_item_view` cited at `serve/api.py:227`; the `def` is at `:228`.
- #151 — Title signal can disagree purely from a display-id rename, because `item.title` falls back to `self.id`

### `REPORT-DRIFT`

**A PR body, changelog, or in-prog log states figures that do not reproduce.** The write-up's own verification numbers disagree with the merge commit.

0 HIGH · 5 MEDIUM · 32 LOW · PRs #8, #9, #10, #27, #28, #29, #30, #42, #72, #73, #76, #78, #80, #83, #95, #96, #97, #111, #112, #113, #115, #126, #135, #139, #141, #143, #144, #151, #154, #162

- **MEDIUM · PR #29** — PR body's "2112 passed" does not reproduce: test hard-codes U+00B5 while pint 0.26.1 emits U+03BC; suite is red at this commit.

- **MEDIUM · PR #30** — `:1080-1081` still claims the repo has no test CI — one of three occurrences left, contradicting the rewritten paragraph.

- **MEDIUM · PR #30** — `:1240-1242` says `.github/workflows/` "holds only `docs.yml`"; `tests.yml` is present (Pages half UNVERIFIED).

- **MEDIUM · PR #30** — Suite is red at this commit while the recorded gate claims `pytest -q -x` passing — micro-sign vs pint 0.26.1.

- **MEDIUM · PR #80** — The gate's output has no home in the tracked backlog, so nothing is obliged to fix the three confirmed HIGH defects it found.

LOW (32), one line each:

- #8 — PR body claims "Full suite: 1885 passed"; merge commit is 1921 passed + 1 skipped — does not reproduce.
- #9 — PR body counts wrong: "22"/"10" tests (actual 26/11), "twelve refusing" vs 7, "1922 passed" is the collected count. (4 sub-claims in this block.)
- #10 — Body's verification figures describe the pre-merge base; the skip is never mentioned; AGENTS.md's "~99 findings" is 193 under CI ruff.
- #27 — "same shape as citation ids and figure ids" is wrong — citation ids allow uppercase/no cap, figure ids are unchecked.
- #28 — Body claims fence-order vs sorted ordering "is documented with each surface's real output"; `links.md` documents neither.
- #42 — Changelog says `add-preset`/`remove-preset` "no longer append CRLF"; neither appends — they do an in-place span replacement and whole-file write.
- #72 — Changelog fragment claims "Nine `Status:` lines" but the diff rewrites three `**Status:` lines plus six prose claims
- #73 — PR body's "pre-existing 81-char line at `:284`" does not reproduce — 79 chars at merge, 73 in `HEAD~1`; intended line UNVERIFIED
- #76 — PR body says the `Item.links`/`Item.resolved_links` warning and its `model.py` cross-reference are "untouched"; the diff reflows those two lines
- #78 — PR body's reported full-suite count (2548 passed) does not reproduce at the merge commit (2625 passed).
- #80 — One code citation in BUG 3 is off by three lines — report says `seal.py:323`, message is built at `:325-326`.
- #83 — Changelog fragment claims "Three user-facing messages" but gives exactly two (three reprs in two messages).
- #83 — PR body's stated test run (`2611 passed`, `test_schema_json.py` ignored) does not reproduce in the review environment (`2644 passed`, 2644 environment has jsonschema).
- #95 — PR body and work log both report `2719 passed, 2 skipped`; actual at merge commit is 2723
- #96 — PR body claims `2722 passed, 2 skipped` with baseline 2713; actual is 2732
- #97 — Work log's reproduction prose says two `key:` lines minted; the fixture mints three
- #97 — Read-only tests' `rglob("*.md")` byte-identity snapshot cannot see `.yaml` items or `.refdes/` writes, yet docstring claims "byte-identical"
- #111 — every `base.yaml` line citation in §4.4 (and §10's precedent table) is off by one, a consistent +1 offset.
- #111 — the `difflib` survey claims "only for did-you-mean and title similarity", missing `difflib.unified_diff` in `serve/edit.py`.
- #112 — PR body's suite count (2781 passed) does not match the merge commit (2821 passed).
- #113 — PR body's suite count (2793 passed) does not match the merge commit (2851 passed).
- #115 — the changelog claims `tests/test_keys_restore.py` "reproduces the whole two-project scenario through the CLI"; it hand-writes the upstream artifact as JSON.
- #126 — PR body's "After" blocks are stale against the merged diff — shipped messages dropped the re-mint clause, audit parenthetical, and any `revise` mention.
- #135 — Fixture count off by one: table has 18 rows but 19 distinct filenames (`ds-dense.pdf` and `ds-manynums.pdf` share one).
- #139 — PR body's site-survey line numbers are off by one for `cli.py` (526 vs 525).
- #141 — The in-prog-log's ruff baseline count is off by two, missing both `B905` findings.
- #143 — The test table has 14 cases, not 15 (body and log both say 15), and the body's full-suite count does not reproduce at the merge commit.
- #144 — The scope statement is a stale snapshot: the merge adds PRs 141/142/143, so the delta is 21 commits, not the claimed 17.
- #151 — PR body claims "Six new tests"; the diff adds five test functions
- #154 — Changelog and test docstring overstate the mechanism for the second symptom (VS Code filtering); the stronger causal claim is unverifiable
- #154 — `in-prog-logs/vscode-id-completion-range.txt` was committed still saying the suite run was pending, with an unedited self-correction and a gitignored probe citation
- #162 — PR body's suite counts (3283/3280) don't match the merge commit (3291 passed, 2 skipped).

### `SCHEMA-VALID`

**Validation accepts a shape the rest of the system cannot handle.** A validator passes input that a later stage indexes, renders, or iterates over.

0 HIGH · 5 MEDIUM · 12 LOW · PRs #10, #11, #18, #42, #71, #79, #80, #84, #89, #96, #114, #122, #129, #133, #144, #155

- **MEDIUM · PR #71** — `accept_supported` derived only from `authorize_source_path`, so Accept is enabled for an all-numeric row whose identity is the empty tuple → `ambiguous quoted row`

- **MEDIUM · PR #84** — `keys restore` was added to the docs' `--no-write` table but not to the flag's own help string, and the guard test compares against a duplicated set literal.

- **MEDIUM · PR #84** — `run_checks` gates the shared unknown-key diagnostic on `"@" in target_id` only, so a bare key in `checks: against:` still gets the pre-PR message.

- **MEDIUM · PR #89** — The scalar-for-list check does not cover a list-typed field's declared `default:`, so one schema line poisons every item with no diagnostic and exit 0.

- **MEDIUM · PR #96** — Confident-match rule fires on unrelated short words (`datasheet:`→`date`, `order:`→`owner`, `description:`→`citations`), and following the prescribed fix silently misfiles the value

LOW (12), one line each:

- #10 — Deterministic 413 probe parses one `sock.recv(1024)`; a short read raises ValueError/IndexError.
- #11 — `schema-reference.md:319,328` and `checks.md` still describe `check_severity` as scalar-only, contradicting the mapping documented in this same PR.
- #18 — A legal unindented `items:` block sequence is refused as "not the last block in the file" though nothing follows.
- #42 — Byte-for-byte fidelity contract holds only for `equal` lines; a `delete` opcode on a repeated line silently drops its terminator, falsifying the absolute docstring.
- #79 — New status paragraph says the panel shipped while the sentence above still says "This document still changes no authoring behaviour" — self-contradicting.
- #80 — L1's "no published docs URL anywhere in the repo" is contradicted by `pyproject.toml:62`'s `[project.urls] Documentation`.
- #114 — the marker-scope rule reads as a corpus rule and then contradicts itself (search the current item's body only, yet exclude the current item).
- #122 — §4b heading contradicts the finding it introduces — it says "nothing re-attaches" for a case where all four bare references re-attached silently.
- #129 — The whitelist in shared `mapping_from_dict` also gates bundled `migration.yaml` files, aborting an `apply_standard_upgrade` chain mid-way with `configuration error`/exit 2.
- #133 — `scaffold.py:198` `_joined_blocks` indexes `entries[0]` with no guard; an empty list raises `IndexError` out of `refdes init`.
- #144 — §0 and §1 N2 quote the long clause string as byte-identical, contradicting the report's own evidence and docs.
- #155 — Pending changelog fragment's absolutes ("~320 ms to ~132 ms") are contradicted by this PR's own re-measurement (551.7 → 343.3 ms) and the PR leaves it unchanged

### `DIAG-TRACE`

**A diagnostic promises no traceback and delivers one.** The stated contract is 'a clean refusal'; an exception escapes instead.

0 HIGH · 5 MEDIUM · 3 LOW · PRs #67, #109, #132, #139, #141

- **MEDIUM · PR #67** — `int()` on unbounded-length query `page`/`row`/`token` raises ValueError, killing the handler thread — client gets RemoteDisconnected, no 422

- **MEDIUM · PR #132** — `refdes revise` still prints a raw `PermissionError` traceback when the item files — the write it exists for — are unwritable.

- **MEDIUM · PR #132** — `refdes id` still prints a raw `PermissionError` traceback, and is not in the PR's "Deliberately left alone" list.

- **MEDIUM · PR #139** — The changelog fragment puts `index` on the summary-only side, contradicting `cli.py:582` and the same PR's own docs and body.

- **MEDIUM · PR #139** — The changelog fragment still ships the "never printed twice" claim the PR body says it corrected, and `stub-tests` prints both shapes.

LOW (3), one line each:

- #109 — unguarded `.gitignore` read runs after `init` wrote files; a non-UTF-8/unreadable file raises out of `init`, leaving a traceback and a half-created project where the command previously exited 0.
- #139 — `stub-tests` raises a raw `PermissionError` on a read-only tree, contradicting the `keys.md` no-traceback invariant two paragraphs below.
- #141 — The declined repo-wide grep confirms ~20 more `except OSError`-composing sites; `pages.py:59` reaches `check`/`build` stdout with an absolute path.

### `CALC-ANCHOR`

**Calc-block anchors and fragments are specified or emitted inconsistently.** Named-block syntax, #calc: fragments, and the {{calcblock}} surface drift apart.

0 HIGH · 3 MEDIUM · 19 LOW · PRs #12, #15, #17, #25, #27, #28, #31, #41, #73, #93, #98, #143, #144, #154, #170

- **MEDIUM · PR #28** — `{{calcblock}}` matches rows, not fences, so a named fence with zero rows exists for the link surface and not the directive — error message denies a real block.

- **MEDIUM · PR #31** — The parallel walk consumes a reference on any text match, so an author's own `<code>` span or a skipped-unit ref steals the attribution.

- **MEDIUM · PR #143** — Tiers 1 and 2 bound only the outline title, not the needle's length, so a 2-char outline entry outranks a 0.974 near-exact match.

LOW (19), one line each:

- #12 — Changelog files a gate-weakening change under `.added` rather than `.changed`/`.breaking`; fragment lacks a trailing newline.
- #15 — Comment promises `calc:` column validation on empty selections, but `if rows and not any(...)` short-circuits so nothing is reported.
- #17 — §3.6 cites §5.3 for `{{calcblock}}`; it is §5.4 — and the two sections carry opposite failure rules.
- #25 — Fragment group allows at most one colon, so `[[ID#calc:]]` and `[[ID#calc:a:b]]` render as mangled linkified hybrids with no diagnostic.
- #25 — The "has no calc blocks … this item computes nothing" message also fires for imported items, which have no `body` here.
- #25 — `docs/links.md` still describes undeclared fragments as one warning; code now has four message shapes.
- #27 — The "Not a key" bullet omits that adding/renaming a fence name moves the owner's own `content_hash` (and invalidates history).
- #27 — `docs/links.md`/`docs/blocks.md` gained no `#calc:`/`{{calcblock}}` section, so the fragment grammar is half-documented.
- #28 — The failure-mode list omits `{id} does not exist. Did you mean …?` and the rowless-named-block case.
- #28 — "re-renders the same table — same anchor, caption, rows" is stated with no caveat; two directives emit duplicate anchors.
- #28 — New changelog fragment ends without a trailing newline (same as PR 27's).
- #31 — Changelog fragment promises "an author's own code spans are left untouched", a guarantee the walk does not make.
- #41 — The identical dead `#blocked-by-and-the-cascade-report` anchor survives in three other files; the "61 links, 0 broken" check was page-scoped only.
- #73 — Changelog fragment asserts "all 135 inline code spans … are byte-identical" but the rewrite changed one span's text
- #93 — Changelog fragment's `checks.md#...` doc link will be dead once folded into `CHANGELOG.md` verbatim (missing `docs/` prefix)
- #98 — Changelog fragment's summary says "the two places that claimed it did not exist are corrected"; only one page made a false claim
- #144 — §8 item 4 says "three breaking fragments in `[Unreleased]`" then names ten.
- #154 — Test extraction is anchored to literal source text, so renaming `typed` or removing the blank line causes a false failure
- #170 — No `changelog.d/` fragment for a new user-facing capability, so XLSX sources won't appear in release notes.

### `DIAG-WORD`

**The same condition is worded differently at each site.** One situation, several diagnostic strings, so a user cannot learn the pattern or grep for it.

0 HIGH · 3 MEDIUM · 5 LOW · PRs #60, #130, #141, #150, #152

- **MEDIUM · PR #130** — A top-level repeat in a list file is mislabeled as being in `defaults:` whenever `defaults:` is an inline flow mapping on line 1.

- **MEDIUM · PR #141** — `_local_read_failure` keys on `FileNotFoundError`, so a directory at the cited path makes `check` and `fetch` word it differently.

- **MEDIUM · PR #141** — `stage_source_pins` (citations.py:1839) has the same condition in a third wording, "is not on disk", and its errors return to the browser.

LOW (5), one line each:

- #60 — The three `kind="sealed"` refusals put three different key shapes into `details` (`{item,source_file,sealed}` / `+srcs` / `src,resolves_to,why`), so clients can't read one shape.
- #130 — A repeat nested one level inside a `defaults:` block loses the defaults context entirely — no owner, no item id.
- #130 — `refdes id` prints every load error twice when it has pending items, so the new duplicate-key error appears twice (pre-existing).
- #150 — `_print_reuse_note` uses one wording for both collision shapes, so a self-referential `former_ids:` reads as though two items were involved
- #152 — Every new handler hard-codes `(read-only tree?)` via `model.destination_refusal`, making that claim for ENOSPC/EIO/ENAMETOOLONG too — contradicting the PR's own two-exceptions docs rationale

### `WRITE-ATOMIC`

**A write can be half-applied while reporting a clean refusal.** A non-atomic or partially-ordered write leaves a truncated or inconsistent file behind.

0 HIGH · 3 MEDIUM · 4 LOW · PRs #32, #37, #93, #152, #154

- **MEDIUM · PR #37** — Mixed line endings cause every line in the file to be rewritten; this PR flipped which style wins (first CRLF anywhere wins).

- **MEDIUM · PR #152** — New `except OSError` claims "nothing in this file was touched", but non-atomic truncate-on-open `write_text` leaves item files empty/half-written on ENOSPC/EDQUOT/EIO while reporting a clean refusal

- **MEDIUM · PR #152** — Scaffold's config-write refusal prints "Nothing changed" while a partial write can leave a truncated `refdes-project.yaml`; the `.scratch` refusal has the same wording problem

LOW (4), one line each:

- #32 — §6's 1 MiB/5000-row cap is specified contradictorily (refuse vs truncate-and-flag).
- #37 — `splitlines()` breaks on exotic separators (\x0c, \u2028, …) silently rewriting prose, and a trailing newline is appended to files that lacked one — both falsify the changelog.
- #93 — Work log has a truncated anchor `checks.md#candidates-vs-decision` (missing `s`)
- #154 — `_provide_completion_items_body` counts braces without skipping strings/comments/regex and can IndexError past EOF; a future `}` in a string would silently truncate the extracted region

### `PERF`

**A stated cost or performance claim is wrong or overstated.** Measured numbers, attribution, or complexity claims that do not hold.

0 HIGH · 3 MEDIUM · 3 LOW · PRs #34, #78, #102, #147, #162, #171

- **MEDIUM · PR #34** — The changelog/design cost story is wrong: a differing stat costs three full sha256 passes over every asset, synchronously under the lock on every save and create.

- **MEDIUM · PR #102** — Every number is unreproducible from the repo; the cited baseline `refdes-optimization-plan.txt` is untracked/gitignored and §14's inventory doesn't match the shared scratch

- **MEDIUM · PR #171** — Every page diagnostic is reported twice on a writable load: `freeze_images` calls `load_pages`, then `build()` calls it again.

LOW (3), one line each:

- #78 — Shipped comment attributes ~45% of model-build time to a measurement the PR's own body and log put at ~59%.
- #147 — `_size_label` rounds to one decimal, so the warning reads "fetched 100.0 MB, over the 100.0 MB" at the threshold.
- #162 — `_THREAD_LOCKS` never shrinks, and the read-only-root branch `os.walk`s the whole tree (`.git`, `_site`, `node_modules`) on every command.

### `RENDER-ANCHOR`

**Rendered output contains duplicate or misplaced anchors.** ids are only unique per item, so a multi-item page emits duplicate DOM ids.

0 HIGH · 3 MEDIUM · 0 LOW · PRs #24, #26

- **MEDIUM · PR #24** — `id="calc-<name>"` emitted per block but names are unique only per item, so `document.html` renders duplicate DOM ids.

- **MEDIUM · PR #26** — `block=""` is accepted and renders the item's unnamed calc block, though the spec says block must be a named existing block.

- **MEDIUM · PR #26** — Two directives naming blocks of the same name on one page emit two identical `id="calc-<name>"` anchors.

### `IMAGE-ASSET`

**Image and asset paths resolve or freeze more than intended.** Resolution order, containment, and the freeze step disagree about what is in scope.

0 HIGH · 2 MEDIUM · 8 LOW · PRs #23, #34, #35, #53, #171

- **MEDIUM · PR #35** — `sorted()` over mixed `(str, digest)`/`(str, None)` pairs raises `TypeError`, killing the build before the render pass reports the image error.

- **MEDIUM · PR #35** — Hash pass reads src off the markdown-it token while the render pass reads HTML-escaped `src`, so an `&` src hashes bytes the build refuses to publish.

LOW (8), one line each:

- #23 — `_SRC_ATTR_RE`'s `\bsrc=` also matches `data-src="…"`; first hit in tag wins.
- #23 — `_HASH_LEAF_RE` requires a trailing extension, so `_hashed_leaf`'s extensionless `leaf.<digest>` loses its provenance title.
- #34 — Design §2 claims an image change "moves the revision token, so a body save can detect" a swap; saves check the item file's revision only.
- #34 — `site.assets` entries are unvalidated raw strings, so `[".."]` makes the poller hash an arbitrary outside tree on a timer.
- #35 — `except OSError: digest = None` silently records an unreadable image the same as "unresolved", with no diagnostic.
- #53 — `_capture_refusal` only matches bare `src == leaf`, so a `./name.png` relative ref is skipped and an upload can silently capture a dangling same-directory reference.
- #171 — Three shapes are silently never frozen: EOF block scalar without trailing newline, two `body:` scalars on one line, Unicode line breaks `splitlines()` splits but the parser doesn't.
- #171 — `_freeze_span` re-parses the span prefix per image match (quadratic) and `freeze_images` re-runs on every writable load.

### `PERM-OWNER`

**A rewrite changes a file's mode or owner.** atomic_write_text's mkstemp path sets 0600 on first creation, or os.replace changes ownership.

0 HIGH · 2 MEDIUM · 1 LOW · PRs #81, #162

- **MEDIUM · PR #81** — A newly created seal file is mode 0600, not the usual 0644/0666&~umask — the chmod is inside `if os.path.exists(path):`.

- **MEDIUM · PR #162** — `atomic_write_text` creates new files 0600 because `mkstemp` mode is only copied when target exists; old `write_text` was umask-respecting.

LOW (1), one line each:

- #162 — `os.replace` hands the file to the writing process; the old in-place `open(path,"w")` preserved the original uid/gid.

### `EDITOR-DRAFT`

**The browser editor's draft op lifecycle loses or invents operations.** Pending ops are converted, dropped, or re-posted rather than cancelled or preserved.

0 HIGH · 1 MEDIUM · 10 LOW · PRs #9, #13, #71, #88, #126, #127, #150, #161, #170

- **MEDIUM · PR #150** — Reuse note prints from the empty-listing branch too, so it claims the live item "is listed above" when the listing is empty (contradicts the line above it and the docs)

LOW (10), one line each:

- #9 — `coerce` silently returns raw string on NaN / non-`true` booleans, writing strings where YAML held numbers/bools.
- #9 — `load()` wraps getItem and JSON.parse in one try; a corrupt draft mirror is discarded with no message.
- #9 — `test_served_js_parses_as_es2020_modules` tracks strings not comments; drafts.js already half-scanned.
- #13 — Dead-status warning fires even when every entry failed to build, pointing at the wrong line on top of a real error.
- #71 — Cap-skipped page is reported, then the per-key loop adds a second wrong message: `gone — the text you confirmed no longer exists`
- #88 — `test_check_severity_status.py:222-229` builds its fixture by `.replace()` of a comment-bearing substring; reformatting a `#` comment makes it a silent no-op.
- #126 — `docs/troubleshooting.md:226-229` describes `revise`'s limit but not the silent no-op it verified for an `ids:` mapping.
- #127 — "A signal that lands during teardown is still caught" only holds for a teardown a SIGTERM started; a first SIGTERM during a Ctrl+C stop interrupts teardown and escapes as a traceback.
- #161 — Template guard is keyed on the field *name* `options`, validator on `fspec.type`, so an overlay declaring `options: { type: list }` turns the crash into a silent drop on every rendered page
- #170 — The workbook is re-opened with `data_only=False` once per blank key inside the per-key loop (8 blank keys → 9 `load_workbook` calls).

### `EDITOR-REVISION`

**A save is accepted or refused without the check it advertises.** A revision is compared, or not compared, where the contract says it is.

0 HIGH · 1 MEDIUM · 4 LOW · PRs #19, #22, #57, #60, #120

- **MEDIUM · PR #60** — `_sealed_target_refusal` runs before the `existing == data` no-op, so identical bytes are 422 with `item=<sealed>` — the changelog's blanket "identical bytes stay a no-op" is wrong.

LOW (4), one line each:

- #19 — Serial is read after the page bytes in `_preview`/`_decorate`, so a rebuild in between labels a stale generation as current and the tab never reloads.
- #22 — `assert loser["current_text"] is not None` never compares the 409's text against the file, so stale-text answers pass.
- #57 — `files_payload` remote branch never surfaces problems/detail for a stale-bytes section, so `open_page: null` silently falls back in a clean-looking list.
- #120 — Report's promise table and §2e overstate F4 — the 409 body *does* carry a `path` field; only item/span-level detail is missing.

### `YAML-EDGE`

**YAML edge cases in keys and duplicate detection.** Ambiguous scalars, duplicate mappings, and YAML-ambiguous keys reach code that assumes otherwise.

0 HIGH · 1 MEDIUM · 1 LOW · PRs #153, #167

- **MEDIUM · PR #153** — `_construct_mapping_dupes` drops `_preserve_surrogate_scalars`, so an 11-digit config key crashes the config path with uncaught `TypeError` instead of a configuration error

LOW (1), one line each:

- #167 — The leading-zero-all-octal YAML ambiguity branch the docs name is never exercised (only the all-decimal case is forced).

### `CI-LINT`

**The lint/CI gate is weaker or broader than claimed.** extend-select replaces a configured rule, ruff findings are miscounted, or a gate claim does not reproduce.

0 HIGH · 0 MEDIUM · 4 LOW · PRs #10, #108, #142, #175

LOW (4), one line each:

- #10 — CLI `--select E9,F` replaces configured `extend-select = ["I"]`, so import sorting is checked nowhere; the file this PR touches still has I001.
- #108 — skip message says "the flag half below still did", but `pytest.skip()` raises so the flag half never runs — the skip line itself is the false claim.
- #142 — The added `skipif` duplicates the identical root clause of the `skipif` directly above it.
- #175 — PR body's `ruff check … --select I,F,E9` clean claim is false: it reports `I001` on touched `src/refdes/schema.py` (pre-existing).

### `VSCODE`

**The VS Code extension's behaviour does not match its own contract or tests.** Completion ranges, symbol resolution, and docs-vs-test drift in editors/vscode/.

0 HIGH · 0 MEDIUM · 2 LOW · PRs #61, #154

LOW (2), one line each:

- #61 — `FIND_ROOT` regex captures the body by brace formatting; an indented closing brace over-captures and a doc comment satisfies the marker assertion.
- #154 — `docs/design/editor-vscode-adapter.md:84` cites `extension.js:237-314` for completion; the provider now lives at 562-658 and this PR shifted it further

## What I did not do

- No MEDIUM or LOW was re-verified against current `main`. Only the ten
  HIGHs were.
- The 18 CLEAN PRs were not re-examined. A clean review at a merge commit
  says nothing about the tip of main, and later PRs did change the areas
  several of them touched.
- No finding was fixed, and no source file was modified. This is a
  consolidation pass, not a remediation pass.
- Fix order is not proposed here. `DOC-DRIFT` is 190 findings and 8 of the
  10 HIGHs are elsewhere; a single ranked list would obscure that
  `DOC-DRIFT` is cheap to close in bulk and the HIGHs are not.

## Where the evidence is

- Index: `/home/jorb/work/refdes/in-prog-logs/retro-review-consolidated-2026-10-05.md`
- Per-PR reports: `/home/jorb/work/refdes/.scratch/reviews/pr-<N>.md` (gitignored)
- Extraction and reconciliation: `.scratch/reviews/retro-grouping/build_ledger.py`, which joins
  the index's H/M/L column against the findings extracted from all 167
  reports and fails loudly on any per-PR disagreement.
- Group assignment: `.scratch/reviews/retro-grouping/assign_groups.py`
  (HIGH/MEDIUM by hand, LOW by keyword rule) and
  `.scratch/reviews/retro-grouping/assignments.json`.
