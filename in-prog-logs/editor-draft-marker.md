# editor-draft-marker

Goal: the browser editor's item list marks a row whose item has an unsaved
draft, so you can see which items are dirty after switching away. Drafts are
per item and survive a switch (drafts.js, design D7) but nothing showed which
other items were still unsaved.

## What changed (src, 3 JS/CSS + 1 html)

- `drafts.js`: added a change broadcast — a `listeners` Set, `notify(handle)`,
  and `onDraftChange(fn)`. `notify` fires on every mutation path: setDraftField,
  setDraftBody, stampRevision, addDraftPin, draftLinkAdd, draftLinkRemove,
  draftLinkCancel, dropAppliedOp, clearDraft, discardCorruptDraft. Added
  `isHandleDirty(handle)`: reads the sessionStorage mirror directly for a
  handle not in memory, returns false for anything not a draft. It never
  populates `memory` and never runs `reportCorruptMirror`, so the marker probe
  cannot double-report a corrupt mirror or change what is persisted.
- `list.js`: a `rowsByHandle` registry rebuilt each render; `row()` appends a
  real `.item-draft` span (title + role=img + aria-label "unsaved changes");
  `refreshDraftMarkers()` toggles `.has-draft` on each row's li in place via
  `isHandleDirty`; `renderList` clears the registry at the top, applies the
  initial markers at the bottom (covers the sessionStorage-only post-reload
  case). `onDraftChange(() => refreshDraftMarkers())` subscribes at module
  scope — kept with the rows it owns, so app.js needed no change.
- `draftmark.css`: `.leftcol .item-draft` hidden; shown as a small dot when the
  row has `.has-draft`. Scoped under `.leftcol` like every list rule. Linked
  from index.html after the existing stylesheets.

## Why no app.js change

The subscription lives in list.js (module scope) next to the row registry, so
the list follows drafts without the shell wiring it. Verified the left-column
node harness (imports list.js) still runs: drafts.js module init only touches
`window.addEventListener`, and `isHandleDirty` guards the sessionStorage read
in try/catch (the left-column harness has no sessionStorage → returns false,
no marker, renderList unaffected).

## Tests (tests/test_editor_draft_marker.py, node harness)

Red-first: ran the harness against the pristine `origin/main` static dir
(git archive into .scratch/red-baseline) with REFDES_STATIC pointed there — the
4 feature-asserting tests failed (no marker, mutations no-op, Recent/All not
marked, reload mirror not marked). The 2 invariant tests (no DOM rebuild,
no double-report) pass on baseline because the baseline never rebuilds and
never probes; they exist to catch a regression in my change. All 6 pass green.

Scenarios (one fresh node process each, seeded sessionStorage, mirroring
test_serve_drafts_corruption.py): render, mutations (each path), recent, reload
(sessionStorage-only, memory untouched), corrupt (probe reports nothing;
opening is the single report; storage unchanged).

## Browser (real Chromium, 1400x900, scratch project on port 8819)

Recipe copied into .scratch/pptr (node_modules symlinked to the shared recipe).
Edit A, switch to B → A's row marker visible, B's not. Reload (same tab,
sessionStorage) → A's marker still visible with A never opened. Save on A →
cleared. Edit A again, Discard on A → cleared. Marker title/aria "unsaved
changes" on every row. Marker painted (computed display non-'none').

## Verification

- New test file: 6/6 green; red-first shown against the pristine baseline.
- Related suites (left column, draft mirror, corruption, revision, list rows,
  link undo): 55 passed.
- Full suite once: 6537 passed, 2 skipped.
- node --check on the two edited JS files.
- Docs, changelog.d fragment, this log.
