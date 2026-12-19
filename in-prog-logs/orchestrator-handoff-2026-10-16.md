# Orchestrator handoff — 2026-10-16 (evening)

Written by the outgoing Claude orchestrator (Opus 5.5, agent `0e808408-2849-490c-b5ff-e470949cd032`) at ~21:45Z, because Jared is moving the orchestrator to Sonnet. The 2026-10-15 handoff (`in-prog-logs/orchestrator-handoff-2026-10-15.md`) still describes the role, the merge rule, Sol coordination and the mechanics. Read its "Your role", "Keep usage down" and "Mechanics" sections. This file supersedes its "Open right now", "Decisions" and "Backlog" sections.

## First three things to do

1. **Take the baton.** Write your own agent id into `~/.paseo/plugin-settings/paseo-pr-review-plugin/notify.json` (`{ "agentId": "<you>" }`). Update lines 1-2 of `.scratch/PROGRESS.md` (the ORCHESTRATOR line). If Codex is back (it was out until ~19:00Z), tell Sol (`d86b9967-5a0c-41e5-8635-fca6170fdeaa`). It currently names `0e808408` (me). If you don't change it, every review notification goes to a dead session.
2. **Arm the permission watcher.** Run `.scratch/wait-idle-or-perm.sh > .scratch/waiter-last2.txt; cat .scratch/waiter-last2.txt` with `run_in_background`, and re-arm it every time it fires. Plugin reviewers' prompts never notify you otherwise.
3. **Read `.scratch/merge-holds.txt`** before merging anything. `.scratch/gate-merge.sh PR:reviewerId[,…]` enforces it.

## State at handoff

- **main** = `18c5d75` (#322). Every PR from today's queue is merged except the held ones below.
- **Qwen workers running: 0.** The ready backlog is empty (see "Backlog").
- **Open PRs:** only held ones: #323, #250, #269, #262, #240, #241, #244, #253. No PR is mid-review or mid-fix in the Claude lane.

### Merged today (for orientation)
#268, #273, #274, #276, #277, #280, #281, #283, #285–#296, #298–#322 (Sol merged several while covering 14:33–~18:25Z; his notes are in `in-prog-logs/orchestrator-cover-20261016-sol.txt`). Highlights:
- **Every page in `docs/` and `README.md`** has been checked against the running tool. `standard-library.md` was the last, in #316.
- **Every `docs/design/*.md`**: status lines audited (#303/#307/#308/#310 for backlog.md, #311/#313/#314/#317/#318/#320 for the rest). Deliberately skipped, because those directions are still Jared's: `vocabulary-review`, `living-notes`, `living-notes-plan`, `thread-workbench-w5b-plan`.
- **User-sim runs 8a (#309), 8b (#299) and 9 (#321).** All the fixes they checked held. Run 9's R9-F1 is fixed in #322 (a body ```yaml fence declaring a field of the item's type now warns). R9-F3 (create-preview with an unregistered workspace, API-only nit) went to Sol's serve lane.

## Held PRs (`.scratch/merge-holds.txt`)

| PR | Why held | What unblocks it |
|---|---|---|
| #323 | APPROVED (Qwen `99ae8759` on `9cffe76`). R9-F4 `#calc:<name>` hint, plus R9-F2: `history.semantic_payload` strips calc-fence `id=` labels. Unlabelled items hash byte-identically. Entries captured *with* a labelled fence get one warning-only "edited after captured" after upgrade, cleared by `refdes history capture`. | Jared's OK (he uses refdes at work). Then remove its line from merge-holds and gate it. |
| #250 | Calc design doc. The review loop didn't converge, so the remaining gaps are recorded as open questions Q1–Q17. | Jared's answers. He has calc thoughts pending. |
| #269 | Sol's permission auto-approval hook. Security-sensitive, and it ignores directory scope. | Jared's OK on the approach, plus Sol. |
| #262 | Sol's gitignore-glob init fix; 3 rounds didn't converge. | Sol's redesign. |
| #240, #241 | Sol's serve lane, design not converging. | Sol. |
| #244, #253 | Sol's lane, no complete current-head verdict set (see Sol's cover note). | Sol. |

## Decisions waiting on Jared

1. **#323**, above.
2. **#250 calc design** (Q1–Q17), and his calc thoughts.
3. **#297's question:** a `rejected` component's `satisfies:` still moves its target to `claimed`, by design (candidate-parts §5.3 plus a pinned test). Should rejected count for nothing instead? #297 merged as no-change.
4. **`ls --workspace <unknown name>`** prints "no items match" (documented) instead of erroring. #305 left it alone as a design change.
5. **W5b Q1–Q10** and **user-sim run 6b B1** (unchanged; see the 10-15 handoff).
6. **#269** approach.
7. **Global OpenCode config:** to stop workers' "external directory" prompts, add `"permission": {"external_directory": {"/home/jorb/.paseo/worktrees": "allow", "/home/jorb/.paseo/worktrees/*": "allow"}}` to `~/.config/opencode/opencode.jsonc`, then restart Paseo's `opencode serve` when idle. The classifier blocked me from making this edit; Jared may have done it himself. Backup: `.scratch/opencode-perm/`.
8. Gmail/Calendar/Drive connector auth; the archive-guard hook (both unchanged).

## Reviewer setup (changed today; details in memory `pr-reviewer-rotation`)

- **OpenCode Go hit its WEEKLY cap** at ~12:41Z (~$17 of 7-day spend; Kimi's design doc was $7.72 of it). It resets around 2026-10-19 ~00:00Z. Until then each review stalls about 2 min per Go model, then falls back to Qwen.
- `reviewers.json`: the five flash Go models plus Qwen. **Luna (codex) was added and then removed:** Codex ran out of usage, and Jared said to keep it off. `maxConcurrent: 8`.
- **Slot split:** Qwen workers ≤6, so reviews get at least 2 Qwen slots (PROGRESS.md line 3). `fixround.sh` gates fix-round wakes at 7 (`SLOTS` env).
- Plugin code change: `server/review.ts` spawns `codex/*` reviewers with `modeId: "full-access"`, because Codex's default and `auto-review` modes prompted on every `gh` call. Backup: `.scratch/plugin-review.ts.pre-codex-mode.bak`. It's harmless while no codex model is in the rotation.
- `.scratch/codex-reviewer-approver.sh` auto-allows CodexBash prompts from codex reviewers. **It's not running and not needed** while Luna is out.

## Backlog (verify before dispatching)

Nothing is ready to start. Possible next work, if Jared doesn't point elsewhere:
- **Once #323 is decided:** nothing else depends on it.
- **The next user-sim run (10):** scope it from `12bbf6b..main` (code changes: #322, plus #323 if merged).
- **Sol's lane** (serve/edit.py, textio.py, links.js, drafts.js): R9-F3; the held PRs above.
- **Small leftovers** noted by reviewers: a Coverage docstring count drift (#312 reviewer), and run 8a F2/F3 (method notes, not product bugs).

## Things that bit today

- **Session restarts kill background helpers** (the watcher, the auto-approver). Re-arm them on resume.
- **`gate-merge.sh` in a loop with a grep filter** hid all its output, then stalled on an already-merged PR. Gate PRs one at a time, or without the filter.
- **Reviews from sandboxed reviewers** (Codex default mode) produced bogus CHANGES REQUESTED, because they couldn't reach GitHub or localhost. Re-trigger by merging origin/main into the PR branch and pushing.
- **The shared venv** (`/home/jorb/work/venv-refdes`) still points at the main checkout's `src/` (verified 18:38Z). Reviewers sometimes ask to read its site-packages; read-only is fine.
