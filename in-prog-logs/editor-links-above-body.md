# editor-links-above-body

Move the editable structured-link pickers directly under an item's field table
(above the body) instead of at the bottom of the Edit block, and make the
candidate list taller.

## Reproduction

Read on 2026-12-03: `src/refdes/serve/static/item.js` built head -> field table
-> body -> `editor.node` (Edit block). `editor.js` appended the Save/Discard
bar, messages, then `createLinksSection(...)`, so the picker sat after the
whole body and the Save bar. `.link-candidates` in `style.css` was 180px.

Served a scratch project (`.scratch/proj`, four items, a decision with
`satisfies: [requirement]` and a `log` type) on port 8791 and drove Chromium
(puppeteer-core). Before-change geometry from the old code would place the
picker below the body; the new test's red run pinned it: after the change,
table=1, links=3, body=2 until item.js mounted the section up top.

## Change

- `editor.js`: `createLinksSection` is still built for an editable form, but
  no longer appended to the Edit block; exposed as `editor.linksSection`.
  Early (read-only) return now carries `linksSection: null`.
- `item.js`: mounts `editor.linksSection` after the field table and before the
  Body section. Read-only item renders no section/heading.
- `style.css`: `.link-candidates` max-height 180px -> 320px. Nothing else.
- Kept links.js untouched: draft ops, one Save, conflict screen,
  `refreshStatus`/`stampRevision` wiring all unchanged.

## Tests (red first)

New `tests/test_editor_links_above_body.py` runs the REAL served modules under
node (renderItem over editor.js/links.js) with a DOM stub. Red before the
change: `assert 3 < 2` (links below body). Green after. It also pins a
read-only item: no `.links-edit`, no editable "Links" heading, no body control.

`tests/test_editor_link_undo.py` and
`tests/test_editor_empty_link_target_types.py` were finding the picker inside
`editor.node`; updated to search `editor.linksSection` (Save/draft assertions
unchanged). Related run: 97 passed. Full suite once before push: 6459 passed,
2 skipped. `ruff check` on the touched test files: clean.
`tests/test_crossplatform_lint.py`: 26 passed.

## Browser check (Chromium, headless, /usr/bin/chromium)

- DEC-001 (editable): top offsets fields=179, links=223, body=816, save=1763;
  `.links-edit` is not inside `.edit-block`; candidate max-height computed
  320px. Add REQ-002 -> one pending "will add" row and status "unsaved";
  Discard clears it and the API still shows only REQ-001. Add again + Save ->
  status "saved" and the API shows REQ-001 + REQ-002.
- LOG-001 after `refdes build` sealed it: no `.links-edit`, no `.body-edit`,
  no editable "Links" heading, no Save; Edit block carries the sealed reason.
- Not verified: Firefox (optional). No drag/scroll pixel check; geometry is
  the `getBoundingClientRect().top` ordering above.

## Docs

`grep -n -i "link|picker|body" docs/browser-editor.md`: the page has no claim
about where the pickers sit (only a general item-view summary and the
formatting bar/Save placement), so no docs change was needed. Changelog
fragment added at `changelog.d/editor-links-above-body.changed.md`.
