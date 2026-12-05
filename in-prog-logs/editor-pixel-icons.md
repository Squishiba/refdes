# Editor pixel icons (W1, design D13)

Status: implemented, tested, browser-checked; PR open.

## What changed

- New `src/refdes/serve/static/icons.js`: the design's canonical 12x12 grids
  copied verbatim from `docs/design/editor-compact-layout/icons.js` as a
  frozen `ICONS`, the floor-centring helper `center()`, and `icon(name)` that
  builds a 24x24 `<svg class="ico">` with `document.createElementNS` (one 2x2
  `<rect>` per lit cell; `#` = `currentColor`, `o` = `var(--accent)`; unknown
  name returns `null`). The SVG is built with createElementNS/textContent, no
  innerHTML. A guarded `createElement` fallback exists only for the node
  harnesses that have no namespace-aware document; the browser always takes
  the createElementNS path (a test asserts the NS calls).
- New `src/refdes/serve/static/icons.css`, linked from index.html right after
  style.css: `.ico` is 24px/block/crisp; icon-only format buttons centre;
  Save/Discard/Navis toggle are inline-flex with a 6px gap; the Navis toggle
  (solid primary) sets `--accent:#fff` so its lit pixels stay visible.
- `formatbar.js`: `makeButton()` maps ops to icons. Icon instead of text for
  bold, italic, strike, code, fence->codeblock, heading, list->bullets,
  numbered, quote, link, table, hr, calc, image, source. Each keeps its
  aria-label and gains a matching title. reference/figure/span/value/navi have
  no matching icon and keep their text.
- `editor.js`: Save and Discard get icon + text (wrapped in `.btn-text` spans
  so the label survives the icon child in both real DOM and the test stubs).
- `navis-panel.js`: the toggle gets the plane icon + its existing text; the
  label moved into a span so `label()` updates it without wiping the icon.
- Docs: the formatting-button table and the calc/image/source bullets now
  describe icons and accessible names. Changelog fragment added.

## Verification

- Red-first: `tests/test_editor_pixel_icons.py` failed with
  `ERR_MODULE_NOT_FOUND` for icons.js before the change; both tests pass after.
  The one existing claim made false — `test_editor_format_bar.py`'s
  `fenceLabel == "```"` — was updated to assert the icon + "Code block" aria.
- Full suite: 6489 passed, 2 skipped (the documented `-n 4 --dist worksteal`
  run). Ruff clean on the touched test files; cross-platform lint 26 passed.
- Chromium (puppeteer-core, /usr/bin/chromium, port 8811, `refdes serve
  --no-write` on a scratch project): 18 icons, 826 rects, all svg 24x24,
  `shape-rendering: crispEdges`, every rect 2x2 CSS px on an integer 2px
  local grid at DPR 1; all 15 icon format buttons show an icon and keep
  aria-label+title; Save "Save", Discard "Discard draft", Navis "Navis (0)"
  all keep text beside their icon. Screenshots: format-bar, save-bar,
  navis-toggle, editor-1400. The mockup toolbar renders the same glyph shapes.
  The only console 404 was the browser's own /favicon.ico.
- Review round 1 (both reviewers, no functional bugs) tightened the tests to
  pin each button's icon identity (rect signature vs `icon(<expected>)`) and
  the grids' verbatim match to the design's `icons.js` (parsed in node),
  exact-pinned the 27-name set, added title/name checks for Save/Discard/Navis,
  null-guarded the icon appends in editor.js/navis-panel.js, and corrected the
  changelog/docs wording.
- Review round 2: Save/Discard gained `title` (D13), the harness now checks
  that icon() rects sit at 2*c,2*r from `center(grid)` (plain + accent), each
  icon button has exactly one `svg.ico`, and createElementNS is counted as a
  delta around one icon() build.

## Difficulty / notes

- Existing node harnesses never stubbed `document.createElementNS`, and ~18
  of them import editor/formatbar/navis; the guarded fallback in icons.js
  avoids editing all of them (and conflicts with parallel slices).
- The FakeNode textContent getter prefers children over its own text, so
  "text + appended icon" needed label spans for Save/Discard/Navis; this also
  matches how a real textContent read concatenates.
- Absolute icon x/y can be fractional when the surrounding panel is, but each
  cell is exactly 2 CSS px and the pixels are on a 2px internal grid, which is
  the crispness that matters; measured and reported.

## Deliberate differences from the mockup

- The mockup puts every icon in one `.tb` row. The real editor keeps its
  existing two rows (12 core + 8 refdes), so calc/image/source sit in the
  refdes row. The glyphs themselves are identical.
- Save in the current editor is a light-blue button (solid-primary Save is
  slice W3), so its accent window stays accent-blue rather than white; the
  `--accent:#fff` rule is applied to the solid Navis toggle, where a white
  accent is required.
