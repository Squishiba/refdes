### Fixed
- The LLM Review panel (New Item page) opens aligned and readable. It was
  built with CSS classes that had no stylesheet behind them, so it rendered
  in browser-default styling: fixed-width textareas, inline selects, and an
  unaligned stack. Scope selects now align label-to-control in a grid, the
  prompt/YAML/destination boxes fill the panel width, and status and problem
  lines use the editor's standard colors.
