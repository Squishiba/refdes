- The browser editor's `workspace ▸ board ▸ type` scope selectors are no longer
  cut off. The sidebar holding them was a shrinkable flex item whose basis was
  its own content height, so a list of many items squeezed it down to a few
  pixels and only a sliver of the scope row stayed visible (worst on a
  short, scaled laptop screen). The sidebar now keeps its content height, and
  the list is the half that flexes and scrolls.
- The scope dropdowns are wider: they used to cap at `118px`, which clipped
  longer board, workspace and type names. They now use the width of the row,
  and the search box, scope row, attention line, **Filters** panel and filter
  chips no longer pad inside the sidebar's own padding, so the row has that
  width to use.
