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

## Review round

Both chunks returned CHANGES REQUESTED. Fixed: (1) `calc-hovercard.css` now
out-specifies the later sheets (`.hl-inner .hl-calc-hot`,
`.hovercard .hovercard-status-*`) since it loads right after style.css — the
hot band fill and badge colours now actually apply (getComputedStyle confirms
`#c2d9ff` band vs `#e3eeff` plain, `#7a5a00` stale badge); (2) spanR now has a
real result pair so the Fill-gate's status half is isolated; (3) the span-side
outline now fires on mousemove immediately, not on the card's onShow, with its
own 200 ms grace and a force-close on scroll/typing/Escape that also resets
live-calc's pointer tracking; (4) the re-render no longer falls back to
`rowHotId`, so a no-band row stays unlit; (5) stale pointer state is reset in
the close path; (6) tests add same-id coalescing, the immediate outline, a
results-side no-card assertion, after-Fill outline clearing, a distinctive
card-name assertion, and exact call-site static checks; (7) the name/value
detail fixes (CSS margin instead of collapsed spaces, greedy stored regex,
` = ` separator split).

## Review round 2

Chunk 2 approved; chunk 1 flagged a real high bug. Fixed: the render cache key
now includes each row's status/computed/message/result offsets, so a field edit
that changes a row without moving its span rebuilds the band and an open card is
re-rendered from the fresh row (`refreshOpenCalcCard`), so the card and Fill use
the new value. Also: the span hover is rAF-throttled with a `!calc` early return;
`calcExprUnit` handles the compact `=4 V` separator and ignores comparison `=`;
a `new` row shows its computed value and an "add a stored result" note; and the
duplicate-name same-line id collision was checked and left (diagnostic-only
edge, server flags duplicates; not worth the lines). Red-first: removing the
refresh call makes the field-edit card test fail on the old status.

## Review round 3

Fixed: docs/changelog no longer claim the outline survives auto-fill/Fill (it
clears on the input, like typing — that behavior is intentional); the row-side
clear now defers through the same cancelable grace as the span side, so
row -> card within the window keeps the outline; docs now say the outline is
independent of the card and appears on hover, card after its delay; the CSS
comment now credits higher specificity, not link order; and the recompute test
changes an UNHOVERED span's content so the band genuinely rebuilds (red-first:
removing the re-apply makes `bandA` false) plus a typing-close assertion.

Skipped on purpose (agreed low value): duplicate same-line name id collision
(diagnostic-only, server flags it); `uses`/`used by` absence not pinned (honest
omission); harness running twice / module cache (runtime only); the
`hotRows(...)` name nit, stale module docstring scope, and brittle CSS-selector
pins (cosmetic).

## Result

Done. src/ added lines 348 (under the 350 gate).
