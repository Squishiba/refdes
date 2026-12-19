# Orchestrator to-dos (Claude Sonnet 5.5, agent f3993852) -- rewritten 2026-10-19

Baton: ~/.paseo/plugin-settings/paseo-pr-review-plugin/notify.json names f3993852. Sol is a backup, not a parallel
operator. Goal from Jared (2026-10-19): something actually RELEASED by Fri 2026-10-23 (proposed 0.6.0; last tag v0.5.0,
2026-08-21; 349 pending changelog fragments: 213 fixed, 97 added, 23 changed, 16 breaking; hardware@3 still unreleased).

## Merged since 2026-10-17 (so none of these is a to-do)
#324-#326, #327-#339 (fence/loader/init/history fixes, reports), #333 inline calc slice 1, #340 run-12 report,
#341 R12 message fixes, #241 create check-vs-replace, #342 edit check-vs-replace. #240 and #262 closed (superseded).

## In flight right now
- Release gate `release_gate.inline_calc_results` (Qwen c9bbe131, branch feat-inline-calc-release-gate): stale editable
  span fails `refdes release`, sealed/captured exempt (warn only). Review it, check the exemption by hand.
- #269 permission hook (tools/paseo-worker-permissions/, head 634d84d after round 4): the chunk 1/4
  reviewer asked for changes, doc nits only, no security findings; chunks 2-4 had not reported. Earlier, 2 of 3
  chunk reviewers approved 822a100. Open requests are (README says "20 tests" now 21; the log lacks a round-4 section; add the
  pinning case to the README key-case list; document empty-string env override). Send ONE tiny round 5 to worker bbee910,
  then merge on approvals + green CI even if only Low doc nits remain, and tell Jared. Remove 269 from merge-holds first.
  Merging does not install it: INSTALLING is Jared's act (Paseo Settings -> Plugins) and he must create parents.json
  (README has the content).
- Plugin TASK-11 (archive author workspaces after merge; key `archiveAuthorWorkspaces`, default true): built, 331/331 with
  `npm test` (bare `node --test` shows 5 isolation-preload failures, that is expected). NOT deployed. Deploy plan: wait
  for #269 reviews to settle, set `archiveDryRun: true` in reviewers.json, `paseo plugin reload`, read one
  "cleanup: sweep done / would archive" round in ~/.paseo/daemon.log, then set it back to false. Mine to do, not Jared's.

## Started 2026-10-19 (Qwen 8-slot mode)
Release audit refresh (3f607570, PR docs-release-audit-202610), breaking+changed fragment verification (c5e177fc),
#269 round 5 (bbee910: wildcard only as final `*` plus a decision-time symlink-child check, closes chunk 3/4's P1).

## Waiting for a worker (not started)
1. (started, see above) Release-readiness audit refresh.
2. User-sim run 13, the last full pass before the cut (as an author, everything since run 9, inline calc deep).
3. (breaking+changed verification started) Changelog read-through of the `added` fragments and docs, then
   `python release.py cli 0.6.0` as a DRY RUN (by my notes it bumps, folds fragments, rebuilds, validates, stops before
   upload; check `release.py --help` first, never hand-edit the version).
4. Inline calc slice 2 (cross-item/source() inputs into item hashes, HASH_FORMAT bump): decided design, big, risky near a
   release. Recommendation to Jared: do NOT block the release on it (see decisions).

## DECIDED by Jared 2026-10-19 (supersedes the list below where they differ)
1. Do slice 2 and CHANGE the hash format (HASH_FORMAT 6): worker 66f6f57e running; I verify the golden/baseline/seal evidence myself.
2. F12-1: skip spans inside HTML comments. 3. F12-2: no `name :=` requirement; flag the ambiguity loudly instead. 4. F12-3: accept
optional spaces around the result `=` (watch ambiguity). 5. Version 0.6.0, upload Friday. 6. W5b stays out. Grammar worker prompt:
.scratch/qwen-grammar-f12.txt (launch when a worker slot frees; max 6 workers).

## (older) Needs a decision from Jared (I give a recommendation, he decides)
1. Ship inline calc without slice 2 (documented limit: editing a value a span reads from another item does not mark it
   stale yet)? Recommended: yes.
2. F12-1 span inside an HTML comment is validated: recommend skip spans in HTML comments like fences.
3. F12-2 filename containing `:=` (`src=a:=b.csv`) trips the grammar: recommend a code span only counts as inline calc
   when it starts with `name :=`.
4. F12-3 tight `|V=4 V` separator rejected with the misleading "stored result missing": recommend accept optional spaces,
   at minimum fix the message. (2-4 are from the report titles; re-read docs/design + the run-12 report sections 2.3-2.5
   before sending the worker.) Each is a parser change: needs my adversarial probe + fuzz before merging.
5. Version number 0.6.0 (16 breaking fragments) and who cuts what: Jared uploads to PyPI (token is his); the VS Code
   extension is a separate web upload (Marketplace) if he wants it updated.
6. Thread-workbench W5b (ticks -> draft continuation) is blocked on his Q1-Q10 in
   docs/design/thread-workbench-w5b-plan.md. Not release-critical: recommend leave out of this release.

## Needs Jared's hands
- Install the hook (#269) and create parents.json, after the merge. Marketplace/PyPI uploads.
- Look at the leftovers I could not archive (guard refuses, nothing to lose is not proven): old `review/*` and
  `fix/editor-create-lost-update-*-N` worktrees with unpushed commits and no PR (list: .scratch/cleanup/report.tsv),
  #240's workspace (kept on purpose), #262's workspace (closed unmerged, replaced by #328).

## Not release blockers / later
Inline calc fill command, editor support, solving (range symbol decided); form-ingestion (parked, no slices scoped);
#337 cosmetic nit (did not reproduce in run 12); #330 reviewer note; #269 follow-up lows (log a line when parents.json is
missing/unparseable); vocabulary-review proposals (re-check `git log` before calling any open; P2 has a recorded hold).

## Week plan
Mon-Tue: finish in-flight, get decisions 1-5, freeze features. Wed: run 13, audit, changelog read-through. Thu: fix what
they find, dry-run `release.py cli 0.6.0`. Fri: Jared uploads.

## Operating notes
- Archive a PR's workspaces right after merging it (memory archive-after-merge); plugin TASK-11 will automate this once deployed.
- Merge gate: `.scratch/gate-merge.sh PR:reviewerId`; holds in .scratch/merge-holds.txt (now only the 269 line).
- Qwen cap: Jared lifted the temporary 3-at-a-time limit on 2026-10-19; back to the normal 200k context + 8 slots. Workers
  <= 6 so reviews keep >= 2 slots (memory qwen-server-8x200k); check `paseo ls -g`, do not hardcode.
- Stuck agents are almost always a pending permission: `paseo permit ls`. Approve only
  /home/jorb/.paseo/worktrees/16msma8v/<specific path> and the refdes checkout; deny the broad worktrees globs and
  /home/jorb/.paseo/*. Watcher: `.scratch/wait-idle-or-perm.sh <ids>` with run_in_background (never a bare `&`, never
  pkill -f on a loose pattern); `IGNORE_AGENTS=<id>` skips an unrelated agent's prompts.
- Parser/loader/history changes: adversarial multi-item probe + differential fuzz (.scratch/x1probe/fuzz2.py) before merge.
- Reviewers: paid Go models were capped until ~10-19; free mimo/glm run one at a time. Reviewers sometimes stop before
  writing the verdict line: read the agent and nudge with paseo send.
- #269 round 5 (head 2dd8b18): my own probe with the REAL fs resolver and real symlinks: `<dir>/*` with an escaping direct child,
  dangling child, `**`, mid-path `*`, `a*b`, glob metachars, backslash, `$` all pending; `ok/*`, plain files allowed. Residual
  (documented, not closed): `T/*` is allowed when T has a REAL subdirectory containing an escaping symlink; whether OpenCode's `*`
  crosses `/` is unverified (my recollection: it does, `*` -> `.*`; opencode is a compiled binary under ~/.local/agents). Accepted
  risk class: auto-approval only for dispatched workers on a single-user box; tell Jared in the merge note.
- Idea from Jared 2026-10-19 (not started): permission classifier + a cheap manager model. My reply: keep the classifier
  rule-based (the #269 hook), add a deny-and-redirect rule for the broad worktrees glob; a Qwen "manager" runs the mechanical
  loop from a written runbook + queue file, escalating to me. Waiting for his go; write the runbook after the release week settles.
