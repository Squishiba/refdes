- `GET /api/items` now returns `groups`: one `{workspace, board, type, prefix,
  count}` row per distinct workspace/board/type combination among the items that
  match the active filters, sorted by workspace, then board, then type (nulls
  first), with the type's declared prefix (or null when it has none). Counts
  cover every matching item, not just the `limit` page, so a client can render a
  selectable, filterable workspace/board/prefix tree without joint-count queries.
