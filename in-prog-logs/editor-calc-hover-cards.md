# W8b: calc hover cards and cross-highlighting

Design D12, second half; slice W8b, depends on W8a (#518, merged). Port 8827.

## What landed

- `highlight.js` threads a per-range id (`line:name`) from live-calc's rows to
  the `.hl-calc` band (`data-calc-id`) and keeps the row object on the span.
  `normalizeRanges()` merges only consecutive ranges with the *same* id, so two
  different spans that touch stay two bands; `bands()` clips hits against the
  cursor so a different-id overlap (which cannot actually occur) still never
  emits a glyph twice.
- The calc card reuses W8a's `createHoverCard` unchanged: name, status badge
  (live-calc's `statusKind`), value in large type, `text says …` when stale,
  the expression/unit, and Fill when live-calc's own `fillable()` gate says so.
- Cross-highlight is id-based, owned by the highlight layer. live-calc's row
  hover calls into it; the layer paints the row back through
  `paintCalcHot()`. Both sides re-apply by id after a rebuild, so the outline
  survives a recompute and clears (with the card) when the span is gone.
- New `calc-hovercard.css` (outline via box-shadow, so no glyph advance) linked
  after `style.css`; `hovercard.css` had no outline rules.
- `/calc` carries name/status/computed/message only (`build._preview_inline_span`),
  so `text says` comes from the stale message and the expression/unit are split
  from the span's own text for display, never evaluated. No `uses`/`used by`:
  the response has no dependency field. This is the deliberate difference from
  the mockup's toy evaluator.

## Tests

Red-first: with `highlight.js`/`live-calc.js` restored to HEAD the new
`test_calc_hover_cards_and_cross_highlighting` crashed on a null band (no ids),
then passed with the change. Extended `tests/test_editor_hover_cards.py` (same
FakeNode harness): touching different-id ranges, span→card→row outline,
row→span outline, Fill-gate parity (row and card), survive/clear on recompute,
no-offset span lights nothing, close rules re-armed per trigger, Fill through
the card. W8a tests still green; itemCalls total updated for the new mounts.

## Browser check

Headless Chromium, puppeteer-core, `refdes serve --no-open --port 8827` on a
scratch project (`.scratch/proj`) with `Va`(ok) and `Vb`(stale) adjacent on one
line plus `Vc`(ok). Hovering each span showed its card and outlined exactly
that span and row; hovering each row outlined that row and span; the adjacent
spans highlighted independently; Fill turned `7 V` into `6 V`, closed the card
and cleared the outline. Screenshots in `.scratch/pptr/shots/`. The outline CSS
was confirmed applied via `getComputedStyle` (the only 404 is `/favicon.ico`).

## Caveat

A zero-separator pair (`` `a``b` ``) is a single multi-backtick code span per
the server's `code_span_ranges`, so it cannot be two calc spans. The browser
fixture separates the two adjacent spans with one space; the no-merge property
is tested directly with touching ranges.

## Result

Done. src/ added lines ~290 (under the 350 gate).
