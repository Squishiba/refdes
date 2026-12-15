Status: **Architecture decided (2026-09-23)** — Jared answered all five
questions in §7; each is recorded below as decided, not an option under
continued review. **W1 ("pin"), W2 ("squiggles") and W3 ("values") have
landed** (§8), each as a response-only decoration on the item's own preview
page; the records are `in-prog-logs/thread-workbench-w1.md`,
`thread-workbench-w2.md` and `wb-w3-values.md` (with
`thread-workbench-w3.md` as W3's phase summary). W4 stays folded in per
§7.4, and its finding is the same in all three logs: nothing cheap and
obvious was visible in the touch path, so no speculative optimization was
made. Since then **§7a — the floating task pane — is decided (Jared,
2026-10-10)**, with its six sub-decisions recorded there. H6 and H7 have
since landed, and §8's **W5 is phased: W5a — the read-only task pane, on
the preview and on the static site — has landed**, as the record
`in-prog-logs/workbench-w5a-task-pane.txt` attests; W5b (ticks collected
into a draft continuation) has since landed (W5b.1–W5b.5, #448–#474, with
fixes through #485; the record is
`docs/design/thread-workbench-w5b-plan.md`'s Status line). Unlike W1–W3 the
pane is not a response-only decoration: it is rendered in the shared item
template
(§7a's "the same pane" sub-decision), and it computes nothing — the pane is
a client of the projection it consumes. One half of D1 is deliberately
**not** shipped — dotted `ITEM.NAME`
mentions in prose stay undecorated, per the note under §5.

# Thread workbench: a live authoring pane for working notes

## 1. Problem

Threads are the genre refdes built for *process* — the live record of how a
design came about. Living notes made the genre safe to work in: an entry stays
editable until a `follows:` edge captures it, and even then an edit is a
visible marker, never a lock (`docs/design/living-notes.md`: "Do not make an
entry permanently uneditable"). And living-notes ratified the framing outright:
**"Treat source files as the product; treat the site as one projection."**

What was never built is the *view* that framing implies for authoring. Today
every semantic fact about an entry — what an image query resolves to, what a
calc variable evaluates to, what the thread currently concludes, whether a link
resolves — is visible only after a build, in a different surface. The authoring
loop is edit → build → go look over there. Two concrete frictions:

- **Images are queries, not paths.** A local `src` is searched across
  `site.assets` directories, errors on ambiguity or absence, is content-hashed,
  and is rewritten at build (`docs/markdown.md`, "Images and other local
  files"). While authoring, the document does not yet know which file it means
  — so no editor can show the picture, and the failure modes (dangling,
  ambiguous) surface only as build errors.
- **Values are name-only in prose.** A calc block renders its own table of
  expression → result, and a dotted reference (`DEC-PWR-001.V_in`) binds a
  name (`docs/math.md`), but prose that cites a variable cannot show its
  value. The build computes the number and then refuses to show it where the
  number is being *used*.

The result: the one entry type designed to be worked on continually is
authored with the affordances of a finished document. It reads as a draft for
a presentation, not as a workbench.

## 2. Proposal

A **workbench view** inside `refdes serve`: a single-item projection, pinned
to the entry under work (typically a thread tip), rebuilt when the project
changes, carrying **additive author decorations** the published site does not
show — with the §7a task pane the one shared piece, read-only on the site per
§7a.6.

This is not a new storage model, not a new renderer, not a new document genre.
The thread tip *is* the worksheet genre; this is the missing projection of it.

The machinery is mostly already shipped. Verified in source (not run in this
session — the `refdes` console entry point was not importable here):

- `refdes serve` already serves a preview "rebuilt into an OS temp directory,
  never `_site/`" and "edits made outside the browser are picked up by
  polling" (`src/refdes/cli.py`, `serve` parser description).
- `serve/preview.py` renders each rebuild into a fresh generation directory
  and swaps it in atomically — a rebuild loop that never shows a half-written
  site already exists.
- `serve/state.py` runs a `Poller` (1 s interval, `serve/server.py`) over
  project inputs; `serve/api.py` does a "full rebuild after save" (see the
  comment at the `POST /api/item/<ref>/edit` handler). The design's rebuild
  baseline is a ~1 s full build (`serve/filters.py` docstring note).
- `refdes index` already calls the build pipeline *without* rendering HTML and
  exports coverage, calculated values, checks, links, and diagnostics
  (`docs/design/living-notes.md` §"The model in one page"; `src/refdes/cli.py`).
  The headless semantic projection exists; the workbench consumes it.
- The **decoration precedent** exists: the "Edit" toolbar is injected into the
  HTTP response only, "never written into the rendered files"
  (`src/refdes/serve/__init__.py` docstring). Overlays that strip at publish
  are already house convention.
- The folded thread panel is already rendered: any item in a thread gains a
  **Thread** section with the "currently concludes" fold, per-field values
  attributed to the entry they came from, and an explicit forked-thread state
  (`docs/design/threads.md`, Phase 3b).

## 3. The contract (non-negotiable)

Three clauses, in order of priority:

1. **Same semantics.** Every fact the pane shows comes from the built
   in-memory snapshot via the existing Python pipeline. No second Markdown
   dialect, no JavaScript calc evaluator, no client-side link resolver — the
   browser-editor architecture decision stands ("Python remains the only
   implementation", `docs/design/browser-editor.md`). `serve/filters.py`
   states the rule for the editor already: "answers come from the **built**
   project in the in-memory snapshot, never from a file scan." The pane
   inherits it.
2. **Smaller scope.** The pane renders one entry plus its dependency frontier:
   its calc blocks evaluated, its images resolved by the real asset search,
   its links resolved to titles, its thread's folded state. Not the site —
   the item's neighborhood. Note this is an *optimization goal*, not a v1
   requirement: v1 may decorate the existing full preview and pin the view to
   one item (§8, W1).
3. **Additive decoration only.** The difference between pane and published
   page must be overlays that strip cleanly — never a different interpretation
   of the same source. The pane may show *more* than the site; it must never
   *disagree* with the build about what anything means. If pane and site can
   diverge on meaning, the pane becomes a second compiler wearing a viewer's
   clothes, and the edit → build → view chasm reopens in a new costume.

**One pane, both couplings (decided 2026-09-23, §7.3 × §7.5).** Because the
workbench is a *mode of the item's own `/preview/` page* — a URL that exists
independently of `/edit/` — it is inherently usable standing alone next to an
external editor (Jared writes prose in VS Code today), and equally reachable
as a link from `/edit/` once that is the primary authoring surface. There is
no standalone-vs-integrated fork to build: one implementation serves both
couplings, and neither editor is a dependency of the other.

## 4. Invariants

- **Rendering never captures.** Living-notes: "no snapshot is created by
  `render_site()`, a `--dry-run`, or any `--no-write` run." A watch loop that
  re-renders on every save is a render, forever capture-inert. This must be
  structural (the pane reuses the no-write path), not luck.
- **The pane is read-only.** Files remain the source of truth; edits go
  through files or `/edit/` exactly as before. The pane is a projection, never
  the writable surface.
- **Never touches `_site/`.** Inherited from `serve/preview.py`; the workbench
  is the same generation-swap mechanism.
- **Security inherited unchanged.** Loopback-only, per-launch token gates
  reads and writes (`serve/security.py`). The pane adds no new surface.

## 5. Decoration set

Candidates, each an overlay per §3.3:

| # | Decoration | Source of truth | Notes |
|---|---|---|---|
| D1 | **Calc values inline** — evaluated result rendered beside each `{{value}}`/dotted reference in prose, name as attribution | calc evaluator, already expanded to `DISPLAY-ID@key` | Decided §7.1: pane-only overlay; publishing live numbers on the site is a separate, later decision — `CalcLine.block` (named-calc-blocks §3.6) already tags each row with its block's name, so the attribution gets *which* named calculation a value came from at zero cost |
| D2 | **Image provenance** — resolved source path + content hash on hover; ambiguity/absence as an inline squiggle at the `![]()` | the asset-search the build already runs | Turns the two image failure modes into author-time signals |
| D3 | **Inline diagnostics** — build diagnostics for this entry (unit errors, dead links, image ambiguity) mapped to file:line and rendered in place | the build's diagnostic list, already file:line-shaped | The single highest-friction reducer |
| D4 | **Thread panel pinned** — the folded "currently concludes" panel (threads.md Phase 3b) fixed at the top of the pane, fork warnings prominent | `chains.py` fold, already built and memoized | This is the "see what's actually going on" content mid-thread |
| D5 | **Edited-after-captured marker** | living-notes history comparison | Makes the capture boundary visible exactly where it matters |

**Dotted references, and what W3 left open.** `DEC-PWR-001.V_in` is real
syntax *inside a calc block* (`calc.CROSS_REF_RE`), where the table already
shows expression and result. In **prose** it is not a supported reference:
the ID half linkifies and the `.V_in` tail is inert text, and the
`{{DEC-001.P_diss}}` spelling does not match `build.INLINE_VALUE_RE` at all
— named-calc-blocks §4.3 defers that spelling to D1, which is this row.
Decorating it anyway would set a number beside text the site gives no
meaning, which §3.3 forbids, so W3 shipped D1 for `{{name}}` references
only (`item.calc_values`, plus `CalcLine.block` for the attribution), and
leaves `{{name | unit}}` in its plain published form — that converted string
is stored nowhere, so showing it would mean re-evaluating it. **Open
question for Jared:** should prose dotted refs become real site-side syntax
first? If they do, the pane half is trivial — the targets' `calc_values`
already exist.

## 6. Why this is not "become a document-local calculator" / not IDE creep

A document-local calculator buys its liveness with document-local semantics:
nothing has to be resolved against a project, so an editor can render
everything inline for free. Refdes' whole value is project-wide semantics — images as queries,
cross-item calc references, checks, coverage, sealed history. Liveness for
those can only come from a serve-side projection run by the one true
implementation. That is precisely what this proposes, and the contract (§3)
plus the invariants (§4) are what keep it from sliding into a second editor
runtime to maintain. Every decoration must answer to: *which existing Python
mechanism produces this, and how does it strip at publish?*

## 7. Questions — decided (Jared, 2026-09-23)

1. **Inline values in prose: pane-only, or first-class?**
   **Decided: pane-only for now.** D1 is an overlay the site never shows.
   Publishing live numbers to the rendered site is deferred as a separate,
   later decision — it is not implied or pre-committed by anything here.
2. **Scope: thread tips only, or any item?**
   **Decided: any item.** The mechanism is item-scoped; thread tips are the
   killer app, not the boundary. A `log` head, a verdict entry under revision,
   and a part record all benefit from D2/D3.
3. **Coupling to an editor.**
   **Decided: both.** Jared writes prose directly in VS Code today (that is
   what exists), and intends to author through the browser `/edit/` UI once it
   is built out; the pane must be usable alongside either. This resolves via
   §7.5 rather than forking: the workbench is a mode of the item's own
   `/preview/` page with its own URL, independent of `/edit/` — standalone
   next to an external editor today, linkable from `/edit/` later, one
   implementation either way. See the note under §3.
4. **Latency budget.**
   **Decided: ~1 s full rebuild is fine for v1**, but cheap, obvious wins are
   picked up opportunistically *during* W1–W3, not parked in a deferred
   phase — see the reframed W4 in §8. Explicit constraint: do not invent
   speculative optimizations; if nothing cheap is visible while implementing
   W1–W3, say so plainly rather than manufacturing a change.
5. **URL surface.**
   **Decided: a mode of the existing `/preview/` page** for the item — one URL
   per item, `?workbench=1` or a toggle — not a new `/workbench/<ref>` route.
   D1–D5 decorate the real page, not a parallel template.

## 7a. Task pane — decided (Jared, 2026-10-10)

**"Task list stays with the tip" is primarily a feature of the serve preview
pane and the browser editor:** a floating task pane over the preview, not a
new surface.

- The pane opens and closes with a click over the normal preview, and follows
  the scroll.
- Viewing a newer thread tip automatically brings the task pane along: an
  active view of what is done and not done.
- When you scroll over a different thread, the pane switches to that thread's
  task list.

  *W5a status (PR #197 review K3, 2026-10-11, narrowed by R2 of review
  round 6):* following and switching need a page that carries **more than
  one** thread anchor. Today's item pages carry exactly one — the whole
  `<article class="item">` — so on them the pane always shows its own
  thread's list and never switches or greys; `taskpane.js` skips the
  observer entirely below two anchors. The two bullets above that follow or
  switch (a newer tip bringing the pane along, scrolling over a different
  thread) are the rule for that multi-anchor page shape, not a claim about
  today's one-thread-per-page item pages. The first bullet works today as
  written: the click opens and closes the pane, and its `fixed` placement is
  what §7a means by "follows the scroll" (see the header comment of
  `templates/taskpane/taskpane.css`).

Sub-decisions:

1. **Older entry, tip's list.** On an older entry of a thread, the pane shows
   the tip's list, with a note such as `viewing LOG-007 · tasks as of tip
   LOG-012`.
2. **Ticking collects into a draft.** Ticking a task in the pane collects the
   change into a draft continuation that the author saves deliberately. Ten
   ticks never become ten log entries. This is consistent with living-notes
   §5's decided complete-list model: saving appends a continuation with the
   copied-and-updated list and never mutates the tip.
3. **Forks get tabs, never a union.** A thread with an unmerged fork shows one
   tab per open tip, never a union (living-notes §5 fold rule 4).
4. **Derived rows in a second, collapsed section.** Derived rows —
   self-closing, per living-notes §5 "Generated worklist" and its binding
   rules — appear in a second, collapsed section of the same pane. That section is explicitly
   marked/labelled as derived, and its rows have no checkboxes.
5. **No thread in view: greyed out, not jumpy.** The pane stays where it is,
   greyed out, showing the last thread's name; it does not jump around.
6. **The built static site gets the same pane, read-only.** On the site the
   floating pane can be toggled on and off while scrolling, and the toggle
   must always be reachable somewhere on the page. The site's read-only task
   pane is progressive enhancement (decided 2026-10-10): with JavaScript off,
   the site still reads fully and the pane simply doesn't appear. It shows
   the tip's task list read-only — no checkboxes that write, no token, no
   write API — so it stays within the rule that no editor control is emitted
   into `_site/` (`docs/design/browser-editor.md`).

**Architecture constraint, already decided in living-notes §6:** the pane is a
client of the read-only query service / index `threads` projection (plan phase
H7, `docs/design/living-notes-plan.md`). It must not compute its own fold. The
data it shows comes from H6 (`tasks:` + fold) and H7 (the two read commands
and the index projection). CLI parity (`refdes thread`, `refdes work`) stays.

## 8. Phasing

- **W1 — pin.** Preview already rebuilds on change and swaps generations
  atomically; add "open this item's preview page" from `/edit/` and
  auto-reload on revision change. No decorations. Mostly glue. **Landed.**
- **W2 — squiggles.** D3 diagnostics mapped into the page + D2 image
  provenance. Both read data the build already produces. **Landed.**
- **W3 — values.** D1 inline calc values (pane-only per §7.1) and a
  show-values toggle on calc tables. **Landed** for `{{name}}` references;
  dotted prose mentions are held back per the note under §5.
- **W4 — speed (folded in, not deferred-as-a-phase).** Per §7.4: cheap,
  obvious wins — e.g. avoiding redundant work already visible in the build
  path — get folded into W1–W3 as they are encountered. A dedicated
  incremental/single-item rebuild effort stays deferred unless the ~1 s
  ceiling is actually felt. No speculative optimizations: if nothing cheap is
  visible while implementing W1–W3, that is the finding, stated plainly.
- **W5a — task pane, read-only.** The floating task pane of §7a as it reads:
  tip-following task list over the item page, one tab per open tip (never a
  union), collapsed derived section, and the same pane on the static site
  with progressive enhancement. **Landed**
  (`in-prog-logs/workbench-w5a-task-pane.txt`) — a client of the H7
  projection, computing nothing itself.
- **W5b — ticks.** Ticks collected into a draft continuation. **Landed**
  (W5b.1–W5b.5, #448–#474, with fixes through #485; see
  `docs/design/thread-workbench-w5b-plan.md`).

Each phase is independently shippable and independently verifiable against the
contract: for every rendered fact, name the Python mechanism that produced it.

## 9. What this document does not propose

- No new item type, no scratch genre (the thread tip already is one).
- No new storage, no database, no editor-owned truth.
- No client-side semantics of any kind.
- No change to capture, sealing, coverage, or check semantics.
- No change to what the published site renders, beyond the read-only task
  pane of §7a.6/§8-W5a: the site gains that one pane and nothing else it
  renders changes.
