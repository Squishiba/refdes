- While the side panel is a rail, one line under the item header's metadata
  summarises the outgoing links: `governed_by BND-THM-001 · part_of, refines:
  none · edit links`. The ids open their item, verbs with nothing on them
  group as `…: none` (editable verbs, plus a read-only item's own verbs),
  and **edit links** opens the panel on
  its Links tab (an item with no editable link verbs reads **show links**).
  The line is one row (a long list clips with an ellipsis and
  **edit links** stays in place), absent while the panel is open, and it
  follows every collapse and expand at once.
- Fixed: the rail now marks which tab is open (the accent edge was left
  transparent); the Links tab shows one "Links" heading instead of two
  stacked; the Links count follows pending (unsaved) link adds and removes
  immediately; and a side panel rebuild that restores the scroll position no
  longer pulls back a reader who has started scrolling.
