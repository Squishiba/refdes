# Retrospective review of 167 merged PRs in the refdes repository

Review batch completed 2026-10-05. Each linked report examines its PR at the merge commit; this is a review index, not a claim that every finding still exists on current `main`. No fixes or PR actions are part of this document.

The follow-up inventories are [grouped refdes findings](retro-review-grouped-findings-2026-10-06.md) and [Paseo archive-guard findings](paseo-archive-guard-review-findings-2026-10-06.md). The archive guard is a separate project for fix planning. This historical index still lists its four PRs so the original 167-PR review audit remains complete.

## Results at a glance

- **167/167 PRs reviewed:** 18 CLEAN, 149 with findings. The per-report verdicts sum to **12 HIGH, 130 MEDIUM, 378 LOW** findings. The follow-up inventory found one additional LOW when counting finding bodies rather than verdict headers; see its reconciliation section. These are raw reviewer counts; related findings may overlap across PRs.
- Every PR has a report, a final verdict, an exact diff, and a pytest artifact under `.scratch/reviews/`. The full suites were run at the merge commits. Results are not uniformly green: PR 15's compare-block assertion is red under the shared pint version, and PR 166's full run hit the known serve timeout but that test passed alone. PR 170's eight optional Excel tests skipped without `openpyxl` and passed in a scratch-isolated rerun with it; PR 175 has the same optional-package skips.
- Archive-guard findings concern a **Paseo workflow add-on** kept in this repository. They are separated from refdes product behavior below, as requested. Severity here is the reviewer's rating of the historical PR finding; current impact and fix order are for the next planning pass.

## HIGH findings

| PR | Affected | Finding | Context |
| --- | --- | --- | --- |
| [#8](../.scratch/reviews/pr-8.md) | Docs / list files | The candidate-parts spec recommends a list-file layout the parser rejects. | Design document; implementing examples need correction. |
| [#15](../.scratch/reviews/pr-15.md) | Calc tests | The new compare-block test fails on a pint-dependent micro-sign codepoint. | Deterministic in the review environment; a test/dependency issue. |
| [#59](../.scratch/reviews/pr-59.md) | PDF citations / fetch | A PDF source can trigger an uncaught TypeError in fetch. | Historical: the handoff identifies PR 68 as the later fix. |
| [#97](../.scratch/reviews/pr-97.md) | former-ids CLI | propose writes item files while its help promises no write without confirmation. | Pre-existing behavior surfaced by this review; not introduced by PR 97's diff. |
| [#113](../.scratch/reviews/pr-113.md) | Key minting / rollback | A parse-guard rollback can leave another file linking to a key never written. | Defense path reproduced with the PR's monkeypatch; not a routine path. |
| [#134](../.scratch/reviews/pr-134.md) | Browser editor / pins | A losing save can restore an old citation lockfile over a successful writer's pins. | Reproduced data loss and a subsequent check error. |
| [#140](../.scratch/reviews/pr-140.md) | Citation docs / fetch | The documented remedy for a missing kept copy skips the path unless --update is supplied. | Reproduced; the advice leaves the audit state unchanged. |
| [#157](../.scratch/reviews/pr-157.md) | History-backed seals | A hyphenated type prefix can make reseal delete a protected legacy seal record. | Reproduced; the suggested repair worsens the state. |
| [#160](../.scratch/reviews/pr-160.md) | Paseo archive tooling | The checked-in hook is stale relative to the live hook; reinstalling it reverts two changes. | Tooling only; the reported reverts fail closed. |
| [#163](../.scratch/reviews/pr-163.md) | Revise / links | A refused refresh can leave a previously written reference on disk despite 'rolled back'. | Reproduced partial write; check can still return clean. |
| [#168](../.scratch/reviews/pr-168.md) | History diagnostic | The amends remedy is emitted for non-log items although the link only accepts logs. | Following the warning produces a build error. |
| [#174](../.scratch/reviews/pr-174.md) | Paseo archive tooling | The tracked-only dirty check allows archival despite untracked, never-committed files. | Tooling only; reviewer identifies a data-loss path. |

## Every PR

H/M/L is the number of HIGH, MEDIUM, and LOW findings in that PR's report. The highlight gives the leading review concern; the linked report contains every finding, evidence, test result, and any caveat. CLEAN rows have no reported findings.

| PR | Change | H/M/L | Affected area | Review highlight |
| --- | --- | ---: | --- | --- |
| [#8](../.scratch/reviews/pr-8.md) | Docs(design): candidate parts comparison, disqualification, and selection | 1/2/5 | Docs / design | The design doc teaches a list-file YAML shape that the parser rejects. |
| [#9](../.scratch/reviews/pr-9.md) | Feat(serve): edit existing fields and bodies in the browser editor | 0/3/4 | Browser editor / serve | Conflict retry can repost browser-editor operations that already landed. |
| [#10](../.scratch/reviews/pr-10.md) | Ci: run pytest and the E9,F ruff gate on ubuntu and windows | 0/3/4 | Core code | The PR body understates test changes, and the Windows CI leg remains unproven. |
| [#11](../.scratch/reviews/pr-11.md) | Feat(schema): status-dependent check_severity mappings (candidate-parts §4) | 0/2/2 | Build / rendering | An item without status silently escalates a mapped check to error. |
| [#12](../.scratch/reviews/pr-12.md) | Standard: rejected component status and status-keyed check_severity (phase 1) | 0/1/2 | Core code | The schema reference still says check_severity must be scalar even though this PR uses a mapping. |
| [#13](../.scratch/reviews/pr-13.md) | Feat: warn on dead defaults status and add refdes new --list (candidate-parts phase 4) | 0/1/3 | CLI | Docs promise a project-suppressible warning, but no suppression setting exists. |
| [#14](../.scratch/reviews/pr-14.md) | Browser editor Slice 2: structured link editing | 0/3/1 | Browser editor / serve | Undo of a pending link add becomes a pending remove instead of canceling it. |
| [#15](../.scratch/reviews/pr-15.md) | Feat(blocks): {{compare}} block for candidate comparison (candidate-parts phase 3) | 1/0/2 | Calc tests / units | The new compare-block test fails deterministically under the shared pint version (micro-sign mismatch). |
| [#16](../.scratch/reviews/pr-16.md) | Docs(design): thread workbench — live authoring pane, decided (2026-09-23) | 0/4/1 | Docs / design | The stated full-suite pass count does not reproduce on the merged tree. |
| [#17](../.scratch/reviews/pr-17.md) | Docs(design): propose named calc blocks — fence-line names, #calc: fragments, {{calcblock}} | 0/0/6 | Docs / design | The design doc's grep self-check misses named calc fences. |
| [#18](../.scratch/reviews/pr-18.md) | Browser editor Slice 3: item creation | 0/2/4 | Browser editor / serve | Creating an item can discard a concurrent destination-file write. |
| [#19](../.scratch/reviews/pr-19.md) | Feat(serve): preview auto-reload probe and item-view preview link (workbench W1) | 0/0/2 | Browser editor / serve | Preview reload can label stale page bytes with a newer serial and never refresh again. |
| [#20](../.scratch/reviews/pr-20.md) | Docs(design): record named-calc-blocks decisions (2026-09-24) — all ten §11 questions decided, block… | 0/0/1 | Docs / design | The design doc quotes a calc-fence regex that differs from the live parser. |
| [#21](../.scratch/reviews/pr-21.md) | Fix(serve): keep focus and caret across revision-triggered re-renders | 0/2/2 | Browser editor / serve | The focus-preservation changelog promises more than the editor behavior covers. |
| [#22](../.scratch/reviews/pr-22.md) | Test(serve): end-to-end author session for the browser editor write path | 0/1/3 | Tests / CI | The end-to-end editor test's final tree check repeats an earlier assertion and proves nothing new. |
| [#23](../.scratch/reviews/pr-23.md) | Feat(serve): preview diagnostics panel and image provenance (workbench W2) | 0/1/2 | Browser editor / serve | Preview decoration can combine HTML and model data from different build generations. |
| [#24](../.scratch/reviews/pr-24.md) | Feat(calc): named calc blocks phases 1+4 per docs/design/named-calc-blocks.md | 0/1/1 | Calc anchors / rendering | Per-item calc names can produce duplicate HTML anchors across a page. |
| [#25](../.scratch/reviews/pr-25.md) | Feat(calc): [[ID#calc:name]] fragment references (named-calc-blocks Phase 2) | 0/0/3 | Build / rendering | Malformed calc fragments can pass through as literal text instead of producing a diagnostic. |
| [#26](../.scratch/reviews/pr-26.md) | Feat(blocks): {{calcblock}} renders one named calc block on a page (Phase 3) | 0/2/2 | Core code | An empty calcblock name can render an unnamed block despite the named-block contract. |
| [#27](../.scratch/reviews/pr-27.md) | Docs(calc): document named calc blocks (Phase 5) | 0/0/4 | Docs / design | The docs incorrectly equate calc-name syntax with citation and figure ID syntax. |
| [#28](../.scratch/reviews/pr-28.md) | Docs: document named calc blocks for authors (fragments, {{calcblock}}, hash notes) | 0/1/4 | Docs / design | The calcblock docs imply it reads item fences, though it reads built calc lines. |
| [#29](../.scratch/reviews/pr-29.md) | Docs(design): correct status lines to reflect shipped features | 0/1/1 | Docs / design | The merge-commit suite is red on a hard-coded micro-sign assertion. |
| [#30](../.scratch/reviews/pr-30.md) | Docs(design): reword browser-editor CI-half paragraph now that test CI exists | 0/3/1 | Docs / design | The design doc still claims test CI does not exist after this PR's correction. |
| [#31](../.scratch/reviews/pr-31.md) | Feat(serve): inline calc-value attributions and values toggle (workbench W3) | 0/1/4 | Browser editor / serve | A prose code span can steal the calc attribution meant for a real substitution. |
| [#32](../.scratch/reviews/pr-32.md) | Docs(design): propose the editor source-value picker | 0/2/3 | Docs / design | The source-picker spec assumes a cross-process lock that the editor does not have. |
| [#33](../.scratch/reviews/pr-33.md) | Docs(design): propose editor image upload and binary conflict policy | 0/2/1 | Docs / design | The proposed image-upload capture check cannot reliably recognize its target. |
| [#34](../.scratch/reviews/pr-34.md) | Feat(serve): watch site.assets images as project inputs | 0/1/3 | Browser editor / serve | The image watcher cost story omits repeated hashing after an input stat changes. |
| [#35](../.scratch/reviews/pr-35.md) | Feat(hash): HASH_FORMAT 5 -- referenced image bytes enter the content hash | 0/2/1 | Build / rendering | Sorting mixed string and null image-reference keys can crash the build. |
| [#36](../.scratch/reviews/pr-36.md) | Docs: correct CLI reference for serve/build/check/ls/id | 0/1/1 | Docs / design | A new CLI workaround points readers at the wrong trigger and can fail itself. |
| [#37](../.scratch/reviews/pr-37.md) | Fix(ids): replace an id hint in place, and keep a CRLF file's line endings | 0/1/1 | Core code | A mixed-line-ending file still has every line rewritten, with a changed winning style. |
| [#38](../.scratch/reviews/pr-38.md) | Docs: correct CLI reference for audit/init/new/schema/standard | 0/0/3 | Docs / design | The schema-command docs still omit some commands that refresh schema.json. |
| [#39](../.scratch/reviews/pr-39.md) | Docs: correct CLI reference for stub-tests/former-ids/history | 0/1/2 | Docs / design | The former-ids docs omit a matching path that skips title similarity entirely. |
| [#40](../.scratch/reviews/pr-40.md) | Docs: correct CLI reference for keys/revise/calc-rewrite | 0/1/5 | Docs / design | The calc-rewrite docs quote a refusal that matches neither actual command output. |
| [#41](../.scratch/reviews/pr-41.md) | Docs: audit getting-started, authoring, concepts, ids, checks, coverage | 0/1/3 | Docs / design | The new key table gives the wrong trigger for minting a key. |
| [#42](../.scratch/reviews/pr-42.md) | Fix(eol): a mixed-ending source file is no longer normalized on write-back | 0/0/2 | Browser editor / serve | A delete opcode can drop a line ending despite the byte-preservation goal. |
| [#43](../.scratch/reviews/pr-43.md) | Source-bug cleanup sweep: six docs-audit bugs, one commit each | 0/3/0 | Keys / links / revise | A two-hop rename bypasses target-verb validation and lands with only a warning. |
| [#44](../.scratch/reviews/pr-44.md) | Docs: audit lifecycle, change-tracking, parts, multi-board, workspaces, schema-reference, vocabulary… | 0/0/0 | Docs / design | No findings. |
| [#45](../.scratch/reviews/pr-45.md) | Docs: audit markdown, math, links, blocks, pages, output, themes | 0/0/0 | Docs / design | No findings. |
| [#46](../.scratch/reviews/pr-46.md) | Fix(calc, blocks): a calc domain error is a diagnostic, and {{tree}} stops nesting anchors | 0/0/3 | Build / rendering | The report records remaining low-severity calc and block edge cases. |
| [#47](../.scratch/reviews/pr-47.md) | Fix(calc): pin the displayed micro sign instead of taking pint's | 0/0/0 | Core code | No findings. |
| [#48](../.scratch/reviews/pr-48.md) | Ci: run the test suite on Python 3.13 as well as 3.11 | 0/0/1 | Tests / CI | The report notes a low-severity Python 3.13 CI coverage gap. |
| [#49](../.scratch/reviews/pr-49.md) | Feat(sources): list a cited file's keys, read-only (picker slice A) | 0/0/0 | Browser editor / serve | No findings. |
| [#50](../.scratch/reviews/pr-50.md) | Feat(serve): an image picker for the images a project already has | 0/0/0 | Browser editor / serve | No findings. |
| [#51](../.scratch/reviews/pr-51.md) | Docs(design): record the image-copy and citation-entry decisions (2026-09-26) | 0/0/0 | Docs / design | No findings. |
| [#52](../.scratch/reviews/pr-52.md) | Feat(serve): upload image bytes into the project (Phase 1, "Bytes") | 0/0/0 | Browser editor / serve | No findings. |
| [#53](../.scratch/reviews/pr-53.md) | Feat(serve): upload conflict checks against other documents (Phase 2) | 0/0/1 | Browser editor / serve | Upload capture checks miss relative image references written with a leading ./. |
| [#54](../.scratch/reviews/pr-54.md) | Docs(design): propose the PDF datasheet picker (editor-pdf-picker.md) | 0/0/1 | Docs / design | The PDF-picker design cites a stale source line. |
| [#55](../.scratch/reviews/pr-55.md) | Docs(design): design the VS Code adapter over the shipped serve API | 0/0/2 | Docs / design | The VS Code adapter design miscounts the browser UI files it inventories. |
| [#56](../.scratch/reviews/pr-56.md) | Docs(design): how a legacy-seal marker identifies a deleted item | 0/0/1 | Docs / design | The legacy-seal marker design has a low-severity identity ambiguity. |
| [#57](../.scratch/reviews/pr-57.md) | Feat(sources): the service reads PDF pages (Slice P-A) | 0/0/3 | Browser editor / serve | The PDF-page service slice has low-severity coverage and diagnostic gaps. |
| [#58](../.scratch/reviews/pr-58.md) | Fix(vscode): activate on refdes-project.yaml (Slice V-1) | 0/0/2 | VS Code extension | The VS Code activation fix has two low-severity test or documentation gaps. |
| [#59](../.scratch/reviews/pr-59.md) | Feat(sources): accept a picked value, pinning it and saving the body as one operation (picker slice B) | 1/0/3 | Citations / PDF sources | A PDF source can make fetch crash with an uncaught TypeError; the handoff says PR 68 later fixed it. |
| [#60](../.scratch/reviews/pr-60.md) | Feat(serve): upload refuses where a seal is involved (Phase 3, "Seals") | 0/1/2 | Browser editor / serve | The changelog's identical-bytes no-op claim does not hold for sealed targets. |
| [#61](../.scratch/reviews/pr-61.md) | Test(vscode): pin activation to the refdes-project.yaml marker | 0/0/3 | Tests / CI | The VS Code marker test uses a substring assertion that can pass for a nonexistent file. |
| [#62](../.scratch/reviews/pr-62.md) | Feat(serve): source-value picker panel (Slice C) | 0/0/0 | Browser editor / serve | No findings. |
| [#63](../.scratch/reviews/pr-63.md) | Feat(serve): image upload client — Phase 4 of editor-image-upload | 0/0/0 | Browser editor / serve | No findings. |
| [#64](../.scratch/reviews/pr-64.md) | Docs(audit): release-readiness survey | 0/0/0 | Docs / design | No findings. |
| [#65](../.scratch/reviews/pr-65.md) | Docs(troubleshooting): read the Surrogate keys section like a human | 0/0/0 | Docs / design | No findings. |
| [#66](../.scratch/reviews/pr-66.md) | Feat(vscode): read a live serve snapshot — hover facts, one deep link (Slice V0) | 0/0/0 | VS Code extension | No findings. |
| [#67](../.scratch/reviews/pr-67.md) | Feat(serve): PDF page view and shared confirmation panel (Slice P-B) | 0/1/1 | Browser editor / serve | PDF page validation can reject a valid-looking value with a misleading reason. |
| [#68](../.scratch/reviews/pr-68.md) | Fix(sources): PdfReader.extract() accepts the protocol's `label` keyword | 0/0/0 | Core code | No findings. |
| [#69](../.scratch/reviews/pr-69.md) | Docs: document browser image upload | 0/0/0 | Tests / CI | No findings. |
| [#70](../.scratch/reviews/pr-70.md) | Docs(getting-started): one 162-word paragraph becomes four, and the rest is left alone | 0/0/0 | Docs / design | No findings. |
| [#71](../.scratch/reviews/pr-71.md) | Feat(serve): accept PDF source picks (Slice P-C) | 0/1/3 | Browser editor / serve | A source-picker row can lose its identity when the key fields are empty. |
| [#72](../.scratch/reviews/pr-72.md) | Docs(backlog): nine stale Status lines corrected against the tree | 0/0/4 | Docs / design | The backlog's self-reported verification revision is inconsistent with its findings. |
| [#73](../.scratch/reviews/pr-73.md) | Docs(lifecycle): the 226-word paragraph becomes four, and the rest is left alone | 0/1/2 | Docs / design | The lifecycle docs' format-4 equivalence claim conflicts with hashing behavior. |
| [#74](../.scratch/reviews/pr-74.md) | Fix(changelog): two pending fragments that would publish false facts | 0/1/2 | Docs / design | The changelog still misstates how old baselines record hash_format. |
| [#75](../.scratch/reviews/pr-75.md) | Docs: two header comments still named the retired `field_sets:` key | 0/0/1 | Docs / design | The design doc still teaches the retired field_sets key. |
| [#76](../.scratch/reviews/pr-76.md) | Docs(agents): the four remaining surrogate-key layers shipped, say so | 0/0/1 | Docs / design | The PR body calls a paragraph untouched although the diff reflows it. |
| [#77](../.scratch/reviews/pr-77.md) | Docs(coverage): the 139-word paragraph becomes two, and the rest is left alone | 0/0/1 | Docs / design | Four acceptance-check counts in the PR do not reproduce independently. |
| [#78](../.scratch/reviews/pr-78.md) | Perf(build): reuse one markdown-it parser per thread | 0/0/3 | Build / rendering | The performance comment cites a 45% gain where its own measurement says about 59%. |
| [#79](../.scratch/reviews/pr-79.md) | Docs(source-picker): Slice C landed, so say so and correct the residue | 0/0/4 | Docs / design | The source-picker verification log points at the wrong file. |
| [#80](../.scratch/reviews/pr-80.md) | Docs(gate): user-simulation release gate, run 1 — three bugs, ranked friction | 0/1/3 | Docs / design | The gate's reported bugs have no tracked backlog entry for follow-through. |
| [#81](../.scratch/reviews/pr-81.md) | Persist durable audit history for accepted reseals | 0/1/4 | Seals / history | New seal files are created mode 0600 instead of the expected umask-based mode. |
| [#82](../.scratch/reviews/pr-82.md) | Fix(init): point at the published docs site, not a repo-relative path | 0/1/2 | CLI | The published-docs pointer has an untested anchor and may not land on the intended section. |
| [#83](../.scratch/reviews/pr-83.md) | Fix(messages): three wording bugs from the user-simulation gate (F7, L3, L6) | 0/0/3 | Seals / history | The changelog says three messages changed but documents only two. |
| [#84](../.scratch/reviews/pr-84.md) | Fix surrogate-key loss diagnostics and add explicit restoration | 0/2/1 | Build / rendering | The global no-write help understates writes suppressed for keys restore. |
| [#85](../.scratch/reviews/pr-85.md) | Fix(editor): create numbers from the destination file's defaults.prefix | 0/1/2 | Browser editor / serve | The injected date field still overrides a destination default. |
| [#86](../.scratch/reviews/pr-86.md) | Fix(ls): free text now matches an item's own id | 0/1/1 | CLI | Browser-editor search no longer matches the same ID text as refdes ls. |
| [#87](../.scratch/reviews/pr-87.md) | Docs(workbench): W3 landed three phases ago — say so, and pin the publish boundary | 0/0/2 | Tests / CI | The new publish test checks the wrong part of the rendered page. |
| [#88](../.scratch/reviews/pr-88.md) | Fix(messages): no Python reprs in config/schema validation errors (#83 follow-up) | 0/0/3 | Schema / parsing | A test module docstring claims a codebase-wide message invariant it does not check. |
| [#89](../.scratch/reviews/pr-89.md) | Fix(parse): a scalar where a list belongs is a build error (F2) | 0/1/3 | Browser editor / serve | A schema-declared list default is not checked for its declared shape. |
| [#90](../.scratch/reviews/pr-90.md) | Docs(getting-started): Install no longer leads with a Windows-only command | 0/0/2 | Docs / design | The PR body's grep-based verification step does not reproduce. |
| [#91](../.scratch/reviews/pr-91.md) | Fix(cli): --version prints the version you actually have | 0/1/3 | CLI | --version reports installed package metadata even when different checkout code executes. |
| [#92](../.scratch/reviews/pr-92.md) | Docs(cli): check --help says what "never creates seals" costs | 0/0/3 | CLI | The help omits that build --no-write and --dry-run also leave entries unsealed. |
| [#93](../.scratch/reviews/pr-93.md) | Docs(getting-started): say why the walkthrough's build stays red | 0/1/2 | Docs / design | The getting-started page links to docs that still reject its new check_severity mapping. |
| [#94](../.scratch/reviews/pr-94.md) | Fix(config): the boards/workspaces unknown-key error names its docs page | 0/1/1 | Core code | The new diagnostic points installed users at a repository-only docs path. |
| [#95](../.scratch/reviews/pr-95.md) | Fix(cli): refdes id names the writes its own load made (F5) | 0/0/2 | CLI | Two of the four terms in the write tally lack tests. |
| [#96](../.scratch/reviews/pr-96.md) | Fix(parse): a confidently-misspelled field name is a build error (F3) | 0/1/1 | Schema / parsing | The typo matcher can flag unrelated short field names and prescribe the wrong fix. |
| [#97](../.scratch/reviews/pr-97.md) | Fix(cli): refdes stub-tests names the writes its own load made | 1/0/2 | CLI | Former-ids propose still writes item files without confirmation; this predates the PR's changed code. |
| [#98](../.scratch/reviews/pr-98.md) | Docs(checks): document the status-mapped form of check_severity | 0/0/2 | Docs / design | A section-wide caveat is now nested where readers may take it as subsection-only. |
| [#99](../.scratch/reviews/pr-99.md) | Docs(checks): the scalar check_severity example named a type that does not exist | 0/1/1 | Docs / design | The log calls option nonexistent, although design-debate supplies that type. |
| [#100](../.scratch/reviews/pr-100.md) | Feat(serve): create writes any declared link verb, not just amends (F1) | 0/0/3 | Browser editor / serve | The duplicate-amends guard runs too late, so the editor returns the wrong refusal reason. |
| [#101](../.scratch/reviews/pr-101.md) | Docs(design): a speculative design for schema-generated intake forms | 0/2/2 | Docs / design | The intake-form design assumes every mutation needs human confirmation; check disproves it. |
| [#102](../.scratch/reviews/pr-102.md) | Docs(perf): re-baseline after the markdown-it fix — site render is 87% of build, and the preview… | 0/1/4 | Docs / design | The performance report's figures and scratch inventory are not reproducible from the repo. |
| [#103](../.scratch/reviews/pr-103.md) | Docs(gate): user-simulation release gate, run 2 -- the scoped delta run 1 asked for | 0/0/0 | Docs / design | No findings. |
| [#104](../.scratch/reviews/pr-104.md) | Perf(serve): an editor save builds the project once instead of twice | 0/0/2 | Browser editor / serve | A new early return skips the usual editor-save path on a gate error. |
| [#105](../.scratch/reviews/pr-105.md) | Docs(markdown): the citation table claimed a check flag that does not exist (F2) | 0/0/2 | Docs / design | The citation docs overstate which soft rows stay warnings during check. |
| [#106](../.scratch/reviews/pr-106.md) | Docs(vscode): the adapter README overstated a surface with no test coverage (F7) | 0/1/0 | VS Code docs / tests | The VS Code README still understates existing automated adapter coverage. |
| [#107](../.scratch/reviews/pr-107.md) | Docs(help): name the gate rules in release --help, scope upgrade's rollback to the failing step | 0/0/1 | CLI | The release-help rule list is a static copy that can drift from the real rules. |
| [#108](../.scratch/reviews/pr-108.md) | Test(vscode): pin the ten server contract tests the adapter depends on, and correct the README's… | 0/0/2 | VS Code extension | A VS Code test skip message claims a check ran when it did not. |
| [#109](../.scratch/reviews/pr-109.md) | Fix(init): gitignore the machine-specific .vscode/settings.json, and say when it is skipped | 0/0/4 | CLI | An unguarded gitignore read can make init fail after earlier writes. |
| [#110](../.scratch/reviews/pr-110.md) | Feat(cli): ls takes --workspace, the counterpart check already had (F1) | 0/0/0 | CLI | No findings. |
| [#111](../.scratch/reviews/pr-111.md) | Docs(design): a speculative design for deterministic item search | 0/1/4 | Docs / design | The item-search design reports a two-file sample as the whole eight-file corpus. |
| [#112](../.scratch/reviews/pr-112.md) | Docs(cli): say which exit code a name that does not resolve gets (F6) | 0/2/3 | Tests / CI | The exit-code docs single out one ls filter although several behave the same way. |
| [#113](../.scratch/reviews/pr-113.md) | Fix(cli): every writable load says what it wrote, and a read-only tree warns instead of crashing | 1/0/1 | Keys / links / revise | A parse-guard rollback can leave sibling links pointing to a key that was never written. |
| [#114](../.scratch/reviews/pr-114.md) | Correct item search trigger evidence | 0/1/4 | Docs / design | The item-search evidence still gives the wrong number of dogfood items. |
| [#115](../.scratch/reviews/pr-115.md) | Fix(build): say the composite is refdes-written in the imported lost-key error (F4) | 0/0/5 | Build / rendering | The new lost-key diagnostic states a cause the code does not enforce. |
| [#116](../.scratch/reviews/pr-116.md) | Feat(serve): --port and --token-file, so scripted use needs no stdout scrape (F8) | 0/2/3 | Browser editor / serve | The serve token-file cleanup starts too late to catch Ctrl+C during startup. |
| [#117](../.scratch/reviews/pr-117.md) | Fix(cli): four run-2 lower-severity polish findings, each verified by running | 0/1/1 | CLI | The audit pin column still contradicts several other citation states. |
| [#118](../.scratch/reviews/pr-118.md) | Docs(in-prog): scale test of check/build/coverage on a 3,624-item project | 0/0/2 | Docs / design | The performance log references a reproduction harness that was not committed. |
| [#119](../.scratch/reviews/pr-119.md) | Perf: index orphaned membership fallbacks per pass | 0/0/0 | Core code | No findings. |
| [#120](../.scratch/reviews/pr-120.md) | Docs(in-prog): concurrent editing against `refdes serve` (run-2 area 4) | 0/1/2 | Docs / design | The proposed concurrency fix leaves a second shared staging-file collision path open. |
| [#121](../.scratch/reviews/pr-121.md) | Fix(diagnostics): point user-facing doc pointers at the published site; correct a stale keys-design… | 0/2/1 | Keys / links / revise | The docs-pointer sweep misses three browser-editor messages and misdirects key help. |
| [#122](../.scratch/reviews/pr-122.md) | Docs(in-prog): identity-recovery exercise — break identity, repair with keys… | 0/0/4 | Docs / design | The identity-recovery log misquotes the troubleshooting guidance. |
| [#123](../.scratch/reviews/pr-123.md) | Docs(gate): user-simulation release gate, run 3 -- the delta re-tested as a user | 0/0/4 | Docs / design | The gate log repeats outdated claims about diagnostics already using published URLs. |
| [#124](../.scratch/reviews/pr-124.md) | Fix(render): a prose former-id link's text is the current id, not the old one | 0/0/1 | Build / rendering | The fix is sound; the log cites stale build.py line numbers. |
| [#125](../.scratch/reviews/pr-125.md) | Docs(getting-started): re-sync the sample output with what the commands print | 0/0/3 | Docs / design | The getting-started sample overstates when the key-rewrite notice appears. |
| [#126](../.scratch/reviews/pr-126.md) | Fix(docs+messages): name which identity copy to keep, the bare-link remedy, and the id-reuse… | 0/1/4 | Keys / links / revise | A remaining key-restore edge case has the same refusal dead end the PR fixed for links. |
| [#127](../.scratch/reviews/pr-127.md) | Fix(serve): SIGTERM is a clean stop, so --token-file is removed by kill $pid (N4) | 0/0/3 | Browser editor / serve | A SIGTERM during early serve startup can still bypass token-file cleanup. |
| [#128](../.scratch/reviews/pr-128.md) | Fix(audit): drop the [unboarded] placeholder and label the key in the reseal section | 0/0/1 | CLI | The audit docs overstate when board names are bracketed. |
| [#129](../.scratch/reviews/pr-129.md) | Fix(build,revise): the dangling `checks: against:` remedy, and refusing an unknown mapping section | 0/0/3 | Keys / links / revise | The mapping-section refusal still names obsolete section keys. |
| [#130](../.scratch/reviews/pr-130.md) | Fix(parse): a key written twice in one mapping is an error, and the file is not rewritten | 0/1/5 | Browser editor / serve | An inline defaults mapping can make a top-level duplicate look like a defaults duplicate. |
| [#131](../.scratch/reviews/pr-131.md) | Docs(in-prog-logs): exercise refdes fetch against real remote URLs | 0/0/1 | Docs / design | The fetch log credits refdes for an Accept-Encoding header set by Python itself. |
| [#132](../.scratch/reviews/pr-132.md) | Fix(writes): no command prints a traceback because a destination isn't writable | 0/2/2 | Seals / history | Several explicit-write commands still expose raw permission tracebacks. |
| [#133](../.scratch/reviews/pr-133.md) | Fix(init): gitignore `.refdes/copies/` and `.refdes/schema.json`, not just the vscode settings (F1) | 0/0/3 | CLI | The init no-write refusal now names only two of its three possible files. |
| [#134](../.scratch/reviews/pr-134.md) | Prevent lost updates between concurrent serve instances | 1/2/2 | Browser editor / serve | A losing editor writer can roll back the winner's citation pins and break the project. |
| [#135](../.scratch/reviews/pr-135.md) | Docs(in-prog): the PDF-picker exercise — real PDFs through citation resolution | 0/0/3 | Docs / design | The PDF-picker exercise overstates how many numeric tokens its fixture has. |
| [#136](../.scratch/reviews/pr-136.md) | Fix(init): gitignore .refdes/serve-write.lock (F1 follow-up to #134) | 0/1/3 | Core code | The standard-library docs still describe the old generated gitignore list. |
| [#137](../.scratch/reviews/pr-137.md) | Fix(citations): a cited `page:` is checked against the document it names | 0/2/4 | Browser editor / serve | An already pinned path without page_count can pass page validation silently. |
| [#138](../.scratch/reviews/pr-138.md) | Fix(citations): a malformed .refdes/citations.yaml is a diagnostic, and fetch refuses it (F5) | 0/1/4 | Browser editor / serve | The picker refusal is unreachable after build memoizes an empty source lock. |
| [#139](../.scratch/reviews/pr-139.md) | Say a refused write with one sentence, in both shapes (run-3 N2) | 0/2/3 | CLI | The refusal changelog misstates which commands and output shapes print the new note. |
| [#140](../.scratch/reviews/pr-140.md) | Fix(audit): a deleted kept copy is never `kept` again | 1/0/2 | CLI | The documented missing-copy remedy omits --update, so fetch skips the pinned path and repairs nothing. |
| [#141](../.scratch/reviews/pr-141.md) | Fix(citations): no citation diagnostic prints an absolute path | 0/2/2 | Citations / sources | Two citation diagnostics still expose or describe paths inaccurately. |
| [#142](../.scratch/reviews/pr-142.md) | Test: make the citation path-hygiene tests portable to Windows | 0/1/3 | Tests / CI | A sibling test still pins POSIX strerror wording, leaving the Windows test problem open. |
| [#143](../.scratch/reviews/pr-143.md) | Fix(citations): a truncated section: title now gets the hint it was promised | 0/1/2 | Citations / sources | Short outline titles can outrank a near-exact section spelling in the new hint. |
| [#144](../.scratch/reviews/pr-144.md) | User-simulation release gate, run 4: the e2ca13e..HEAD delta as a user | 0/1/5 | Docs / design | The gate report frames a deliberate exception as a contradiction. |
| [#145](../.scratch/reviews/pr-145.md) | Fix(citations): a malformed page: says what to write instead (F2, F4, F5) | 0/0/2 | Build / rendering | The printed-page remedy also fires for boolean page values. |
| [#146](../.scratch/reviews/pr-146.md) | Fix YAML-ambiguous surrogate keys | 0/3/3 | Seals / history | A checksum-only corruption check misses some reserialized surrogate keys. |
| [#147](../.scratch/reviews/pr-147.md) | Feat(citations): warn on a fetch over 100 MB, and stop audit claiming it checked | 0/0/3 | Citations / sources | Size rounding can make the over-100 MB warning appear to compare equal values. |
| [#148](../.scratch/reviews/pr-148.md) | Feat(ls): a workspace column, only where workspaces: is declared | 0/0/1 | CLI | The ls help omits when the workspace column is suppressed. |
| [#149](../.scratch/reviews/pr-149.md) | Fix(citations): an unreachable source now fails check --refresh (F4) | 0/0/2 | Citations / sources | A scoped check --refresh can fail on an out-of-scope citation. |
| [#150](../.scratch/reviews/pr-150.md) | Feat(former-ids): a retired id resolves -- ls, the item page, the hover (F3.2) | 0/1/2 | VS Code extension | A reused-ID note can say an item is listed above even when the listing is empty. |
| [#151](../.scratch/reviews/pr-151.md) | Fix(keys): keys restore refuses a key the baseline says belongs to another item (F4.2) | 0/1/4 | CLI | Key restore can compare against pre-restore identity and refuse a valid restoration. |
| [#152](../.scratch/reviews/pr-152.md) | Fix(writes): no explicit write traces back on a read-only tree (F1) | 0/2/2 | Explicit writes / read-only trees | The read-only refusal cleanup leaves two explicit-write failure paths. |
| [#153](../.scratch/reviews/pr-153.md) | Fix(config): a key a config file spells twice is a configuration error | 0/1/6 | Keys / links / revise | The duplicate-key loader drops scalar preservation and can traceback on an 11-digit mapping key. |
| [#154](../.scratch/reviews/pr-154.md) | Fix(vscode): id completion replaces what was typed, not VS Code's default word | 0/0/7 | VS Code extension | Completion replaces text only to the cursor, leaving an old suffix when invoked mid-ID. |
| [#155](../.scratch/reviews/pr-155.md) | Test(build): pin one markdown-it parser per build, not one per item | 0/1/3 | Tests / CI | The strikethrough test assertion has a dead half and misses its claimed check. |
| [#156](../.scratch/reviews/pr-156.md) | Docs: write inventory of every file refdes writes, for locking follow-up | 0/1/3 | Docs / design | The write inventory omits former_ids.py, an item-source writer in its highest tier. |
| [#157](../.scratch/reviews/pr-157.md) | Feat(seal): history-backed sealing with legacy-seal markers (living notes H5) | 1/1/3 | Seals / history | Hyphenated prefixes can make reseal drop a history-backed legacy seal record. |
| [#158](../.scratch/reviews/pr-158.md) | Feat(standard): hardware@3's log defaults to sealing: history | 0/0/3 | Core code | A new example cites the wrong line number for its warning. |
| [#159](../.scratch/reviews/pr-159.md) | Docs(gate): user-simulation release gate, run 5 -- the b068f96..3010883 delta as a user | 0/1/1 | Docs / design | The gate log leaves the cause of a refused display-half refresh ambiguous. |
| [#160](../.scratch/reviews/pr-160.md) | Fix(archive-guard): fall back to commit ancestry when the branch name is mangled | 1/3/3 | Paseo archive tooling | The repo hook is stale beside the live Paseo hook; reinstalling it would revert later fail-closed behavior. |
| [#161](../.scratch/reviews/pr-161.md) | Fix(validator): reject a decision option that is not a mapping | 0/0/3 | Build / rendering | Validator and template guards can disagree, converting one bad option into a silent drop. |
| [#162](../.scratch/reviews/pr-162.md) | Lock Tier-A project writes across CLI and serve | 0/1/5 | Browser editor / serve | The new atomic writer gives new files mode 0600 instead of respecting the directory umask. |
| [#163](../.scratch/reviews/pr-163.md) | Fix(revise): refuse a read-only item file that holds only a reference | 1/1/2 | Keys / links / revise | A refused revise can leave an earlier reference file rewritten while claiming rollback. |
| [#164](../.scratch/reviews/pr-164.md) | Docs: record thread preset retirement and log citations | 0/1/1 | Docs / design | The design docs claim a design-debate grouping capability the reviewer could not find in the preset. |
| [#165](../.scratch/reviews/pr-165.md) | Fix(keys,serve): one diagnostic per deleted key; retired ids resolve in the editor API | 0/1/2 | Keys / editor API tests | A deleted-key test passes on unrelated warnings after the warning it claims to test was removed. |
| [#166](../.scratch/reviews/pr-166.md) | Warn when an uncaptured history-backed entry is edited (run-5 B3) | 0/1/4 | Seals / history | The new history warning is absent from the troubleshooting catalogue. |
| [#167](../.scratch/reviews/pr-167.md) | Fix(history): a redaction fingerprint is not a successor key; wait longer for node | 0/2/3 | History / VS Code tests | The VS Code test still uses the same short Node timeout this PR meant to address. |
| [#168](../.scratch/reviews/pr-168.md) | Fix(cli,build): run-5 F4/F5/F7 -- remedy + docs link, honest check --help, checks: unknown keys | 1/1/2 | Build / rendering | The new amends remedy is shown for captured non-log items, where following it causes a build error. |
| [#170](../.scratch/reviews/pr-170.md) | Add optional XLSX calc source reader | 0/1/4 | Browser editor / serve | Eight new Excel tests skip without optional openpyxl; the review reran them with it. |
| [#171](../.scratch/reviews/pr-171.md) | Freeze resolved image search paths on writable loads | 0/1/5 | Build / rendering | Writable load and build each parse pages, so one page diagnostic prints twice. |
| [#172](../.scratch/reviews/pr-172.md) | Archive-guard: allow archive_workspace when its worktree has landed | 0/1/1 | Paseo archive tooling | The archive guard can fail open when a listed workspace has a missing or unreadable cwd. |
| [#173](../.scratch/reviews/pr-173.md) | Archive-guard: archive a worker's workspace, not just its agent | 0/2/3 | Paseo archive tooling | The archive-owner check misses worktree workspaces outside Paseo's default directory. |
| [#174](../.scratch/reviews/pr-174.md) | Archive-guard: an untracked file does not block archiving | 1/2/2 | Paseo archive tooling | Ignoring untracked files in the archive guard can allow never-committed work to be deleted. |
| [#175](../.scratch/reviews/pr-175.md) | Fix(cli): check and build name the sealing opt-back-in overlay (run-5 F3) | 0/2/4 | CLI | The new sealing note contradicts the captured-edit warning and misses subtype opt-ins. |

## Reading this before fix planning

The table is an index into retrospective reports. Use the linked report's reproduction and merge-commit context before deciding whether a finding remains open. In particular, PR 59's HIGH is recorded as later fixed by PR 68; PR 97's HIGH predates its diff; PR 113's HIGH requires the parse guard to fire; and PRs 160/174 are Paseo tooling findings. These distinctions do not change the archived review verdicts.
