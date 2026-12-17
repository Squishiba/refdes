Status: Decided — implementing (phases 1-4 landed: engine mint, links and
history, editor continue, surfaces/docs/redirect stubs; phase 5 verification
is the integration run). The owner (Jared, 2026-12) overruled the
id-less-continuation rule this repo has shipped since threads.md §2:

> "refdes deliberately leaves follow-on log entries id-less and identifies them
> by surrogate key. That is WRONG. Every follow-on log entry gets a sequential
> display ID (LOG-002, LOG-003, ...), allocated on continuation; surrogate keys
> stay the stable identity underneath."

This designs *how*. It supersedes `docs/design/threads.md` §2's "permanently
id-less" rule (`docs/design/threads.md:381-405`) and the rows depending on it —
`docs/design/living-notes.md:178` ("id-less entries need their surrogate key")
and `:208-209` ("An id-less entry is addressed by its already-required key, not
its absent display ID"). Keys keep every job keys.md gives them; ids stop being
optional on continuations.

The state today, verified by running (probe at `.scratch/probe-ids`,
hardware@3): an entry with `follows:` and no `id:` is a real project member
(`src/refdes/parse.py:2014-2025`), is minted a key, anchors to a **bare key**,
prints a blank ID column in `refdes ls`, labels the thread
`LOG-001 -> bk8059gzh97`, is announced `captured LOG-001: bk8059gzh97 now
follows it`, is `""` in `index`'s `items[].id`, mints no ledger (no
`.refdes/ids.yaml` exists), and draws **zero** diagnostics — `refdes check` →
`2 items, 0 errors, 0 warnings`; `refdes id` → `no items are missing an id`.

## 1. The rule

**Every local entry declaring a non-empty `follows:` with no `id:` gets a display
id from its type's prefix series.** The predicate is exactly the one
`parse.load_items()` already uses to decide "not pending"
(`src/refdes/parse.py:2023`), so minting and the pending rule stay one rule. It
is type-agnostic for that rule's own reason (`src/refdes/parse.py:1998-2006`):
it fires on whatever schema declares `follows:`, in the bundled standard the
`log` type (`src/refdes/standards/hardware/v3/base.yaml:305`) — and minting
every `follows:`-declaring type, a project's own included, is decided (§7.3).

Nothing with an id is ever renumbered, renamed, or "improved" — the `refdes id`
posture word for word (`src/refdes/ids.py:563`: "the same 'yell, don't rewrite'
posture as everything else that touches id identity"; a colliding explicit
override is refused, never renumbered, `:265-268`; a prefix mismatch warns, never
rewrites, `:322-331`).

## 2. The allocation point

**A new step in the writable load, between key minting and link expansion**:
`ids.mint_continuations(project, write=write)` in `src/refdes/loader.py`, placed
after `keys_mod.mint_missing()` + its reparse (`src/refdes/loader.py:112-115`)
and before `links_mod.expand_missing()` (`src/refdes/loader.py:129`) and
`anchor_follows()` (`src/refdes/loader.py:150`).

Why there:

- It inserts an `id:` line, so it needs the reparse-after discipline
  `mint_missing()` already forces (`src/refdes/loader.py:112-115`), on freshly
  reparsed positions.
- It must precede `anchor_follows()` so a minted tip can be named by a full
  `DISPLAY-ID@key` composite: `composite_for()` needs **both** halves
  (`src/refdes/links.py:312-320`), and the anchor writes `tip.id@tip.key` only
  when the tip has an id, else the bare key (`src/refdes/links.py:749-751`).
- It must follow key minting, since a composite needs the target's key
  (`src/refdes/keys.py:795-811`).

**Prefix and number.** `ids.prefix_for()` — the file's `defaults: {prefix:}` hint
else the type prefix (`src/refdes/ids.py:211-222`; `LOG` for the bundled `log`,
`base.yaml:282-283`) — formatted at `project.id_width` by `format_id()`
(`:225-230`), numbered from the **same** `high_water()` dict `refdes id` uses
(`:158-177`), so a continuation of `LOG-001` is `LOG-002` — the project's
series, no thread-local counter.

**One lock.** Every writable load already runs inside `project_write_lock`, taken
*before* the load so "ID planning must see the ledger left by the previous
process" (`src/refdes/cli.py:4298-4308`); `reserve_id()` (`src/refdes/ids.py:301-319`)
re-enters it. No new lock — and the mint is no key-style freebie: it burns a
ledger number, accepted (§7.1): continuation ids mint through the normal
`.refdes/ids.yaml` ledger, never-reuse stands.

**Idempotence.** Candidates are "no `id:`", so a minted entry leaves the set next
load; one `marks` dict hands out distinct numbers with `ids._allocate_locked()`'s
two-pass discipline (`src/refdes/ids.py:553-602`) and bottom-up write-back
(`:607-661`). A refused write is not an allocation and is not reserved
(`:612-689`); the file lands in `load_writes.blocked`.

**Read-only runs.** Gated with the load's other writers (`_writes_allowed()`,
`src/refdes/cli.py:91-96`), reporting one `info` line in
`keys._report_missing()`'s shape (`src/refdes/keys.py:854-862`); a writable load
extends the notice it already prints for keys (`(minted 2 key(s) and rewrote 1
reference(s) while loading)`, observed; `src/refdes/cli.py:150-235`) with a
`minted_ids` count (`src/refdes/model.py:920-960`).

**Refusals (yell).** A build-sealed append-only entry that already has a seal
stays id-less and gets a warning, as the anchor pass leaves a bare `follows:`
alone today (`src/refdes/links.py:720-730`) — the bundled `log` is
`sealing: history` (`base.yaml:290`), where `is_sealed()` is always False
(`src/refdes/seal.py:407-422`), so this fires only on a project opting a
`follows:` type into build sealing — and §7.3 confirms exactly that scope: custom
`follows:` types are minted, and `sealing: build` gets this refuse-and-warn
rule. A flow-style entry the writer cannot insert into is refused with the keys
mint's own error (`src/refdes/keys.py:757-780`); imported items are never
candidates (`src/refdes/serve/edit.py:2469-2470` posture).

**Editor-created continuations** already mint: `POST /api/item/<ref>/continue`
plans the successor's id, writes, reserves, and captures the predecessor in one
locked transaction with rollback (`src/refdes/serve/edit.py:2543-2547`,
`:2567-2573`, `:2638-2681`). It keeps. What it gains: mint a **tip** with no id
in that same transaction before composing, replacing today's refusal
(`:2551-2560`) — closing run-16 F16-2 (`tests/test_idless_tip_continue.py:1-31`).

`refdes id` keeps allocating for **heads** (no id, no `follows:` → pending,
`src/refdes/parse.py:2026-2035`) and must preview continuation mints under
`--dry-run`; today it reports none missing beside one on disk (verified), since
continuations never enter `project.pending`.

## 3. What keys do, what ids do

Keys keep everything: storage (`project.items` is keyed on the key,
`src/refdes/parse.py:2024`, `2046`); history event addressing
(`(kind, item_key, successor_key)` + key-keyed index,
`src/refdes/history.py:467-489`, `:707-722`, `:789-812`); composite link targets
(`src/refdes/links.py:312-365`); content hashing, where a target hashes as its
resolved key and the display id is deliberately absent
(`src/refdes/build.py:2772-2778`); baselines, seals, board membership,
`keys adopt`, the deleted-key lint (`docs/design/keys.md:634-1004`, §4–§6).

Ids become: every display label (the `id or key or slug` fallbacks stay for
`--no-write` loads and pre-mint history: `src/refdes/threads.py:295-301`,
`src/refdes/chains.py:43-48`, `src/refdes/render.py:419-424`); page slugs
(`src/refdes/model.py:698-702`), with one-release key-slug redirects (§4); prose/`[[id]]`/`ls`/search addressing
(`src/refdes/serve/filters.py:199`, `src/refdes/cli.py:934-970`); thread header
and tip labels (`:1169-1187`); worklist row refs and task ages
(`src/refdes/threads.py:629`, `docs/design/living-notes.md:475-482`); the capture
announcement, which already prefers the id (`src/refdes/history.py:725-727`); and
`former_ids:` on rename/retire, unchanged (`src/refdes/ids.py:366-407`) — a mint
retires nothing, so it writes no former id, and a live id stays refused
(`:387-397`).

Bare-key targets written by the old design keep resolving: `_anchored_target_key`
and `_anchored_follows_key` accept a bare well-formed key
(`src/refdes/links.py:765-771`, `src/refdes/history.py:635-646`) and
`item_by_ref` resolves keys as well as ids (`src/refdes/model.py:1241-1251`).
Historical edges are never rewritten to composites by this change.

## 4. Migration of existing key-only entries

A writable load cannot tell "typed just now" from "key-only for a year" — the
predicate is identical. So the two candidate policies are one mechanism: **the
load mints, and the first writable load is therefore also the migration.**

- **Yell.** The mint is announced (load-write notice, `src/refdes/cli.py:150-235`),
  every minted id names its entry in `refdes ls`, and the ledger burns each
  number (§7.1). Nothing existing is rewritten: an id is *added*, never changed.
- **Order.** Mint oldest-first in thread order, reusing `_follows_date_order()`
  (`src/refdes/links.py:734`): numbers follow the narrative, not the scan.
- **Why not "mint only on the next continuation".** It leaves the invariant
  unenforceable: a hand-authored continuation has no event to mint at, so the
  very entries the rule exists to name stay key-only forever and §3's consumers
  keep a two-class display. `--no-write` (`src/refdes/cli.py:91-96`,
  `src/refdes/keys.py:807-826`) is the tested inert-load escape.

Proven safe, each read in source: the mint cannot churn a content hash (the
display id is absent from the payload, `src/refdes/build.py:2772-2778`); cannot
make an entry read "edited after captured" (the digest core is
`{history_format, type, fields, links, body}`, labels excluded,
`src/refdes/history.py:268`, `:285-289`, a snapshot re-digests through a label
rename, `:244-270`); cannot dangle a link (`src/refdes/links.py:323-365`) or a
history event (`:707-722`) — both name keys.

**Disclosed break, answered with a redirect (§7.2).** An id-less entry's slug is
its key (`src/refdes/model.py:698-702`), so `bk8059gzh97.html` becomes
`log-002.html`. The owner chose a former-slug redirect for one release, not a
silent break and not a permanent alias. The mechanism is the site's own page
seam: each migrated entry's old `<key>.html` is written as a stub redirecting to
the entry's page through `render._write_html()` (`src/refdes/render.py:1353-1372`)
— the one seam every HTML page is written through, which tracks the file in
`written`. Dropping the stub writer after one release retires the stubs for
free: `_prune_stale_output()` deletes manifest-tracked pages a build no longer
writes (`src/refdes/render.py:1337-1350`, tested by
`tests/test_render_assets.py:532`). No new mechanism, no cleanup code, and the
stub is the visible landing page a retired name deserves — the same posture as
the "(formerly X)" marker a renamed id renders
(`src/refdes/build.py:3157-3160`, `src/refdes/templates/item.html.j2:35-39`);
the dev server needs none (`/items/<key>` already resolves keys, `serve/server.py:1017-1026`).

## 5. Surface consequences

- **CLI**: the blank ID column (observed) fills; `ls` sorts by `item.id`
  (`src/refdes/cli.py:1008`), `--keys` unchanged (`:966-970`); `thread`/`work`
  labels become ids (`:1169-1187`), `--json` keeps each entry's `key`
  (`:1298-1306`); `--json | jq` stays clean — mint notices go to stderr like
  every load write (`:1339-1347`).
- **`index` payload**: `items[].id` stops being `""` (`src/refdes/render.py:943-947`;
  observed `('', 'bk8059gzh97', None)`), thread labels become ids, and
  `next_ids.LOG` grows (observed `2`), read by the editor's preview — which is
  why `plan_new_id()` is pure (`src/refdes/ids.py:233-298`).
- **Editor**: the pane save gate requires key **and** id
  (`src/refdes/serve/server.py:293-336`), so a formerly unsavable tip regains
  its save context and the continue refusal retires (§2). `/api/items` rows
  (`src/refdes/serve/filters.py:480-491`), list, search and hovercards read the
  same id field; accepted ref spellings unchanged (`src/refdes/serve/api.py:181-190`).
- **Site/render**: thread panel labels/hrefs, `visible_ref` and `{{index}}`
  listings (`src/refdes/render.py:380-390`, `:419-424`) render ids; for one
  release the migrated entries also get their `<key>.html` redirect stubs (§4);
  the blank-ID column wrinkle `docs/design/threads.md:433-437` disclosed is retired.
- **Sealed / append-only**: for the bundled `log` the mint is no seal event
  (`src/refdes/seal.py:407-422`); a build-sealed `follows:` type refuses and
  warns (§2). `append_only` keeps its authoring meaning (`base.yaml:286`).
- **Unchanged**: `keys adopt`, the deleted-key lint, navis minting, and the
  navis id-less note counting `project.pending` (`src/refdes/cli.py:3153-3172`).

## 6. Phased implementation checklist

Phase 1 — engine mint (one PR).
- `src/refdes/ids.py`: `mint_continuations()` + a pure `plan_continuation_ids()`
  (predicate, `high_water()` numbering, `format_id()`, bottom-up write-back via
  `insert_into_markdown`/`insert_into_list`, reserve-on-success only).
- `src/refdes/model.py`: `LoadWrites.minted_ids` (+ `__bool__`); `src/refdes/loader.py`:
  the step, its reparse, `imports_loaded` reset.
- `src/refdes/cli.py`: `_load_write_notice()` wording; `cmd_id --dry-run`
  preview; the `--no-write` info line.
- Tests: `tests/test_ids.py` (mint, ledger, idempotence, refusals),
  `tests/test_load_time_writes.py` (counted; zero under `--no-write`),
  `tests/test_no_write.py:485`, `tests/test_index_help.py`,
  `tests/test_cli_load_errors.py` (blocked files named).

Phase 2 — links and history.
- `src/refdes/links.py`: minted tips reach the composite branch (`:749-751`), bare-key readers stay.
- Tests: `tests/test_threads.py:55` (rewritten: a continuation **is** id'd on a
  writable load and stays a member), `:335` (composite for a freshly minted tip),
  `:646` (satisfier/backlink by id), `:108` kept as the pending control;
  `tests/test_chains.py:183` (fork named by id); `tests/test_history*.py`
  (announcement text, no new "edited after captured").

Phase 3 — editor.
- `src/refdes/serve/edit.py`: mint the tip's id inside `_continue_locked`'s
  journal/ledger transaction, before `composite_for`; delete the refusal.
  `src/refdes/serve/server.py`: pane gate unchanged (it becomes satisfiable).
- Tests: rewrite `tests/test_idless_tip_continue.py` (mint + 200 pair, replacing
  the F16-2 refusal pins), `tests/test_continue_capture.py:428`,
  `tests/test_serve_continue.py`, `tests/test_serve_continue_http.py`,
  `tests/test_task_pane_stale_revision.py` (revision pairing after the mint).

Phase 4 — surfaces, docs, migration notes.
- `src/refdes/render.py`: write the migration's `<key>.html` → `<slug>.html`
  redirect stubs through `_write_html()`, one release only; the next release
  deletes the writer and the manifest prune retires the stubs
  (`src/refdes/render.py:1337-1350`).
- Docs: `threads.md` §2 (retire the rule, keep the pointer),
  `living-notes.md:178`/`:208-209`, `design-log.md`, `ids.md`,
  `cli-reference.md` (`thread`, `work`, `ls`, `id`), `CHANGELOG.md` +
  `changelog.d/` (the redirect's one-release window).
- Tests: `tests/test_threads_render.py:190`/`:214`, `tests/test_threads_projection.py`,
  `tests/test_thread_cli.py`, `tests/test_work.py`, `tests/test_docs_anchors.py`;
  stub pages tracked-then-pruned, in the style of `tests/test_render_assets.py:532`.

Phase 5 — verification: full suite once (`python -m pytest -q -n 4 --dist
worksteal`), then a release-gate run on a project with pre-mint key-only threads.

## 7. Owner decisions (2026-12)

1. **Ledger: accepted.** Continuation ids mint through the normal
   `.refdes/ids.yaml` ledger (`src/refdes/ids.py:301-319`) and never-reuse
   stands; the mint is no key-style freebie. The merge-conflict cost of the
   shared file (`docs/design/keys.md:1374-1398`) is paid knowingly — never
   reissuing a number is the ledger's stated job.
2. **Key-slug URLs: redirect for one release.** Migration emits former-slug
   redirects from `<key>.html` to `log-NNN.html`, dropped after one release
   (§4: the `_write_html()` seam, retired by the manifest prune). Not a silent
   break, not a permanent alias.
3. **Scope: mint every `follows:`-declaring type.** Custom project types are
   minted too, per the type-agnostic predicate (§1,
   `src/refdes/parse.py:1998-2006`); a type with `sealing: build` gets the
   refuse-and-warn rule for its sealed entries (§2).
