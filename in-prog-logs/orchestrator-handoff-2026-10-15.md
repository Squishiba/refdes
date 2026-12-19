# Orchestrator handoff — 2026-10-15

Written by the outgoing Claude orchestrator session (agent `e04cb7e8`) because its context had grown past 150k tokens and was eating Jared's usage limit. Start here, then read only what a task needs.

## Your role, in one paragraph

You orchestrate refdes work through Paseo. You write task files and prompts for Qwen workers (`opencode/qwenlocal/Qwen3.8-Flash-Next`, modeId `build`), verify what they produce, and merge PRs on the standing rule: **every chunk has an APPROVE on the current head, `gh pr checks` exits 0, and the PR is MERGEABLE** (`gh pr merge N --squash --match-head-commit <sha>`, then `git fetch && git merge --ff-only origin/main` in the main checkout). You don't write source code yourself. The Qwen cap is **8 concurrent** (the count includes the plugin's reviewers and Sol's workers): `paseo ls -g | grep -E "running|initializing" | grep -c qwenlocal`. Your memory directory has the standing rules; the ones that bite most are no `git stash`, staging by path, nothing in /tmp, no recursive deletes, asking before killing a possibly-stuck worker, and never putting Jared's work content into a worker prompt.

## Keep usage down (why this handoff exists)

- **Don't react to every notification.** Each one is a full turn at your whole context size. Batch: when several reviews land, gate and merge them in one script (the batched gate below), and dispatch fixes in one turn.
- **Spot-check only what a review can't**, such as a claim that affects Jared's own projects or a design decision. Otherwise trust APPROVE + green CI.
- **Hand fix rounds the reviewer's agent id** and let the worker read the review itself with `paseo logs <id> | grep -v '^\[' | tail -60`. Reviews are NOT posted on GitHub.
- When your own context passes ~150k, write a handoff like this one and stop.

## Coordination with Sol

Sol (Codex, agent **`d86b9967-5a0c-41e5-8635-fca6170fdeaa`**) runs a parallel refdes fix queue, mostly when you're out of usage. The shared state file is **`/home/jorb/work/refdes/.scratch/PROGRESS.md`** (gitignored). Read it before dispatching anything, and update your rows when you claim, open, or merge. Sol pushes his branches as PRs. You review and merge them on the same rule, and he fixes his own CHANGES REQUESTED (tell him the reviewer agent id). His local branches are `fix/*-2026101x`.

## Open right now

| What | State | Next step |
|---|---|---|
| PR #211 W5b plan doc | fix round 5 pushed `20b6abb` (log-only); awaiting re-review of both chunks | merge on 2/2 APPROVE + green |
| PR #226 user-sim run 6a report | fix round pushed `6271bc4`, awaiting re-review | merge on APPROVE + green |
| PR #235 run6a-fixes (B7 decision-retirement hint, B6/F9 list-of-string element validation) | open, awaiting review; B7 message verified by hand (one wording nit: it says `legacy_prefixes: [DEC]` keeps DEC ids warning-free, but v3's `log` doesn't declare it, so the user would add it in refdes-schema.yaml) | review and merge; B7 matters to Jared's work projects (v3-pinned decision items) |
| Plugin TASK-8: one notification per PR head (digest) | DONE, not deployed: typecheck clean, 273/273 tests (verified by the outgoing orchestrator); new `heads-digest.json` state file, `digestTimeoutMinutes` config (default 90); backup in `.scratch/backup-pre-task8/` | deploy, see "Deploying TASK-8" below |
| Sol's #225, #227, #229 | CHANGES REQUESTED, Sol's agents fixing | merge when approved |

Merged during the last session (for orientation): #197 (W5a task pane), #203–#210, #212, #213, #214, #217–#224, #228, #230, #232, #233. Main was `b164df0` at handoff.

## Deploying TASK-8 (the notification digest)

When the worker reports green tests:
1. Check `ls /home/jorb/work/paseo-pr-review-plugin/.scratch/backup-pre-task8/` exists, and read its PROGRESS.md TASK-8 section.
2. **Point the plugin at YOUR agent id.** `~/.paseo/plugin-settings/paseo-pr-review-plugin/notify.json` names the outgoing orchestrator (`e04cb7e8-…`). Set it to your own agent id, or every notification goes to a dead session. This is a reasoned edit to ~/.paseo; mention it to Jared.
3. Reload ONLY when no reviewer is running (`paseo ls -g | grep "Review PR"` shows no running/initializing). Deploy with `paseo plugin reload paseo-pr-review-plugin` (the id is required; the worker's report said bare `paseo plugin reload`, which is incomplete). Then watch `paseo plugin logs paseo-pr-review-plugin` for the "watching N workspace(s)" line.
4. If it misbehaves: restore from the backup dir and reload again.

## Decisions waiting on Jared

1. **W5b plan, Q1–Q10** (PR #211 / `docs/design/thread-workbench-w5b-plan.md` §6). W5b.1 code is HELD until he answers or says "go with the defaults". The defaults are summarized in the doc.
2. **User-sim run 6b B1** (merged report, `in-prog-logs/user-sim-release-gate-run6b.md`): a bare `follows:` is anchored to the thread's current tip on a writable load, so a fork written in one session becomes a chain, and a merge becomes a duplicated self-edge. Options: (a) anchor to the named entry; (b) keep tip-anchoring but refuse or warn on rewiring an edge written in the same load, and never duplicate; (c) docs only. The outgoing recommendation was (b) plus docs. The duplicate self-edge is a bug either way.
3. **Archive guard** (`.claude/hooks/block-unverified-archive.sh`): Jared wanted it to be a reminder, not a block. The classifier refused the edit when I tried, so it's his to make. Until then it blocks every suffixed reviewer worktree (~30 old #197 ones, all verified safe: superseded, patch-equivalent or contained).
4. Two archives the classifier refused: `sweep3-candidate-parts-doc-1`, `sweep3-serve-citations-revise-nits-1` (reviewer worktrees of merged PRs).
5. Whether to add an overnight Paseo heartbeat (notifications have failed to wake an idle Claude orchestrator overnight twice).
6. Gmail, Google Calendar and Google Drive connectors need authorizing in claude.ai.

## Backlog (verify before dispatching; status lines go stale, and G1 found ALL its items already fixed)

- `.scratch/reviews-2026-10-14-findings.md`: run 6a/6b findings. Still open after the in-flight fixes: F10 (the sealing opt-in note on every load), F11 (`standard upgrade` has no `--dry-run`), run-4 F3 (the duplicate-key diagnostic silently repoints references in other files), run-6b F1/F2 (docs don't describe tip-anchoring; no human-facing output prints an item's key).
- `.scratch/reviews-2026-10-10/FOLLOWUPS.md`: the older backlog. The tail sections are the live ones: the #212 lows (an overclaiming changelog, the AST gate missing the attribute form, `build` unpinned for the seal error, `imports.py` raw decode), #210's macOS SO_REUSEADDR option (Linux-only flag?), and the #206/#209 lows.
- Next user-sim run (7) scopes from whatever commit the run 6a/6b reports merged at.

## Mechanics that save time

- Waiters: `.scratch/wait-any-idle.sh <short-ids…>` (exits when any listed agent stops running) and `.scratch/wait-qwen-slot.sh 8` (exits when a Qwen slot frees). Run them with `run_in_background`.
- Batched gate (what I used for several PRs at once): for each PR, find its `Review PR #N` agents in `paseo ls -g`, keep those whose `paseo logs` mention the current head sha, require all of them APPROVE and idle, plus `gh pr checks N` exit 0 and MERGEABLE, then merge one at a time, re-checking mergeable (wait out `UNKNOWN`) between merges.
- OpenCode permission prompts: "external directory" prompts about `../x` paths are usually false positives (it resolves `../` from the worktree root after a `cd` into `.scratch/…`). Read the command: allow it if every path stays in the worktree. Deny anything touching /dev (one worker tried `rm -f /dev/null`), /tmp, or moving files out of the worktree.
- New workers: create a worktree with `create_workspace(isolation: worktree, baseBranch: origin/main)`, copy `.scratch/sweep3/COMMON.txt` into it, write `TASK*.txt`, then `create_agent` with that `workspaceId`.
- The orchestration log is `in-prog-logs/retro-review-current-main-checks-2026-10-06.txt` (append-only, long). Don't read it whole.
