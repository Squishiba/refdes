# editor-live-calc-column (W6 / D10)

Status: done; review fixes applied, CI green. Live calc results now sit in a
column beside the body text, Calcpad-style, built on the real `POST /api/item/<ref>/calc`
payload and the real `live-calc.js` controller (no mockup evaluator/sample
data was ported).

## What changed

- `live-calc.js`: exported pure helpers `statusKind`, `summaryText`,
  `defaultColumnWidth`, `clampColumnWidth`, `stackRowTops`, `spanEndTop`;
  added the body-box strip pieces (`head`, `empty`, `divider`), a hidden
  wrap mirror, `bindLayout`, drag/resize, scroll sync, and the D10 row
  kinds. Debounce, autofill preference, session fallback, staleness guards,
  Fill and auto-fill are untouched.
- `item.js`: wraps the existing textarea in `.body-box` (header strip +
  source / divider / results column) and hands the pieces to the
  controller. The textarea is not replaced; only its placement changed.
- `livecalc.css` (new, linked after `style.css`): body box, strip, column,
  banded rows, empty state; compact one-rule-per-line like `style.css`.
- Docs: `docs/browser-editor.md` "Live calc results" section and intro;
  `docs/math.md`'s "panel under the textarea" line; round 1 also caught the
  two design docs that said "under the body textarea".
- `changelog.d/editor-live-calc-column.changed.md`.
- Tests: new `tests/test_editor_live_calc_column.py`; adapted
  `tests/test_editor_font_setting.py` `barBeforeArea` to document order
  (the bar used to be a sibling of the textarea; it now sits above the
  body box, still before the textarea).

## Status mapping (real -> D10)

- server `ok` -> green ✓
- server `stale` -> amber, `≠ stored`
- server `error` + message matches `stored result missing` -> blue
  "not stored yet"
- every other server `error` -> red with the server message

## Verification

- Node tests: red-first shown by pointing `REFDES_STATIC` at the pre-change
  modules (old `live-calc.js` lacks the exports; harness fails), green on
  the branch. Covers status mapping, summary text, width clamp, wrapped
  last-rect and same-line stacking, empty state, toggle persistence.
- Full suite: `pytest -q -n 4 --dist worksteal` (run once on the final
  tree). Focused files iterated throughout.
- Headless Chromium (puppeteer-core, scratch serve on port 8813,
  `refdes --no-write serve`): at 1400 and 1366 px, wrapped and stale rows
  are level with their text rows (deltas 0,0,3,0 px on the clean fixture;
  the 3 px is the intended same-line stacking). Two calcs measured on one
  visual line stack by the first row's full rendered height (desired equal,
  gap 21 px = row height, no overlap). Fill rewrote the stale slot, typing
  recalculated (`1 result · 1 stale`), the divider grew the column
  326 -> 390 px, Hide persisted across a new page, a 12-result summary
  ellipsized with the toggle still visible at 230 and 200 px, and a
  `--refdes-editor-size` change re-placed the rows. Screenshots under
  `.scratch/pptr/`.

## Review

Round 1 moved the toggle into the strip per the orchestrator, pinned
same-line stacking, and fixed the docs. Round 2 re-asserted `[hidden]`, made
the rows follow the body font, added the calculator icon and the `<code>`
example, and froze rows while stale. Round 3 moved the autofill control to
the strip and the notes under the box so the rows track spans the full
textarea.

## Difficulties / notes

- Absolute row alignment needs the rows track to start at the column top and
  span the full textarea; the autofill control and notes live outside the
  column (strip and under the box) so nothing shrinks the track.
- The PR-size gate counts every added `src/` line, including CSS; the
  final total is 348 (budget 350), which drove the compact stylesheet and
  helper style.
- Existing node DOM stubs have no layout APIs, so `recompute()` skips when
  `getBoundingClientRect` is absent; the browser run exercises the real
  mirror.
