# AgentCoder orchestration status — 2026-10-22

## Current verdict

**Integration/review hold.** The two final Qwen repair branches are committed and clean, but have not been merged or validated together. There has been no install, reload, live AgentCoder pilot, PR, or follow-on todo claim. A green test run on either branch alone is not release readiness.

## Code and evidence

- Final integration clone: `.scratch/agentcoder-final-integrated-20261021`, clean at `122dea6`; it lacks the latest two branch heads.
- One-shot identity branch: `.scratch/agentcoder-one-shot-20261021`, clean at `c7de147`. It replaces reusable daemon `turnId` attribution with a durable run key and caller-supplied canonical message ID. The worker reports strict owner/head-page/ledger checks, journal-before-settle recovery, reviewer registration/refusal handling, and bootstrap gating. Its earlier task log records 569 passing tests; the final revision has **not** passed an independent combined run yet.
- Durable hook-receipt branch: `.scratch/agentcoder-hook-receipt-20261021`, clean at `1b0f753`, based on the earlier one-shot commit. It reports a first-act fsync receipt, a 25-second handoff, a recoverable pump, sequence/compaction and shutdown repairs, and focused-test isolation. The worker reports Node 22 typecheck and 599/599 full tests on its branch.
- Prior integrated code and dry pilot exercised real Git objects, Bubblewrap tests, moved-head revalidation, independent-review decisions, CI, and the report gate. Those checks predate the two final branches and must be rerun after integration.
- A live Paseo 0.11.2 SDK probe verified distinct caller message IDs for two prompts sharing a provider `turnId`. Archived provider-history reconstruction erased those IDs; the implementation must fail closed in that recovery case. The daemon protocol request remains useful for full recovery, but the one-shot path is the candidate plugin-side workaround.

## Live environment

- Correct target: `127.0.0.1:6767`, server `srv_OSprr8n02r8_`, plugin ID `paseo-pr-review-plugin`, source `/home/jorb/work/paseo-pr-review-plugin`. No AgentCoder source has been copied or reloaded there.
- The live settings directory contains a synthetic pending receipt written by an earlier unguarded test. A byte-identical backup is in `.scratch/agentcoder-live-synthetic-receipt-backup-20261021.jsonl`; verify its hash and clean that fixture before installing. The new test guard is intended to prevent recurrence.
- The selective installer `.scratch/agentcoder-deploy-reviewed.py` has passed preview only. It backs up overwritten files and preserves the live `PROGRESS.md`; `--apply` has not run.
- Host-side GitHub authentication for Squishiba worked on the last check. The earlier sandbox invalid-token result was false; recheck at the real PR pilot.

## Gates still required

1. Merge both branch heads in the isolated final clone; resolve `start.ts` behavior, especially receipt pump, one-shot sweep, reviewer wake-up, journal-before-handler, and fail-closed status. Review the exact combined diff and any residuals.
2. Run Node 22 typecheck, all plugin tests with scratch-only test data, and the end-to-end dry pilot on that exact combined tree. Confirm no test touches the live settings.
3. Obtain independent final review of the combined tree and fix any release blockers. Verify the manifest requirement against the live Paseo version and the guarded installer preview.
4. Only then clean the synthetic receipt, install/reload on the correct live daemon, inspect logs, and supervise the real `CHK-ATTR-003` refdes PR pilot. Require confined tests, independent OpenCode Go review, current-head/scope recheck, CI, and a report to the orchestrator before any human merge gate.
5. Start limited Qwen todo tasks only if that pilot works well; claim each in the shared live `PROGRESS.md` using isolated workspaces.

No permission needs to be requested again for install/pilot or the conditional Qwen starts; the user already authorized them. Stop before deployment if combined review finds a fundamental protocol or security blocker.
