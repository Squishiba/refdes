- The browser editor's styled source now also styles `[[ID]]` references
  (blue and underlined, with an unknown project id in red and wavy), including
  a `DISPLAY-ID@key` composite, `#field` fragment and `|label`. `[text](url)`
  links, Navi markers (`<!--navi: …-->`) in an amber band, fenced code blocks
  (``` or ~~~, with nothing styled inside), `---` dividers, and blue list and
  quote markers with italic quote text are drawn too. The id list is fetched
  once from the same item-list data the editor already uses, never per
  keystroke.
