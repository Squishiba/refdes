# W5 — chip-style link editor with a type-ahead add popup

Task: implement D9 (docs/design/editor-compact-layout.md) in the side panel's
Links tab. Branch `feat/editor-link-editor`, port 8823. No split needed:
`git diff --numstat -- src/` plus the new `linkedit.css` came to 347 added
lines under src/ (budget 350).

## What landed

- `links.js` rewritten. One row per editable verb: `verb → declared type(s)`
  (`→ any type` for an empty list), an **add** button, and chips for the
  current links. Kept chips carry an `×`; pending adds are green chips, pending
  removes are struck-through red chips, each with an undo. A non-editable verb
  still renders its server reason and no add button.
- The add popup is a type-ahead that lists nothing until typed, searches
  `candidatesFor` rows by id/title (same `matchesFilter`), caps at eight,
  sorts same-board first, and greys out (unpickable) already-linked items. It
  is two lines per result (id, title) with the board on the right. Arrow keys
  move, Enter picks, Escape closes and focuses the add button; picking also
  returns focus.
- Popup open state and typed text live in a module map keyed
  `handle::verb`, so a revision-triggered rebuild restores them; the search
  input carries `data-edit-key="link-search:<verb>"` so update.js restores
  focus (the old sidepanel post-processing that keyed `.link-filter` is gone).
- Incoming links are read-only `verb  ID  title` rows; the id is an
  `#/items/<id>` link. The item view carries incoming ids but no titles, so
  titles come from one extra `candidatesFor([])` page; an id past the page
  keeps its id alone.

## Data flow preserved (deliberately)

- Candidates still come from `candidatesFor(spec.target_types)`; an empty
  declared list still means "whole project".
- Adds/removes are still `draftLinkAdd`/`draftLinkRemove`/`draftLinkCancel`;
  undo cancels the op instead of minting its opposite.
- The add sends `row.handle || row.id` (never a composite); a removal names
  the target as the item writes it. `test_serve_static.py` still pins the
  exact `draftLinkAdd(handle, verb, row.handle || row.id)` expression.
- Picking a pending-removed server row cancels that removal (server target
  matched by display half or key).
- The eight-result cap and the honest "showing the first N of M … filter
  searches only these" notice are both kept; the notice now appears once the
  author has typed.
- Read-only items keep item.js's plain outgoing/incoming list (no editable
  verbs), so `item.js` mounts the new editor only when `editor.linksSection`
  exists.

## Files

- src: `links.js` (rewritten), new `linkedit.css` (linked after style.css),
  dead Slice-2 picker rules removed from `style.css`, one mount line in
  `item.js`, dead `.link-filter` key block removed from `sidepanel.js`,
  `index.html` link.
- tests: new `test_editor_link_editor.py` (red first: it failed at
  `.link-add-btn` before links.js changed, green after). Updated
  `test_editor_link_undo.py`, `test_editor_empty_link_target_types.py`,
  `test_editor_side_panel.py`, `test_editor_compact_header.py` to drive the
  new popup instead of the removed per-verb candidate list; each keeps its
  original contract (undo cancels, full-page fetch/search, self-exclusion,
  save-bar integration).
- docs: `docs/browser-editor.md` link-editing claims (panel parenthetical,
  new "Link editing" section, verification note) and
  `changelog.d/editor-link-editor.changed.md`.

## Verification

- Red: `tests/test_editor_link_editor.py` failed before the rewrite
  (`TypeError … null (reading 'click')` at `openAndType`).
- Green: the new test plus the five edited suites, 114 passed. The wider
  `-k "editor or static or serve"` run: 1674 passed, 1 skipped.
- `ruff check` on the touched test files: clean.
  `tests/test_crossplatform_lint.py`: 26 passed.
- Headless Chromium (1400 px, writable scratch project under `.scratch/proj`,
  keys minted with `refdes id`, `refdes serve --no-open --port 8823`):
  - Links tab opens; `satisfies → requirement`; chip `REQ-001`.
  - Add popup: 0 options before typing; typing `REQ` yields REQ-001 (dim,
    "linked"), then REQ-002/003 (power), then REQ-004 (thermal) — same board
    first.
  - ArrowDown+Enter adds REQ-002 as a green chip; Save bar says
    `Unsaved: 1 link change`.
  - Remove makes a struck-through (`line-through`) pending-remove chip; undo
    restores it.
  - Revision bump (edited another item file, waited for the 2 s poll):
    popup stayed open, input still `REQ`, four options. Reverting the file did
    the same.
  - Escape closed the popup and focused the add button.
  - Save wrote `satisfies: [REQ-001@…, REQ-002@…]` and cleared the bar;
    a second run removed REQ-001 and saved `satisfies: [REQ-002@…]`.
  - REQ-001 (a requirement with no declared links) shows no add rows and
    incoming rows `satisfied_by DEC-001 …` and `verified_by TST-001 …` with
    clickable `#/items/…` ids and fetched titles.

## Deliberate differences from the mockup

- Incoming titles are fetched from the real list API (the mockup had an
  in-memory item array).
- The popup closes only via Escape, a pick, or the add toggle; there is no
  document-wide outside-click handler (it would add a listener per rebuild).
- Read-only items keep the pre-W5 plain list rather than D9 rows, to stay
  within this slice's mount-only change to item.js.

## Review rounds

#514 was approved 3/3; then #510 (styled source) merged first, so main was
merged in (plain merge): index.html kept both `highlight.css` and
`linkedit.css`, docs kept both descriptions, item.js's auto-merge kept the
highlight layer plus the W5 mount, and the full suite and one Chromium
add+remove+save pass were re-run.
