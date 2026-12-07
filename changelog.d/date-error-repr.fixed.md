- `refdes check` now shows a date value as the author wrote it. YAML turns an
  unquoted ISO date into a `date` object, so a date field in a project whose
  `date_format:` is not ISO, an enum field holding a date-shaped word, a
  `tags:`/`options:`/`tasks:` entry, a citation `page:`, a link target, an
  `on_change:` mode, an item `type:`, a `supersedes:` target's status, and a
  hand-edited lockfile record all reported `datetime.date(2026, 1, 5) is not
  a valid date` -- a Python constructor call, not the keystroke. They now say
  `2026-01-05`. Quoted strings keep their quotes.
