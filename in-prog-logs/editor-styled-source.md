# W7a: styled markdown source behind the body textarea (design D11)

Task: first half of W7. Overlay machinery plus the W7a token classes; W7b adds
references, links, Navi markers, fences, rules and list/quote markers.

## What landed

- `src/refdes/serve/static/highlight.js` — a pure tokeniser
  (`tokenize(text, calc)` -> `{text, cls}` tokens; joining the text gives the
  input back) and a mount that wraps the existing body textarea in a
  `.hl-layer`: the highlighted copy behind, the textarea on top with
  transparent text and a visible caret. The tokeniser's two extension points
  are marked `LINE TOKENS` and `INLINE TOKENS`.
- W7a classes: bold/italic (light-grey markers), strikethrough, inline code
  (grey band), calc spans (blue band) and headings (bold dark blue, same
  size). Unterminated markers stay plain; inline code is consumed whole, so
  `**` and `:=` inside it stay literal.
- `highlight.css` (linked from `index.html` right after `style.css`). Bands are
  background-only; no token adds padding, margin or a border, so no glyph
  advance or line height moves.
- Calc bands: `live-calc.js` converts the server's whole-span `start`/`end`
  (line-relative) to document offsets with the same `cpToUnits`/`lineStarts`
  path it already used for the result slot, and pushes them through
  `area._refdesHighlight.setCalcMarks({text, ranges})`. No second parser. The
  layer draws nothing before a response and nothing when its snapshot no
  longer matches the textarea.
- Copy styles are copied from the textarea's computed font/padding/border in
  JS, and the copy's right is padded by `offsetWidth - clientWidth` (minus the
  left border) so the scrollbar never steals a glyph column. Scroll is synced
  both axes; a redraw is skipped unless text, width or the calc ranges change.
- Redraw triggers: typing and format-bar Case A (input event), format-bar Case
  B (its synthetic input event), Fill Case A (input), Fill Case B
  (`pushCalcMarks` after the splice), draft restore and a same-item re-render
  (mount re-adopts the carried textarea's layer), Discard (re-render sets the
  value then mounts). Every `.value =` on the body textarea is at
  `editor.js` (`area.value = shown`), `formatbar.js:118` and `live-calc.js`
  (Case B splice).
- `item.js` appends `bodyArea._refdesLayer || bodyArea` in both editable
  branches, and `destroyLiveCalc` now also detaches `.hl-layer` (the layer owns
  textarea listeners and observers; a re-render re-mounts it). This is the only
  item.js change and it is why the two existing listener-count assertions in
  `test_editor_live_calc.py` and the one `lineStarts(` count in
  `test_serve_static.py` were updated.

## Tests

`tests/test_editor_styled_source.py` (node harness, red-first: against the
pre-change static tree it fails with `ERR_MODULE_NOT_FOUND` for highlight.js):
tokeniser round-trip, every class, bold-in-heading nesting, code containing
`**`/`:=`, unterminated markers, exact calc-band offsets and none when stale,
mount/cache (same text+width no rebuild; typing / format-bar splice / Fill /
Discard each rebuild), the carried-layer re-adopt, the live-calc hook end to
end, and a read-only body offering no body control. Plus a static wiring test.

## Docs / changelog

- `docs/browser-editor.md`: the body paragraph now says the markdown is
  styled, and a new "Styled source" section describes what is styled and the
  constraints. Grepped `textarea|body edit|markdown|styled|highlight|plain
  text`; the create form's "plain textarea" is still true and unchanged.
- `changelog.d/editor-styled-source.added.md`.

## Browser checks (real Chromium, `refdes serve` on port 8817)

Scratch item `.scratch/proj` (REQ-STY-001) with a heading, bold, italic,
strike, inline code, a long wrapped line, two inline calcs and ~16 filler
lines; checked at 1400 and 1366 px. `.scratch/shots/w7a-<width>-top-visible.png`
and `w7a-<width>-visible.png` make the textarea text red over the copy.

- Coincidence: a caret mirror at the same viewport spot vs a DOM Range over
  the copy glyph, 9 characters, before and after scrolling by 204 px: max
  |dx| 0.016 px, max |dy| 0 px (well inside 1 px). Wraps land together.
- W6 row level: row 0 `rowTop == spanLastTop` (167 px); the second span on
  the same line stacks at +24 px (the row height), so every row is level or
  stacked down as D10 requires.
- Scroll: `scrollTop 204` -> copy transform `translate(0px, -204px)`.
- Typing / selection / undo: typed a heading, copy showed `hl-head`; a
  selection 3..8 worked; two Ctrl+Z steps reverted the text and the copy.
- Format bar: Bold on a 7-char selection wrote `**…**` and the copy drew
  `hl-bold`; copy text matched the value.
- Fill: one stale row's Fill button wrote `= 4 V`; the copy followed.
- Console: only a `/favicon.ico` 404 (not a module).

Deliberate difference from the mockup: a calc band covers the server's span
content (inside the backticks), not the backtick markers, because those are
the offsets the route hands over. The body textarea has no placeholder, so
the "placeholder still readable" rule is defensive only (the CSS keeps one
readable if a future caller sets it).

## After #511 (side panel) and #512 (unsaved marker) merged

Plain `git merge origin/main`; conflicts only in index.html (kept both
`highlight.css` and `sidepanel.css` after style.css) and browser-editor.md
(kept the styled-source and side-panel paragraphs). Read the merged item.js:
the side panel's below-body rewrite keeps `source.appendChild(bodyArea.
_refdesLayer || bodyArea)` and the else-branch twin exactly once, and
`destroyLiveCalc` still detaches `.hl-layer` on every clear path.

Re-ran Chromium at 1400 and 1366 with the panel **open and collapsed** (body
width 390->672 and 370->638): a plain-text Range mirror vs the copy glyph
agrees to max |dx| 0.016 px, |dy| 0 px in both states and back, and after a
204 px scroll. (A one-character `<span>` caret mirror first reported a false
one-word wrap: the inline boundary moved the break; the Range mirror matched
the copy and the screenshot.) W6 rows stay level/stacked: open row0
221=221, row1 245 (row0 +24); collapsed row0 167=167, row1 191. Fill, typing,
undo and the format bar still work; only the favicon 404 in the console.
