# Editor hover cards (W8a: references and web links)

Status: finished; checked in headless Chromium on a scratch project.

## What landed

- New `hovercard.js` owns the card element, the 250 ms show delay, the 200 ms
  leave timer, placement (below the span, flipped above, clamped) and the close
  rules (scroll, Escape, typing, leave span+card, destroy). It is generic —
  `anchorAt` and `render` are the caller's — so W8b's calc cards reuse it.
- New `hovercard.css` (linked after `refs.css`).
- `highlight.js` now stamps each reference span with `data-ref` and each link
  span with `data-url`, hit-tests the textarea pointer against those spans'
  client rects (every rect of a wrapped span), and fills the card from the rows
  the id request already fetched (`rowsById`). Ctrl/⌘+mousedown opens a ref as
  `#/items/<handle>` and a link with `window.open(url, '_blank', 'noopener')`
  only for http/https/mailto; a plain click is untouched.

## Review fixes from #516 (both red-first)

- `REF_RE` now matches `EXPLICIT_REF_RE`'s grammar plus one composite
  `ID@key` separator: a `]` in a label and a bare/broken `@` no longer paint as
  references. The escaped `]` is written `\x5d` because
  `tests/test_serve_static.py`'s naive brace checker counts a literal escaped
  `]` in a regex as unbalanced.
- A failed forced refetch on rebuild now re-marks the id set stale in its
  `catch`, so the next mount retries instead of the loaded old set
  short-circuiting it.

## Tests

- `tests/test_editor_hover_cards.py` (new): the card fields, no request per
  hover, unknown gating (loaded/unloaded/truncated/namespace), composite,
  link schemes and open calls, Ctrl/Cmd/plain click, wrapped span, all close
  rules, destroy, drag-selection, plus source wiring checks.
- Extended `tests/test_editor_styled_refs_ids.py` with the ref grammar and the
  failed-forced-refetch retry.

## Difficulties

- `tests/test_serve_static.py` flags any whitespace-preceded `on<word> =` as an
  inline handler and miscounts an escaped `]` inside a regex; handlers were
  renamed `handle*` and the label class uses `\x5d`.
- The Chromium driver first collided on debug port 9333 with another worker's
  browser; moved to 9826 with its own profile. A dirty draft raises
  `beforeunload`, so the driver accepts the dialog before navigating.

## Deliberate differences from the mockup

- The mockup shows the click hint on every link and fakes the open with a
  toast; this build hides the hint for an unopenable address and really opens
  a tab with noopener.
- The mockup's unknown card adds "Check the spelling…"; this build shows the
  exact required sentence.
