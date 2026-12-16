# boards-management front-end (feat/boards-ui)

Task: build the Boards management panel for `refdes serve`'s editor against
the fixed `/api/boards` contract (backend built in parallel; not present in
this checkout).

## What landed

- `static/boards.js` — `createBoardsPanel({api, el})`, create.js idioms
  (fetch-then-build, injected api for harnesses, createElement/textContent
  only). Rows in the returned (config) order: label (name), path, item count;
  up/down reorder (disabled at ends), inline rename (sends only changed
  fields; no-op Save sends nothing and closes), remove confirm (409
  `not_empty` relays the server message verbatim and shows "Remove anyway"
  only when the payload lists `item_count`; second POST sends `force:true`),
  top add form (name required client-side only for emptiness; server's 422
  text is the authority, shown verbatim in a red status line). After every
  successful op: re-render from the returned list and dispatch the shell's
  `refdes:rebuilt` window event.
- `static/app.js` — `#/boards` route in `parseRoute` + a `boards` branch in
  `renderRoute` mounting the panel into `detailPane`, mirroring the
  create-form mount (including `destroyLiveCalc`/`homeNavisToggle`/
  `homeSidePanel`).
- `static/filters.js` — "Boards" button in `renderSidebar`, below the scope
  row (the real home of the scope/filter controls).
- `static/boards.css` — rules for every class the panel builds; linked in
  `static/index.html` after `style.css`.
- `tests/test_editor_boards_ui.py` — node harness mirroring
  `test_editor_review_ui.py`: bodies built (add/omitted optionals, remove
  force flow, rename changed-fields-only, reorder), 422/409 rendering,
  disabled arrows at ends, plus the class-parity test vs boards.css and a
  static wiring test.
- `tests/test_serve_static.py` — the live-calc pin counted pane-clears in
  app.js (2); the boards mount is a third clear with the same teardown, so
  the pin is now 3 with the comment updated.
- CHANGELOG entry under Unreleased/Added.

## Post-op refresh hook (verified, not recalled)

`app.js` listens for `refdes:rebuilt` (window) at app.js:178-181
(`invalidateGroups(); renderRoute();`), and its poller dispatches the same
event at app.js:165-167. `boards.js` dispatches it after each successful op
so the sidebar scope groups refetch.

## Scout-map deviations observed (the map is not the territory)

- "index page in serve/server.py … link next to review.css": there is no
  `review.css` and the editor shell is the static `static/index.html` read
  by `server.py:1010`. Linked in index.html after style.css instead.
- "tests/test_editor_review_ui.py::test_every_class_the_panel_builds_has_a_
  layout_rule": that test does not exist (review.js classes have no rules at
  all). Wrote the parity test fresh: the harness walks every built state,
  collects class names, Python regexes boards.css for each.
- "sidepanel.js renders the left rail": sidepanel.js is the right docked
  panel; the left rail's filters are filters.js `renderSidebar` (app.js:84).
  Button placed there.
- Contract: POST responses say "200 board list" — ambiguous shape (bare
  array vs `{boards: [...]}`). The panel accepts both; tested both.
- Contract: remove 409 always carries `item_count`; the panel defensively
  withholds "Remove anyway" when it's absent (tested).

## Verification

- `pytest tests/test_editor_boards_ui.py tests/test_editor_review_ui.py
  tests/test_serve_static.py` green.
- Live smoke against `refdes serve` on a fixture: `/edit` links boards.css,
  boards.{js,css} serve 200, `GET /api/boards` is 404 (backend parallel) and
  the panel's meta line renders the graceful failure.
- Full suite: see final count in the task reply.

Task finished.
