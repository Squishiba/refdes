# Added

- `tasks:` rows may carry three optional review annotations:
  `severity:` (one of `critical`, `major`, `minor`, `nit`,
  `question`), `location:` (free text naming where the finding lives)
  and `note:` (the reviewer's response/resolution). Plain
  `{id, text, state}` rows are unchanged everywhere: the JSON Schema
  gains the keys as optional properties (unknown keys stay rejected),
  the threads projection carries an annotation through only when the
  row carries it as a non-empty string (an absent annotation stays
  absent — no null keys), and the task pane renders a coloured
  severity pill, a muted monospace location tag and an indented note
  block only for rows that have them.
