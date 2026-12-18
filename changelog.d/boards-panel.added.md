### Added

- **Board management in the editor.** A new Boards panel (`#/boards`,
-
  reached by the Boards button under the sidebar's scope controls) lists the
-
  project's `boards:` registry in config order with each board's label, path
-
  and item count, and offers add, rename (name/path), remove -- with a
-
  confirm step that relays the server's not-empty refusal and only offers
-
  "Remove anyway" when the refusal lists the count -- and up/down
-
  reordering, all over `GET/POST /api/boards`. The server's answers are the
-
  authority: every successful op re-renders from the returned board list
-
  and refreshes the sidebar's board scope through the existing rebuild
-
  signal.
