- **File splitting, phase 1 (parser + config).** A `.md` chunk can open with
  a `split:` manifest front-matter block and a `.yaml` list file with a
  `# refdes-split: {...}` tool-comment manifest; both name the logical
  file, part number and a `split_of` digest, are recognized as the tool's
  own record (never built as an item), and stamp every entry with the
  logical file. A recognized manifest counts as block 0, so a chunk's
  `defaults:` follows it. The project's new `split:` settings block
  (`by_default.<type>` / `files.<path>`: `max_entries`, `max_lines`,
  `date_span`, `number_range`, `markers`) validates at load. `refdes check`
  warns (never gates) when a configured file/chunk is over its trigger,
  and errors on a split group with a missing part, a missing digest, or
  chunks that disagree on `split_of` (an `of:` mismatch is warn-only).
  See docs/design/file-splitting.md §1-§2.
- **File splitting, phase 2 (the `split`/`merge` commands).**
  `refdes split <file> [--by entries=N|lines=N|id-range=N|date-span=TOK]
  [--at-markers] [--dry-run]` cuts a large item file into chunk files
  carrying the §1 manifests, and `refdes merge <file>`
  (`= split --undo`) merges them back byte for byte; `--replan` re-cuts
  an existing split carrying the original `split_of` forward. Every
  result is verified in memory before any file is written (chunk
  arithmetic reproduces the original bytes, the chunks reparse to the
  same items with the same diagnostics), a tampered digest makes the
  merge refuse and touch nothing, and chunk files are written before
  chunk 1 so a mid-run crash never truncates the pre-split file.
  `--by numbers=`/`--by dates=` (the design doc's spellings) are
  accepted aliases. See docs/design/file-splitting.md §3, §5.
