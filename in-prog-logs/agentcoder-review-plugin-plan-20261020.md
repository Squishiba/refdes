# AgentCoder workflow inside the Paseo PR review plugin

Status: isolated Qwen prototype at `3ac91a4` in
`.scratch/agentcoder-plugin-impl-20261020`; not installed or reloaded. The
live plugin, configuration, and permissions remain unchanged. The prototype
has no approved restricted test runner, so executable test phases stop and
report a blocker. Independent review still holds the workflow for three
liveness and provenance gaps: a full reviewer queue can leave its review plan
empty, a failed bootstrap can lose a one-shot turn, and a partial provenance
file write can erase reviewer attribution. The original author is repairing
these; a separate isolated Qwen pass is building a confined runner.

## Evidence and boundary

- The existing local plugin is `/home/jorb/work/paseo-pr-review-plugin/`.
  `index.server.ts` subscribes to workspace updates and `agent.turn_ended`;
  `server/review.ts` spawns isolated PR reviewers, rotates models, and keeps a
  queue. `server/notify.ts` buffers reports until the orchestrator is idle.
  `server/rereview.ts` shows how to expose a schema-validated RPC. The plugin
  is enabled in the local daemon config. The CLI currently reports its daemon
  unavailable, so this plan does not claim a live reload was verified.
- Current Paseo plugin reference documents `server.on`, plugin RPCs,
  `client.addSlashCommand`, and SDK `agents.create`/worktree targets. Local
  `@getpaseo/client` types include `worktree: { mode: "branch-off", newBranch,
  base }` and `mode: "checkout-pr"`.
- Pilot #347: a blind Qwen test designer produced 18 tests, old base 8 pass /
  10 expected-red. On #347 head 8c57eb7, first run was 10 pass / 8 fail;
  three failures were test-oracle bugs. After a test-only correction, 13 pass /
  5 fail: three #347 span dependency/expansion cases and two cases for the
  separate #345 gate. The #347 author later adapted the suite to its stated
  whole-RHS contract; 16 passed and two #345 integration cases were skipped.
  A later review found that their skip predicate would never activate after
  #345 merges; the #347 author is correcting it. This was a mid-flight pilot,
  not a controlled comparison. The workflow must validate tests and track cross-PR
  dependencies; raw red counts are not a product verdict.

## One start action

Add `agentcoder.start` RPC in this plugin and a `/agentcoder <plan-path>`
client slash command or Command Center action that calls it. The orchestrator
submits one reviewed task specification, not a free-form shell command:

```
task_id, repo_cwd, base_sha, lane, contract_paths,
acceptance_notes, allowed_code_paths, allowed_test_paths,
dependencies: [{pr, required_head}], max_rounds: 2
```

The plugin validates the repo/paths, resolves the exact base SHA, checks the
task is not already active, counts all running Qwens against the global cap
of eight, and records the job before spawning anything. It leaves at least
one Qwen slot free for unrelated urgent work. A duplicate start returns the
existing job ID.

## State machine

```
START → coder + blind test designer (two isolated branches at base_sha)
      → test commit frozen → independent test reviewer
      → deterministic base/candidate test run → coder fix round
      → PR opened → existing plugin's independent PR review
      → orchestrator report
```

1. **Parallel creation.** Use SDK `agents.create` with two `branch-off`
   worktrees at the same SHA. Both see the public contract; the tester's
   prompt excludes the coder branch, diff, logs, and PR. Distinct labels
   (`agentcoder.job`, `agentcoder.role`) make turn events unambiguous.
   Worktree separation is procedural independence, not a security boundary.
2. **Test artifact.** Designer commits only tests, fixture, case matrix, and
   a capped progress log. Each case names the requirement, expected old-base
   result, and target behavior. The plugin freezes the test commit SHA and
   checks changed paths against the task's allowlist.
3. **Test review.** Spawn a non-Qwen reviewer from the existing reviewer pool
   in a checkout of the test commit. It checks assertions and helpers against
   the written contract and real CLI, verifies green controls and intended
   old-base reds, and flags tests that accidentally target another PR. A
   `CHANGES REQUESTED` result goes back to the test designer, at most two
   rounds; unresolved disagreement escalates to the orchestrator. This is
   independent of the later code review.
4. **Deterministic executor.** Run only a fixed argv template such as
   `python -m pytest -q <validated-test-file>`, never a model-authored shell
   script. Capture command, source SHA, test SHA, exit, per-test outcomes, and
   full output in a job artifact. Run against exact old base and candidate
   heads. Reject an unexpected old-base failure or a control regression.
   Tests are executable code, so a worktree alone does not sandbox them;
  deployment must use an approved restricted runner or the existing agent
  permission boundary. No plugin-side unrestricted test execution.
`bwrap` is installed locally, but a feasibility probe with `--unshare-net`
failed under this session's sandbox (`NETLINK_ROUTE: Operation not
permitted`); this is not an approved runner or evidence of isolation.

Candidate runner follow-up: the host-side Bubblewrap probe below the session
sandbox succeeded with `--unshare-all`; it showed different network and mount
namespace IDs, no visible home secrets, read-only `/work`, and writable private
`/tmp`. A production pass should use a fixed absolute Bubblewrap binary and
fixed argv, clear the environment, mount only system runtime/virtualenv and
the materialized test tree read-only, use private `/tmp`/`/proc`/`/dev`, bound
time/output/memory/process count, and fail closed when any mount or namespace
setup fails. It must include negative tests for secret reads, network access,
host writes, symlink escapes, timeouts, and process spawning, and positive
tests for a real narrow refdes test. The daemon's ability to use this profile
must be checked before wiring it; the small host-side probe is insufficient.
The follow-up probe also succeeded with explicit user isolation, UID/GID
65534, all capabilities dropped, nested user namespaces disabled, a new
session, a 64 MiB private `/tmp`, and `prlimit` bounds on CPU, address space,
processes, open files, and file size; the scratch pytest case passed. These
observations make a confined runner plausible, but do not replace its
adversarial tests or a live-daemon check.
5. **Coder round.** Give the coder only the reviewed, frozen tests and their
   observed results. Keep dependency tests tagged `blocked_by` until their
   prerequisite PR is in the candidate tree. Limit automatic fix rounds to
   two; never silently loosen or rewrite acceptance criteria.
6. **Code review.** Once tests and scoped checks pass, the coder opens a PR.
   The current `server/review.ts` path reviews that PR at its current head.
   The workflow waits for every chunk's current-head verdict and CI status;
   a new push invalidates the previous review. It does not self-review.
7. **Report.** Reuse the existing idle-safe `server/notify.ts` outbox. Send
   the orchestrator the job ID; base/test/code SHAs; green controls and
   intended reds; candidate results; test-review and PR-review verdicts;
   dependencies, unresolved findings, CI, and exact artifact paths. Report
   `ready for human gate` or `escalated`, never `merged` by inference.

## Persistence and limits

- Add `server/agentcoder/` for orchestration/runner/ledger and
  `shared/agentcoder.ts` for validated contracts. Keep `review.ts`'s PR
  queue and `reviewed.json` independent; key new state by job ID and phase
  plus exact artifact SHA. Atomically write state in the plugin data dir.
- Rehydrate on plugin reload and reconcile each recorded agent, test commit,
  and PR head before acting. `agent.turn_ended` advances only agents whose
  ID and role are in this ledger. Errors, quota failures, permission prompts,
  conflicting worktrees, stale SHAs, red CI, and missing verdicts pause the
  job and notify the orchestrator. Never auto-approve permissions.
- The workflow never edits merge holds, never merges, never deploys, and
  never changes the security-sensitive #269 permission hook. The existing
  human/orchestrator merge gate stays authoritative.

## Implementation order and acceptance

1. Add pure state transitions and persisted ledger with restart/idempotency
   tests. No agent spawning yet.
2. Add the start RPC/UI command and two isolated spawns, with global Qwen cap
   accounting and a path-confined task specification.
3. Add test-review routing and fixed-command executor; prove the pilot's
   three false test failures are caught before coder notification.
4. Connect coder follow-up, existing PR review, and idle-safe summary.
5. Typecheck and test plugin source; dry-run one scratch-repo job through
   restart, stale-head, reviewer-change, permission, and quota cases. Reload
   the existing plugin only after the dry run is reviewable.

Success measure: for several comparable Qwen tasks, record the fraction of
independent tests found invalid, product defects found before PR review,
review rounds, elapsed time, and model usage. Compare with the current manual
workflow before expanding beyond a small opt-in pilot.

Implementation handoff: the prototype workspace is a copy of the installed
plugin source with its own git baseline. At `e36b787`, typecheck and all 428
plugin tests pass under cached Node 22 when run outside this session's
nested-process restriction. Inside this session's sandbox, the pre-existing
`server/recovery.test.ts` fake `gh` recheck fails on both `e36b787` and the
untouched `e7c7669` snapshot because spawning its nested Node child returns
`EPERM`; that is an environment restriction, not evidence of a prototype
regression. The system Node 20 cannot load `.ts` tests directly. A scratch
pilot (`.scratch/agentcoder-plugin-impl-20261020/.scratch/agentcoder-pilot.mjs`)
used real Git base and test commits, simulated the coder/designer/reviewer
turns, persisted the ledger, then reloaded it: the job ended `escalated` at
the executor checkpoint, sent one report, and ran zero generated tests. Its
first attempt hit the same nested-process `EPERM` restriction; the isolated
run completed when the sandbox allowed Git subprocesses. This pilot proves
the stop point and persistence, not live daemon wiring or test correctness.
The new independent review found that reviewer-ledger entries are removed
before AgentCoder reads their head provenance, that readiness can use stale
PR-head or CI data, and that a failed bootstrap can drop an event. These are
held for repair and re-review before any install. The first opt-in live pilot
can stop at an explicit manual test-execution checkpoint; full automation requires
a genuinely restricted runner for model-authored tests. Docker's daemon socket
is unavailable from this sandbox and an earlier `bwrap --unshare-net` probe
failed. A later Bubblewrap feasibility check outside this session's process
sandbox succeeded with `--unshare-all`, cleared environment, only `/usr`,
libraries, and the Python virtualenv mounted read-only, a scratch project
mounted read-only at `/work`, private `/tmp`/`/proc`/`/dev`, and no host home
mount. It ran one harmless scratch pytest case and could not see
`/home/jorb/.ssh` or the main checkout. This establishes a candidate
confinement mechanism, not an approved production runner: the daemon wiring,
resource limits, negative isolation tests, and artifact transfer still need
design and review. No live-plugin reload yet.
