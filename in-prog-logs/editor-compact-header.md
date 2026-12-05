# W3 — compact item header and one sticky Save bar

Task: design D5/D6/D7 in `docs/design/editor-compact-layout.md`; W3 of the
slice table, on top of W1's `icons.js`. Files: `item.js` (header + field
area + mounting the bar), `editor.js` (the bar and its unsaved list),
`navis-panel.js` (expose the one toggle), `overrides.js` (open overrides),
new `itemheader.css` linked from `index.html` after `style.css`. Nothing below
the body was changed; `links.js`, `live-calc.js` and `list.js` were not
touched. The only app.js change is the Navis fallback (import + one call on
the create branch and one on the empty-selection branch); no filter code.

## What was built

- D5: `ID — title` plus the Navis toggle in one header row (the toggle is
  re-parented out of `document.body`, the panel stays fixed where it opens),
  then one metadata line: type/board/workspace chips, import + seal state,
  `stage: …`, `check: …`, `file:line`. The old `p` source line and its
  separate `item-meta` row are gone; every piece of old header information
  is in the one line. The sealed-log "Amend" link stays under the line.
- D6: `.field-grid` is two columns. Fields set on the item keep
  `editor.fieldControl`; inherited editable scalars fold into
  `Inherited: owner J. Bin · status active — override`. "override" reveals
  the same controls. Inherited non-scalars (a list) stay in the grid with
  their read-only reason. The fold set is seeded from `draft.fields`, so an
  already-overridden field survives a rebuild as an input.
- D7: one `.savebar` built in `editor.js` and mounted by `item.js` as the
  item pane's last child; `position: sticky; bottom: -12px` cancels the
  pane's 12 px padding so it is flush with the pane floor. Hidden while
  clean; otherwise `Unsaved: N field(s), body, N link change(s)`. Save is
  the only `primary` button. The same `saveAll`, `clearDraft`, revision
  stamp, 409 conflict screen and 422 refusal code are unchanged.

## Switching behaviour found

Drafts are per handle (`drafts.js` `memory` Map + the per-handle
sessionStorage mirror), and `app.js`'s `renderRoute` has no "refuse the
switch" guard. So switching to another item keeps the first item's draft;
coming back shows the sticky bar again with the same counts. This is the
case the task said to keep. No list or header draft marker existed before
(there was no "unsaved draft" indicator in `list.js`), and `list.js` is
W2a's file, so none was added. No refusal was added either.

## Red/green

New `tests/test_editor_compact_header.py` (node harness, REAL
`item.js`/`editor.js`/`drafts.js`/`navis-panel.js` under a DOM stub).
Red-first was shown by saving the tracked edits to a patch, restoring the
old files, running the new test (5 failed: no header, no override, no
list, no stylesheet link), then re-applying the patch (5 passed).

Full suite once before pushing:
`PYTHONPATH=<worktree>/src ... pytest -q -n 4 --dist worksteal`
=> 6494 passed, 2 skipped. `ruff check tests/test_editor_compact_header.py`
passes; src/ added lines ~212 (gate 350).

## Chromium at 1400 px

Scratch project `.scratch/editorheader/proj` (two requirements, file
`defaults:` giving inherited owner/status/tags, `boards: power` registry).
`drive.mjs` drives puppeteer-core Chromium.

- Against `refdes serve --no-write` (port 8814): 16/16 checks — header
  text and metadata line, Navis toggle in the header and not fixed,
  inherited line + override, clean bar hidden, field/body/link counts,
  sticky bar flush with the pane bottom, Save primary-only, Discard
  restoring the text.
- Save success cannot happen under `--no-write`: `_apply_edit` returns 403
  `api.py:1252`. So the Save case ran against a writable `refdes serve` on
  the same scratch project: 16/16 including `Save succeeds and hides`.
- Deliberate differences from the mockup: the Save bar is flush via a
  -12 px sticky inset (the mockup's pane has no padding); the button label
  is `Discard` (design D7 wording) rather than `Discard draft`; the real
  scratch item's check is `none`, so the browser saw `check: none` while
  the node test covers `check: fail` from a synthetic payload.
- Firefox was not run: there is no Firefox binary on this box (only
  `/usr/bin/chromium`), and the task asks for Chromium at 1400 px.

## Docs / changelog

Grepped `docs/browser-editor.md` for header/Navis/Save claims; updated
"Opening an item", the Navis button location, "Draft, save, discard", and
"Where it is verified". Added
`changelog.d/editor-compact-header.changed.md`.

## Review round 1 fixes

- D7 in the design doc now says drafts are kept per item and switching is
  allowed; the refusal is only the future fallback.
- Navis fallback: `navis-panel.js` keeps the mount root and exports
  `homeNavisToggle()`; app.js calls it on the create and empty-selection
  branches, item.js before every detail-pane clear (including the failed
  fetch). The toggle returns to its fixed top-right spot, and the panel still
  opens. Chromium: item → #/new → empty selection → failed fetch → item, all
  reachable (7/7); harness covers the same plus an app.js wiring assertion.
- "Save is the only primary button" scoped to the bar in docs and changelog.
- Override now focuses the first revealed input, and `overrides.js` keeps an
  override open across a re-render before any value is typed (harness covers
  both).

## Review round 2 fixes

- D12 now agrees with the amended D7: opening another item keeps this item's
  draft. `docs/browser-editor.md`'s skeleton-gate sentence no longer claims an
  always-visible `unsaved` status.
- Specificity: `.item-header .item-heading` beats style.css's
  `.detail-block h2`, so the title is 18 px / no margin again; the metadata
  line is scoped the same way. The rest of itemheader.css was audited against
  style.css and layout.css; Chromium computed styles checked (heading
  font-size/margin, meta line/gap, grid columns, sticky bar).
- `overrides.js` clears a handle's open overrides on Discard (and keep-theirs)
  and after a successful Save, so the fields fold back.
- Save-bar visibility now uses drafts.js's `isDirty(draft)`; `unsavedParts`
  only labels it, so a dirty draft can never hide the bar.
- The node harness is split per scenario (each catches its own error and
  records its own key), gained an imported/sealed/append-only item (chips +
  Amend link), relaxed the app.js home count to `>= 2` with the positional
  checks kept, and now asserts only that itemheader.css follows style.css.
