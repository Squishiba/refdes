- The browser editor's item view now has a docked side panel on the right with
  **Links**, **Checks**, **Coverage** and **Preview** tabs, opening on Links.
  The link pickers and the outgoing/incoming lists, the checks and diagnostics,
  coverage, and the rendered preview moved out of the old blocks below the
  body; the live calc column and the Save bar stay where they were. The Checks
  tab label shows the failing-check count, and the preview iframe is created
  only when its tab is first shown.
- The side panel collapses to a 46 px rail of tab icons with a toggle in the
  same top-right spot, and a rail icon opens its tab. The rail shows the link
  count and a red failing-check count. The open tab and the collapsed choice
  are remembered per browser; a window narrower than 1200 px starts as a rail,
  and an explicit expand lasts until the page reloads. A re-render keeps the
  open tab, the rail state, the panel's scroll position and focus in a link
  picker.
