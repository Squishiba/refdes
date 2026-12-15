- The browser editor's New Item page gained a collapsible **LLM Review**
  panel (`review.js`, mounted by `create.js` below the Create button):
  *Load / Copy LLM prompt* fetches the copy-pasteable review prompt
  (`GET /api/review/template`, scoped by the optional Board/Workspace
  selects) and copies it to the clipboard when the browser allows it;
  pasting the LLM's YAML reply back and pressing *Validate* previews the
  planned import (`dry_run`), and *Import review* writes it, linking
  straight to the created item. Server validation errors render as plain
  text and the pasted YAML is kept for a fix-and-retry. The panel is a
  closed `<details>` and fires no request until a button is pressed.
