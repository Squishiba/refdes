# W4a — docked side panel (Links / Checks / Coverage / Preview)

Task: build the D8 panel shell from docs/design/editor-compact-layout.md and
move the blocks item.js still rendered below the body into its tabs. W4b (the
link summary line) and W5 (the new link editor) are out of scope.

## What landed

- New `src/refdes/serve/static/sidepanel.js` + `sidepanel.css` (linked right
  after `style.css`). The panel is 380 px on the right of the item pane,
  absolutely positioned inside `.editor`; the item pane reserves its width
  through `.detail.sidepanel-host` (380 px / 46 px rail) so the item keeps its
  own scrollbar. A 0.16 s width/margin transition animates the rail.
- Tabs Links · Checks · Coverage · Preview, opening on Links. The Checks label
  carries the failing-check count; the Links label carries the outgoing link
  count. The rail shows both counts (failing in red).
- Failing count = `checks` with `ok === false`. Diagnostics are not added: a
  failing check also travels as a `check_violation` diagnostic (build.py emits
  both), so adding diagnostics would double-count the same failure, and other
  diagnostics are not checks.
- `editor.linksSection` moved from between the fields and the body into the
  Links tab, unchanged (W5 replaces it). Outgoing/Incoming, coverage, checks,
  diagnostics and the preview link moved in as the same nodes. The preview
  iframe is a factory called only when the Preview tab is first shown.
- Collapse state and open tab persist in `localStorage` via
  `storage.js:browserStorage()`. The page-session state lives on the host pane
  so it survives re-renders; below 1200 px a fresh page starts as a rail,
  while an explicit expand wins for the page session (re-render included) and
  a reload returns to the rail.
- Re-render survival uses update.js: `data-edit-key` on each link-picker
  filter (focus), the existing focus capture/restore, and a new
  `captureScroll`/`restoreScroll` pair keyed on `data-scroll-key`. The restore
  re-applies itself via MutationObserver while the picker's async candidate
  rows grow the scroller; without that, the first synchronous apply clamps to
  0 because the candidates have not loaded yet.
- `item.js` changes are the panel mount plus two capture/restore lines; the
  link picker append above the body is removed. `app.js` homes the panel on
  the create and empty routes, matching `homeNavisToggle`.

## Tests

- `tests/test_editor_side_panel.py` (new): default tab, four tabs, failing
  count, tab persistence, collapse/expand/rail click, narrow default,
  lazy iframe, re-render tab/rail/scroll/focus, read-only items, and a link add
  in the tab reaching the Save bar and saving. Red on origin/main (13/13 new
  and updated tests fail; item.js at main has no sidepanel module); green
  after.
- `tests/test_editor_links_above_body.py` updated: the pickers now live in the
  panel's Links tab instead of between the fields and the body, and a
  read-only item still renders no picker.
- Affected existing suites also pass: compact header, live calc, live calc
  column, format bar, font setting, pixel icons.

## Browser (headless Chromium, scratch project on port 8818, --no-write)

- 1400 px: four tabs, Links default, Checks badge `1` red, link badge `2`;
  panel 380 px; no iframe until Preview is clicked (then one iframe); collapse
  to 46 px with four rail icons and both counts; rail Checks click re-opens
  the Checks tab. Navis panel opens over the panel (navis z 10 > panel z 6,
  rects overlap).
- 1100 px: starts as a 46 px rail; a rail click expands to 380 px on Checks;
  a real rebuild re-render keeps the expanded state and the Checks tab; a
  second re-render keeps the Links scroll position (1619 px) and focus in the
  filter (`sidepanel:link-filter:0`).
- Preview tab: the threaded preview's task pane toggle and the serve bar are
  present inside the iframe. The task pane is rendered *inside* the preview
  page, below the panel's chrome, so it cannot collide with the rail.
- Save path: against a writable scratch copy (port 8819; keys minted first so
  composite targets are writable), an add through the Links-tab picker shows
  `Unsaved: 1 link change`, Save returns 200, the bar hides, and
  `items/logs.yaml` gains `BND-PWR-001@1k3zp8sey48` under LOG-P-001's
  `addresses`. The first attempt was refused 422 because the scratch project
  had no surrogate keys; that is the expected editor rule, not a panel bug.
  Minting keys fixed it; the main 8818 server stayed on --no-write as asked.

Screenshots: `.scratch/pptr/shots/` (1400-links/checks/coverage/preview/rail/
expanded-checks, 1400-navis-over-panel, 1100-rail/expanded/rerender,
8819-unsaved/saved).

## Notes / deliberate differences

- The rail's toggle sits at the top of the column (CSS `order:-1`) so it
  occupies the same top-right corner in both states; the mockup does the same.
- Diagnostics are listed in Checks but are not counted in the badge (reason
  above).
- The scratch project needed a two-entry thread (`follows:`) before the
  preview carried the task pane; a lone log entry is not a thread.
- Layout: the panel is absolutely positioned in `.editor` and the item pane
  reserves its width with a margin, rather than being a flex sibling as in the
  mockup. item.js renders directly into `#detail`, and W3's test pins the Save
  bar as that pane's last child, so a sibling panel would have restructured
  children the earlier slices own. The visual result at 1400/1100 px matches
  the mockup (panel 380, rail 46, toggle top-right in both states).
