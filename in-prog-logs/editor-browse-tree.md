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
  (drops those three, keeps every other filter, appends `limit=1`),
  `renderBrowse`, `updateBrowse`, and helpers. Tree is workspace -> board ->
  type with native `<details>/<summary>`; the filter button inside `<summary>`
  calls preventDefault so it filters without toggling. Workspace level omitted
  when every workspace is null; prefix null shows just the type. All levels
  open at <= 12 type rows, otherwise the active path. Counts on
  workspace/board are sums of their type rows. One `rowIsActive` predicate
  drives both the highlight and the click, so a highlighted row always clears
  its level and below, including partial deep links (`?board=`/`?type=` treat
  an unset ancestor as matching). `(no board)` / `(no workspace)` rows are
  muted non-clickable spans with a title: the API has no null filter value.
- `app.js`: the tree is a second `/api/items` request. The list and the other
  facets render as soon as the list answers; the Browse block is filled when
  the tree resolves, with a stale-response guard, so a slow/hung tree never
  delays the list. A cache-hit navigation already rendered the real tree, so
  it skips the second render. Cached by non-grouping query; a free-text/tag
  change refetches. A failed tree yields `null` -> muted note. Cache
  invalidated on `refdes:rebuilt` / `refdes:stale-calc`.
- `style.css`: new rules appended directly after `.facet-count`; a
  `.browse-summary > .facet-value` rule added in the first commit was dropped
  in the second (the net diff vs base is additions only).

## Red/green

Initial red: the node harness failed 8/8 with `renderBrowse is not a function`.
Round-1 red: 7 partial-deep-link / static-row tests failed. Round-2 red: the
partial-link click test failed before the shared predicate. Round-3 added
Loading / updateBrowse / preventDefault-spy / open-all-boundary coverage and
the cached-render skip (no tree behaviour change). Green now: 23 passed;
related files: 162 passed; `ruff check` clean. Full suite once before push:
6485 passed, 2 skipped.

## Browser (Chromium, live serve, 8845)

- Initial: 9 items; 10 branch nodes; all open (8 groups <= 12); 2 requests.
- Click board-a under alpha: list 3, tree unchanged, workspace+board active,
  one new list request (tree reused). Type click: list 2, tree unchanged,
  three rows active. Click active type/board again clears down the path.
- Free text `rail`: list 0, tree refetched (`?q=rail&limit=1`), 2 requests.
- Partial links: `#/items?board=board-a` and `#/items?type=requirement` each
  highlight every matching row (list 5).
- Null rows: 3 `SPAN.browse-static` with titles; clicking one leaves the hash.
- Hung tree: list rendered 9 items in 88 ms (`Loading…`); aborted -> note, list 9.
- Cached grouping click added one `.browse` node; a free-text change added two
  (render + updateBrowse), confirming the cache-hit skip. Firefox not run.

## Docs

`grep -n -i "sidebar\|facet\|filter" docs/browser-editor.md` -> only line 20
("The item list, the filters, and the **New item** form ... share the page")
and the `filter items…` picker text; there is no sidebar/facet description, so
no claim became false and the page is unchanged. Added
`changelog.d/editor-browse-tree.changed.md`.

## Notes

- Null board/workspace rows are presentational text, not filters (API has no
  null value); a type row under such a branch drops the null dimension, so the
  list can exceed that row's count.
- Known limit, left as-is: disclosure state resets on re-render.
