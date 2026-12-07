# date-error-repr — invalid-date errors show the value as written

Task: `refdes check` said `datetime.date(2026, 1, 5) is not a valid date`
when YAML had already turned an unquoted date into a `date` object.

## Reproduction (real `refdes check`, not a unit test)

`.scratch/repro/` — hardware@3, `date_format: DD/MM/YYYY`, a requirement
with `last_reviewed: 2026-01-05` unquoted:

```
ERROR   items/req.yaml:2 [REQ-001] — last_reviewed: datetime.date(2026, 1, 5) is not a valid date; expected DD/MM/YYYY
```

`.scratch/repro-all/` covers the wider class (enum, tags, options, tasks,
task state, citation page, link target, section type, `on_change` mode,
`on_change fields`, unknown type, `supersedes` status warning, lockfile
record). Pre-fix (installed refdes) that project prints **14** messages
containing `datetime.date(`; post-fix **0** — every one names `2026-01-05`.

## Fix

`dates.describe_value()`: a `date`/`datetime` renders as its plain ISO text
(`isoformat()`), everything else keeps `repr`, so strings stay quoted
exactly as before. (`datetime` is a `date` subclass, so one `isinstance`
covers both.)

Sites changed (all reproduce with the scratch projects):

- `build.py` (validate_items): enum value, date value, `options:` entry,
  `tasks:` entry, task `state:`, citation `page:`, `list:` entry.
- `parse.py`: link-target list entry, section type conflict, `on_change:`
  `mode:`, `on_change fields.<f>:`, unknown `type:`, and the
  scalar-into-a-collection-field preview (`tags: 2026-01-05` →
  `it was given a date 2026-01-05`, the 60-char truncation kept). The last
  one was the single miss in the first pass, found in review.
- `status_links.py`: the single and the listed `supersedes:`/`selects:`
  status warnings.
- `citations.py`: lockfile record `sha256:`, `fetched:`, `kept_copy:`,
  `bytes:`.

## Checked and left alone (with reason)

- str-coerced at the source, already plain: `id:` (`_resolve_id_value`),
  `former_ids:` (parse.py:1262), `board:`/`workspace:` hints
  (parse.py:1292-1294 — probe showed `board: '2026-01-05'`), page
  front-matter `board:`/`workspace:` (pages.py:147), `str(entry['path'])`,
  `cite_id`, task ids, check keys (`str(key)`), cross-item `{str(value)!r}`.
- Key/name positions, not values: duplicate-key `record.key`, `unknown
  field {key!r}`, `unknown link {verb!r}`, prefixes, type names in
  schema/config diagnostics.
- Guarded, date can't reach the message: citations `item: {target!r}`
  (`isinstance(target, str)` above), `blocked.py` settled-status info
  (the status shown is a settled vocabulary string), `on_change: {value!r}`
  scalar branch (`isinstance(value, str)`), post-resolve board/workspace
  moves (undeclared hints are reported and cleared by resolve first).
- `dates.parse_date` call sites: chains/render/links/threads swallow the
  `ValueError` for sort keys (no value in a message); `cli.py --as-of`
  formats an argv string, not a YAML value.
- Duplicate-key value echoes use the raw scalar *text* from the node
  (already plain), not the resolved value — pinned by a test I wrote,
  watched pass pre-fix, and removed as not-a-bug.
- Scope boundary: project-config settings (`schema.py` `date_format:`,
  `sigfigs:`, ...), body-block parameters (`blocks.py`), calc literals,
  editor-API values, paths and ids in journals/navis — settings and
  code-path values, not item field values.

## Tests

`tests/test_date_value_in_messages.py`, red-first: 19 tests, 18 red before
the change (each failure quoted the `datetime.date(2026, 1, 5)` repr), all
green after; one quoted-string test green on both sides (pins that strings
keep the quoted form). Full suite once: 6550 passed, 2 skipped. Ruff on
touched files: 9 findings, all pre-existing lines, none on changed lines.
