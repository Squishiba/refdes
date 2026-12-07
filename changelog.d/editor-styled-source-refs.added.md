- The browser editor's styled source now also styles `[[ID]]` references
  (blue and underlined, with an unknown project id in red and wavy), including
  a `DISPLAY-ID@key` composite, `#field` fragment and `|label`. `[text](url)`
  links, Navi markers (`<!--navi: …-->`) in an amber band, fenced code blocks
  (``` or ~~~, with nothing styled inside), `---` dividers, and blue list and
  quote markers with italic quote text are drawn too. The id list is a second
  `/api/items?limit=5000` request (the item list asks for 500), made once per
  page and again when the project rebuilds, never per keystroke; a truncated
  answer marks nothing unknown.
