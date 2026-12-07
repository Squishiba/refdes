# W7b — styled source: references, links, Navi markers, fences, lists

Slice W7b (design D11, second half), branch `feat/editor-styled-refs`, port
8824. Built on W7a (#510).

## What landed

`highlight.js`:

- `[[REF]]` — inner text blue underlined (`hl-ref`), red wavy
  (`hl-ref-bad`) when the id is not in the project. Parsing mirrors
  `build.EXPLICIT_REF_RE` (id, `#field`, `|label`, `fig:`/`cite:`), plus the
  composite `DISPLAY-ID@key`, which resolves by its key or display half.
  Namespaces are never red (we cannot verify figure ids).
- `[text](url)` — `hl-link` on the label, grey `[`, `](url)`.
- Navi markers `<!--navi: ...-->` — `hl-navi` amber band, one line, exact
  `MARKER_OPEN`/`COMMENT_CLOSE` from `navis.py`; a marker inside a code span
  stays code.
- Fenced code (``` and ~~~, `inline_calc.FENCE_OPEN_RE`/`FENCE_CLOSE_RE`) —
  opening/closing line `hl-fence`, body `hl-codeblk`, nothing inline inside.
- `---` (three+ hyphens) — `hl-hr`.
- List markers (`-`, `*`, `+`, `N.`) — `hl-li`; quote `>` → `hl-qmk`, rest
  `hl-quote` italic.

Known ids: `setKnownIds` takes what `/api/items` returns (`id`, `handle`,
`key`); `loadKnownIds` fetches that same list once per page (never per
keystroke) and caches it, re-fetching on `refdes:rebuilt`. Until it loads,
`knownIds` is null and nothing is marked unknown.

Carry-over fixes from W7a's review (each with a failing test first):

- `bands()` now sorts, drops empties and merges overlapping ranges before
  drawing, so an unsorted/overlapping pair cannot repeat a slice.
- Calc bands keep the token's classes (`hl-head … hl-calc`), so a calc in a
  heading stays a heading.
- `pushCalcMarks()` count raised to >= 4 (the definition counts).
- `copyAria` is now asserted.
- A width change is now tested to rebuild the copy.

New CSS in `refs.css` (linked after `highlight.css`); docs
`browser-editor.md` "Styled source" updated; `changelog.d` fragment added.

## Tests

`tests/test_editor_styled_source.py` extended red-first: the first run failed
with `setKnownIds is not a function`; the second failed because `refKnown`
read the module cache instead of the passed set (fixed). Final: the styled
source test passes, as do live-calc, live-calc-column, format-bar, navis
panel and the cross-platform lint.

## Real Chromium (CDP, port 8824)

A scratch hardware project under `.scratch/proj` (REQ-001 with every class,
BND-001 known, GONE-9 unknown). Driven with a hand-written CDP script
(`.scratch/cdp.mjs`, Chromium headless, viewports 1400 and 1366, side panel
open and collapsed). For each case:

- copy height == textarea `scrollHeight` (574/574, 412/412, 592/592,
  430/430);
- the first→last visible glyph delta matches a plain mirror of the value
  (dy 522, 360, 540, 378; dx 14), so wraps and advances coincide;
- textarea scrolled to the bottom, copy text still the value;
- refs render blue/red, navi amber, fences/code blocks grey, `---` divider,
  list/quote markers blue, quote text italic.

The one measurement wrinkle: the copy's trailing `\u200b` height keeper (and
the `\n` glyph) are skipped as "visible glyphs"; comparing them had shown a
spurious one-line offset.

## Review round

The reviewer caught that the rebuild refetch could never run: it set
`knownRequest = null` then called `loadKnownIds()`, which returned early while
`knownIds` was a Set. Reworked to `loadKnownIds(force)` with a `knownSeq`
guard: a rebuild forces a fetch, the old set stays until the new response
lands, and an older response that resolves late is ignored. A malformed or
failed request changes nothing and is retried on the next mount/rebuild. A
truncated page (`items.length < payload.total`) now sets no id set, so nothing
is painted red. Docs and the changelog now say plainly that this is a second
`/api/items?limit=5000` request (the list itself asks for 500).

A second review round found the rebuild-when-no-body-is-mounted hole: the
listener only fetched when `layers.size`, so creating an item with the item
view closed left the set stale and the next mount reused it. The listener now
marks the set stale on every rebuild and the next mount forces the fetch
(immediately if a body is open). Tests also pin each composite half alone,
`#field`/`|label`/unknown-with-fragment variants, the handle half, a zero
fetch ceiling across input events, and refs.css after highlight.css.

`tests/test_editor_styled_refs_ids.py` pins the fetch lifecycle with a fresh
module per case: not-loaded, success, truncated, rebuild, rebuild-with-no-
layer, out-of-order, malformed-retry and network-retry. Both rebuild cases
were shown red against the old listener (`NEW-2` stayed red) and green after
the fix.

Chromium: with the page open on REQ-001, `[[REQ-009]]` was red; writing a new
REQ-009 item file on disk made the serve rebuild and the ref turn blue with
the URL unchanged (no reload). GONE-9 stayed red.

A late review of W7a also asked to pin both `bodyArea._refdesLayer || bodyArea`
mounts in `item.js` (the calc-column branch and the plain fallback), not just
one substring. The wiring test now requires two occurrences plus each exact
`appendChild` statement; reverting only the `source.appendChild` line made it
fail (`assert 1 == 2`), and restoring it passes.

## Deliberate differences from the mockup

- The mockup's regex only handles bare `[[ID]]`; the real build follows the
  server's `#field`/`|label` forms and composites. Namespaces are not red.
- The mockup toggles fences on ``` only; the real build also honours ~~~,
  matching `inline_calc.py`.
- Known ids come from `/api/items` (`id`/`handle`/`key`), not the mockup's
  in-memory `items`.
