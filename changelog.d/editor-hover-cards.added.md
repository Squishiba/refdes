- The browser editor's body now shows hover cards for `[[ID]]` references and
  `[text](url)` links. Hovering a reference for a quarter of a second shows its
  id, type, board, title, status dot, stage and check, an **Open** link and the
  *Ctrl/⌘ + click to open* hint, using the rows the id list already fetched (no
  request per hover); an unknown id says so only when the id list loaded
  complete. A link card shows the address. **Ctrl/⌘ + click** opens a reference
  as an item link and a link in a new tab with `noopener`, but only for `http`,
  `https` and `mailto`; a plain click still places the caret and a drag still
  selects text. Cards close on scroll, **Escape**, typing, or leaving the span
  and card, and do not outlive the item view.
- Fixed: the styled source no longer paints `[[ID|x]y]]` or a bare/broken `@`
  as a reference when the server would reject it (only a composite
  `DISPLAY-ID@key` is kept). A forced id-set refetch that fails is now retried
  on the next mount instead of the old set short-circuiting it.
