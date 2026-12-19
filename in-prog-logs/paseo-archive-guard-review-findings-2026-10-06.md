# Paseo archive-guard review findings — 2026-10-06

Consolidation of the four PR reviews in this series that concern the Paseo
archive-guard hook (`tools/archive-guard/block-unverified-archive.sh`),
extracted from the same 2026-10-05 review index as the refdes inventory.

**This is a different project.** The archive guard is a Paseo workflow
add-on, not a refdes feature; it shares only a repository. It gets its own
document because its severity, blast radius, and fix order are unrelated to
refdes's. Nothing here appears in
`in-prog-logs/retro-review-grouped-findings-2026-10-06.md` except a counting
row.

| PR | H | M | L | Total |
|---|---:|---:|---:|---:|
| [#160](#pr-160) | 1 | 3 | 3 | 7 |
| [#172](#pr-172) | 0 | 1 | 1 | 2 |
| [#173](#pr-173) | 0 | 2 | 3 | 5 |
| [#174](#pr-174) | 1 | 2 | 2 | 5 |
| **Total** | **2** | **8** | **9** | **19** |

## The two HIGHs are both about drift, and one is an accepted decision

**PR 160 — the tracked hook is a stale fork of the live one.** Installing
the file this PR adds would revert two later behaviours: workspace-archive
denial and the untracked-file dirty check. The review notes the drift
post-dates the PR, so the diff was not wrong when written, and that both
reverts fail closed rather than losing data. But nothing in the repository
records which copy is live, which is the actual defect: there is no install
step, no version marker, and no drift check between the repo copy and the
deployed copy.

**PR 174 — the dirty check no longer sees untracked files.** `--untracked-files=no`
means never-committed new files cannot block an archive, so a sweep can
delete exactly the uncommitted work the guard exists to protect. This one is
an explicit owner decision — "an untracked file is not a reason to refuse" —
and the review treats it as intentional while flagging the un-addressed
residual risk. **It should be re-confirmed with the owner rather than
treated as a bug**, because if the decision stands, PR 160's second revert
was correct and this is intended behaviour, not data loss.

That dependency is the single most important thing in this document: **PR 174's
HIGH and PR 160's HIGH are not independent.** Read together they say the
guard's core invariant is undecided.

## Findings by PR

<a id="pr-160"></a>

### PR #160 — Fix(archive-guard): fall back to commit ancestry when the branch name is mangled

1 HIGH · 3 MEDIUM · 3 LOW

- **HIGH** — The file this PR adds is already a stale fork of the live hook; installing it would silently revert two later behaviours (workspace-archive denial, untracked-file dirty check)
- **MEDIUM** — The body's conformance evidence for the live hook no longer reproduces (10/4 not 11/3), and the suite's `paseo` stub can't produce it (only implements `inspect`)
- **MEDIUM** — Nothing runs the 14-case suite — no workflow, pytest wrapper, Makefile, or AGENTS.md mention, so it only runs when a human remembers
- **MEDIUM** — The fix may not close the cited incident: a detached HEAD is denied before the ancestry fallback, yet the PR describes the denial as a mangled branch name
- **LOW** — Past the 200-PR limit the final deny message falsely states no PR was ever opened for the branch
- **LOW** — The allow log names a PR number only in the non-interesting case; the ancestor case logs least
- **LOW** — The fetch is capped in count (`--limit 200`), not in time — a full untimed `git fetch` on the user's critical path

<a id="pr-172"></a>

### PR #172 — Archive-guard: allow archive_workspace when its worktree has landed

0 HIGH · 1 MEDIUM · 1 LOW

- **MEDIUM** — The "absent ⇒ allow" branch fails open when a workspace *is* listed but its `cwd` is missing/null, or the listing is transiently empty
- **LOW** — The refactor silently rewrote agent deny messages, dropping the `paseo logs <agent>` pointers that told operators what the worker was doing

<a id="pr-173"></a>

### PR #173 — Archive-guard: archive a worker's workspace, not just its agent

0 HIGH · 2 MEDIUM · 3 LOW

- **MEDIUM** — Owner check is gated on `~/.paseo/worktrees/*`, so worktree-isolated workspaces elsewhere leak their workspace record when the agent is archived
- **MEDIUM** — Header comment and deny messages still assert the delayed-deletion sweep model this PR declares wrong; the dirty deny runs before the redirect
- **LOW** — The `ws_cwd` lookup lost its explicit fail-closed deny; a jq failure now kills the hook nonzero-but-not-2, which is non-blocking
- **LOW** — The redirect message interpolates a space-joined owner list, so two workspaces sharing a cwd yield an invalid `archive_workspace` call
- **LOW** — The diff adds a second, unreachable `exit 0` — dead code, listed only because it is a merge artifact

<a id="pr-174"></a>

### PR #174 — Archive-guard: an untracked file does not block archiving

1 HIGH · 2 MEDIUM · 2 LOW

- **HIGH** — The loosened dirty check (`--untracked-files=no`) makes the guard blind to never-committed new files, so the sweep deletes exactly the work the guard exists to prevent
- **MEDIUM** — The header still declares "clean AND landed" grounded in the lost-uncommitted-work incident, an invariant the code no longer implements
- **MEDIUM** — The guard's 31-case shell suite is not run by CI and no pytest module references it, so this behaviour has no automated coverage
- **LOW** — The repo copy of the hook is not the deployed copy; there is no install step, version marker, or drift check between them
- **LOW** — The deny message still says "has uncommitted changes … Check `git -C $cwd status`" for a check that ignores the entries that command prints

## Cross-cutting issues

Three of the four PRs leave the same structural gap, which is why the
findings cluster the way they do:

1. **The suite is not run by anything.** PRs 160, 173 and 174 each note
   that the 14/30/31-case shell suite has no CI trigger, no pytest wrapper,
   and no Makefile entry. The reviews could not execute it either — the
   reviewer's shell allowlist refused `.sh` and `bash` — so every conformance
   claim about this hook is unverified by execution and rests on static
   reading alone.
2. **Documentation drifts behind the code.** The header comment and deny
   messages assert the delayed-deletion sweep model that PR 173's own body
   declares wrong (173 M2), and PR 174 leaves the "clean AND landed"
   invariant declared after the code stopped implementing it (174 M2).
3. **Fail-open paths.** PR 172's MEDIUM is a latent fail-open when a
   workspace is listed but its `cwd` is null; PR 173's LOW 3 is the
   reverse — a `jq` failure now kills the hook nonzero-but-not-2, which is
   non-blocking. Both are about what happens when a lookup degrades, and
   neither has a test.

## What I did not do

- No finding was verified against the live hook. The repo copy and the
  deployed copy are known to differ (160 HIGH), so reading the repo file
  would tell you about the wrong script.
- Nothing was fixed and no hook file was modified.
- PR 174's HIGH is recorded as an owner decision to confirm, not as a bug
  to fix. That framing is the reviewer's and should be checked before
  anyone acts on it.

## Where the evidence is

- Reports: `/home/jorb/work/refdes/.scratch/reviews/pr-{160,172,173,174}.md`
- Index: `/home/jorb/work/refdes/in-prog-logs/retro-review-consolidated-2026-10-05.md`
