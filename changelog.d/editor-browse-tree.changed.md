- The browser editor's sidebar now browses items as one workspace -> board ->
  type tree instead of three flat Type / Board / Workspace facets. A row's
  prefix is shown beside its type; clicking a workspace, board, or type filters
  the list, and clicking the active row clears that level and below. The tree
  is fed by a second `/api/items` request that drops the three grouping
  filters, so it stays open after a selection instead of collapsing to the
  chosen board.
