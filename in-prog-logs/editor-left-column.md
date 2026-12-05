# W2a — one left column with two-line item rows

Design: docs/design/editor-compact-layout.md D1 (left column), D3 (two-line
rows), Recent. Slice W2a, port 8812, branch feat/editor-left-column.

## What changed

- `index.html`: `#sidebar` and `#list` now live inside one `#leftcol`
  (~310 px). A `#rail-toggle` (☰) button sits at the top. `layout.css` is
  linked right after `style.css`.
- `app.js`: initialises the rail; records the open item in Recent and passes
  `{ selected, recent }` to `renderList`. Router/filter behaviour untouched.
- `layout.js` (new): rail state in localStorage under
  `refdes.editor.leftrail`; applies `rail` + button title/aria. Defensive
  when a node/JS harness stubs a document without `classList` (the live-calc
  harness imports app.js with a minimal DOM).
- `list.js`: D3 rows. Line 1 = status dot (fail → red, else stage open →
  amber, else grey), bold display id, and on the right the type plus the
  board when no board filter is active. Line 2 = title with the two-line
  clamp. Recent: newest 8 per browser, resolves the newest 3 present in the
  payload, hidden when any filter/search is active, shown above
  `All items <count>`.
- `style.css`: retired the three-column grid and the old card rules; moved
  the left column/list styling to `layout.css`.
- Deltas from the mockup: the legacy facet list is still tall (W2b replaces
  it), so the filter region stops at 55% height and scrolls; the item list
  scrolls independently below it. Recent rows are a separate list above the
  full list (the mockup duplicates them the same way).

## Recent key

`refdes.editor.recent:<location.origin><location.pathname>`. One project per
served origin, so two projects on different ports never share a list.

## Field sources (real payload, src/refdes/serve/filters.py `row`)

`check` (fail → red dot), `stage` (open → amber dot), `id`, `type`, `board`,
`handle`, `title`, `total`. Check values are none/pass/fail/unknown; stages
come from coverage.

## Verification

- New tests `tests/test_editor_left_column.py` were red first (layout.js and
  layout.css absent → node import failure), then green. The existing
  `tests/test_serve_list_rows.py` pins (anchor, href + filterQuery, no
  innerHTML) still pass unchanged.
- Full suite: 6506 passed, 2 skipped.
- Chromium (headless, real `refdes --no-write serve` on 8812) at 1400×900 and
  1366×768: column 310 px; filters above and list below with its own
  overflow; rows two lines; board hidden under `?board=board-a`; three
  Recent items appear newest-first after opening REQ-003, REQ-001, REQ-005;
  selecting a row moves the hash and renders the detail; rail collapses to
  42 px, stays collapsed after reload, expands back; Navis toggle stays at
  the top right and opens a 368 px panel with the column either way.
  Screenshots in `.scratch/pptr/out/`.
- Detail header after round 1: `.detail .item-meta` computed flex/wrap/
  baseline/12 px (colour `#1f2933`), while the list's scoped `.item-meta`
  stays nowrap/muted/11 px; exactly one `#list [aria-current=true]` with both
  the Recent and All-items row visually selected.
- `refdes serve --no-write` is actually the global form `refdes --no-write
  serve` in this tree; that is what was run.
- Task pane: not on the editor page (it is injected into preview pages), so
  the new column cannot collide with it.

## Review round 1

Both reviewers asked for changes; fixed in one round: scoped every list rule
under `.leftcol` and restored the detail header's original `.item-meta` look
in `style.css`; `aria-current` now sits only on the All-items row (visual
highlight stays on both); added tests for the 3-up cap with four present
entries, move-to-front dedup when re-opening a mid-list item, a board filter
hiding Recent plus the `Matching` header, selected-row/`aria-current`, D1's
310/42 px sizes, and a guard that no list rule leaks outside `.leftcol`
(proved red against the old stylesheet).

## Review round 2

Chunk 2 approved; chunk 1 fixes: the rail button's `aria-label` now flips with
`title` in `applyRail` (asserted in both states; red on the old module); the
label and "showing first N" note are grouped in `.list-header-left` so the
count stays the header's last/right child (harness + CSS pins); the
duplicated localStorage accessor moved to `static/storage.js`, imported by
`layout.js` and `list.js`. Recent keeps its simple payload-only lookup, now
stated plainly in `docs/browser-editor.md` and here: **Recent shows only items
present in the current list page; in a project larger than the page, an older
entry can be off-page and is skipped.**

Suite after round 2: 6506 passed, 2 skipped.

## Review round 3

Chunk 1 approved; chunk 2 (the test file) asked for hardening only. Added
pins for the dot colours (`.leftcol .item-dot.bad/.warn` background), the
shell wiring (`#leftcol`, both stylesheet links in order, `initRail` call in
`app.js`), the clamp's `display: -webkit-box` and `flex-basis: 100%`, the
absence of the retired card rules from `style.css`, and an `_selectors`
at-rule-skip unit. `_selectors` now strips comments once and ignores
`@media`/`@supports` preludes. Each new pin was shown red against a
deliberately broken copy and green after. Suite after round 3: 6510 passed,
2 skipped.

## Notes / difficulties

- A full-suite failure surfaced first: the live-calc harness imports app.js
  with a document stub whose nodes have no `classList`. Guarded `applyRail`
  rather than touching that harness.
- Stage/check for the scratch fixture are both empty, so the real browser
  showed grey dots only; red/amber are covered by the node harness with
  synthetic rows. Producing a real failing check/open stage needs coverage
  links, out of scope for this slice.
