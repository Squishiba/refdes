# editor: browse items as a workspace/board/type tree

Task: replace the sidebar's flat Type / Board / Workspace facet blocks with one
collapsible Browse tree; server `groups` payload already merged (#500).

## Reproduce (before)

Scratch project `.scratch/browse-proj/` (two workspaces alpha/beta, boards
board-a/board-b, four types incl. prefixless `bare`, 9 items incl. null
workspace/board). Served with `refdes --no-write -c ... serve --no-open
--port 8845`. Chromium dump of `#sidebar` recorded: Free text, **Type** (4
buttons), **Board** (2), **Workspace** (2), Coverage stage, Check state,
Blocked, Tag, Source file, Links to, Linked from, Missing link verb. The
`/api/items?limit=1` response carries the same `groups` as the unfiltered one
(verified: groups are over every match, not the page).

## Change

- `filters.js`: removed type/board/workspace from `FACETS`; added `treeQuery`
  (drops those three, keeps q/tag/file/stage/check/blocked/links_to/
  linked_from/missing_verb, appends `limit=1`), `renderBrowse`, and helpers.
  Tree is workspace -> board -> type with native `<details>/<summary>`; the
  filter button inside `<summary>` calls preventDefault so it filters without
  toggling. Nulls: workspace level omitted when every workspace is null;
  board null is `(no board)`; prefix null shows just the type. Opens all levels
  when there are <= 12 type rows, otherwise the active path. Counts on
  workspace/board are sums of their type rows. Clicks: workspace sets
  {workspace}; board sets {workspace?, board}; type sets
  {workspace?, board?, type}; clicking the active row clears that level and
  below. Null board/workspace rows cannot be represented as a filter (the API
  has no null value), so clicking them only clears the level (documented in
  the test as `nullBoardSetsWorkspaceOnly`).
- `app.js`: the tree is a second `/api/items` request fired alongside the list
  one. Cached by its non-grouping query: a grouping click reuses it (one
  request), a free-text/tag/... change refetches it (same `change` debounce the
  list already used). A failed tree request yields `null` -> muted
  "Browse tree unavailable", list unaffected. Cache invalidated on
  `refdes:rebuilt` / `refdes:stale-calc`.
- `style.css`: five new rules appended directly after `.facet-count`.

## Red/green

Red: `tests/test_editor_browse_tree.py` (node harness over the real
filters.js) failed 8/8 with `renderBrowse is not a function` before the
change. Green after: 8 passed. Related files
(`test_editor_browse_tree`, `test_serve_static`, `test_serve_list_rows`,
`test_serve_api`): 147 passed. `ruff check` on the new test: clean.

## Browser (Chromium, live serve, 8845)

- Initial: 9 items; 10 branch nodes (3 workspaces incl. `(no workspace)`, 7
  boards); all open (8 groups <= 12); 2 `/api/items` requests.
- Click board-a under alpha: hash `#/items?board=board-a&workspace=alpha`,
  list 3 items, tree unchanged (10 nodes), workspace+board highlighted, one
  new list request (tree reused).
- Click type requirement: hash
  `#/items?type=requirement&board=board-a&workspace=alpha`, list 2 items, tree
  still 10 nodes, three rows highlighted, one request.
- Click active type again: hash loses `type`, list 3 items; click active board
  again: hash `#/items?workspace=alpha`, list 5 items, only workspace active.
- Free text `rail`: list 0 items, tree refetched (`?q=rail&limit=1`), 2
  requests for that load.
- Tree request aborted via interception: muted note shown, 0 details, list
  still 9 items / 9 rows.

## Docs

`grep -n -i "sidebar\|facet\|filter" docs/browser-editor.md` -> only line 20
("The item list, the filters, and the **New item** form ... share the page")
and the `filter items…` picker text; there is no sidebar/facet description, so
no claim became false and the page is unchanged. Added
`changelog.d/editor-browse-tree.changed.md`.

## Not verified / notes

- Firefox not run (optional per task).
- Null board/workspace rows are presentational: the API has no null filter, so
  clicking one only clears that level. Flagged here rather than silently
  filtering the whole workspace.
- The free-text box refetches the tree on its existing `change` event (blur /
  Enter), not per keystroke.
