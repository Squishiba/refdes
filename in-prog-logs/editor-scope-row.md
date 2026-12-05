# W2b — scope dropdowns and a needs-attention line

Finished. Slice: design D2/D4, replaced the #502 Browse tree in
`src/refdes/serve/static/filters.js`.

## What changed

- Scope row: one native `<select>` per non-trivial level, fed by the same
  second `/api/items` request (`treeQuery`, `limit=1`), cache and stale guard
  in `app.js`. Counts are summed from `groups` rows matching the levels above;
  workspace/board options are limited to the chosen parent, type options show
  the declared prefix (`REQ requirement (12)`). A level with at most one
  non-null value is hidden; type always stays. Null workspace/board groups have
  no filter value, so they show as a disabled option with their count (and
  remain visible under "any").
- Changing a level clears lower levels that no longer exist under it; a
  `clear` link removes all three. Selecting a board/type does not auto-set its
  ancestors (the design's dropdowns are one filter each, unlike the old tree).
- Needs-attention line: `● N failing` / `● N open` from the list payload's
  `facets`, toggling `check=fail` / `stage=open`; muted note when both are
  zero. `Filters` disclosure holds stage/check/blocked/tag/file and the three
  text filters, remembers open/closed in localStorage
  (`refdes.editor.filtersopen`), and active non-scope filters are removable
  chips above the list. Search (`q`) moved out of the disclosure into its own
  box above the scope row.
- New `scope.css` (linked after `style.css`, before `layout.css`); the tree
  CSS was deleted from `style.css`. The stale W2a max-height comment in
  `layout.css` now says the disclosure can still be tall.

## Tests

- Replaced `tests/test_editor_browse_tree.py` with
  `tests/test_editor_scope_row.py`. Moved: tree structure/highlight/open tests
  -> option lists, counts, hidden levels, set style; each tree click's filter
  object -> each select change and `clear`; treeQuery/pending/failure ->
  scope equivalents; sidebar headings -> the disclosure's headings. Added the
  request rules (exactly two `/api/items` on load, one on a scope change, two
  when a non-grouping filter changes) by booting the real `app.js` over a fetch
  stub.
- Red first: `renderScope is not a function` (20 errors). Green: 20 passed.
  Related: `test_editor_scope_row.py`, `test_editor_left_column.py`,
  `test_serve_static.py` (118 passed), `test_crossplatform_lint.py` (26).

## Browser (Chromium headless, 1400 px, `refdes --no-write serve`, port 8815)

Real repo project: 20 items, 2 boards, no workspaces (so the workspace level
correctly absent). Per case, list count / hash after each step:
- load: 20, `#/items`; two `/api/items` (list + `?limit=1`); chips "1 failing",
  "1 open".
- board-b: 3, `#/items?board=board-b`; board hidden from rows; one request.
- type requirement: 1, `#/items?type=requirement&board=board-b`; groups cached
  (no `limit=1` refetch).
- board-a: 5, type requirement kept (it exists there); one request.
- board-a + type test -> board-b: 3, `type` cleared, `#/items?board=board-b`.
- clear: 20, `#/items`.
- failing: 1, `#/items?check=fail`, chip active.
- Filters open: panel visible, all eight headings; tag power -> 1,
  `#/items?tag=power&check=fail`, chips `tag: power`, `check: fail`.
- remove tag chip: 1, `#/items?check=fail`.
- reload: Filters still open (`▾ Filters`), list still 1.
The `/api/items?limit=5000...` calls after narrowing to one item are the item
view's existing link-candidate fetch, not the list request.

## Not verified / deliberate differences

- A real browser with workspaces was not run: the repo config has none. The
  workspace level, its counts and the null-workgroup disabled option are
  covered by the node harness fixtures.
- The mockup used fake sample data and its own client-side counts; the build
  uses the served `groups` and `facets`, as the design requires. The mockup's
  workspace key is `w`; the real payload key is `workspace`.
