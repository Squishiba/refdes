# serve-items-groups

Task: add `groups` to the `/api/items` JSON payload — one `{workspace, board,
type, prefix, count}` per distinct (workspace, board, type) among the filtered
items, so a later client can render a selectable/filterable sidebar tree. Server
slice only; no `static/*.js`.

## Reproduce
Built `.scratch/groups-proj/`: workspaces alpha/beta, boards board-a/board-b,
types requirement/decision/note, plus items with null workspace and null board.
Ran `refdes --no-write -c … serve --no-open --port 52381 --token-file …` with an
absolute `PYTHONPATH=<worktree>/src`, then `curl -H "X-Refdes-Token: …"`.

Before (keys): `['filters','total','limit','items','facets','facet_totals']` —
no `groups`; `facets` were independent flat counts (type requirement 4, boards
board-a 3 / board-b 2), no joint counts.
After: `groups` appended; e.g. `{workspace:"alpha",board:"board-a",
type:"requirement",prefix:"REQ",count:1}` and null workspace/board rows sorting
first.

## Rule chosen for filters vs counts
Existing facets are cross-filtered: a facet's counts ignore only its own filter.
`groups` combines three dimensions, so that rule has no single analogue. The
goal sentence ("items that match the current filters") plus "a filter narrows
groups" decided it: `groups` is grouped from the full matched list, applying
**every** active filter, the same set `total`/the page use. Documented in
`filters.type_groups` and the module docstring. So `?board=board-a` narrows
`groups` to board-a rows (verified by curl and test).

## Implementation
`src/refdes/serve/filters.py`: new `type_groups(project, items)` over the
already-filtered list; reads `item.workspace`/`item.board` exactly as the
existing workspace/board facets do. Prefix from `project.types[type].prefix`,
null when the type/spec/prefix is absent. Sort key `(workspace is not None,
workspace or "", board is not None, board or "", type)` gives nulls-first at
each level. `items_payload` adds `"groups": type_groups(project, matched)`;
existing keys untouched.

## Tests
`tests/test_serve_api.py`: new `grouped` fixture (two boards, two workspaces,
three prefixed types, a `bare` type with `prefix:` null, null workspace/board
items) and three tests. Red first: all three failed with `KeyError: 'groups'`;
after the change all pass. Covers exact rows/prefixes/counts, null
workspace/board ordering, `limit=1` leaving groups at the full 9, and
`?board=board-a` narrowing to 4 rows (total 5).

## Docs / notes
`docs/design/browser-editor.md` (the only doc mentioning facets) gained a
`groups` bullet from the curl output. Changelog fragment
`changelog.d/serve-items-groups.added.md`. No `static/` change.

Difficulty: first serve run omitted `-c` and served the repo's own project
(20 items); restarted against the scratch config. Nothing left unfinished.
