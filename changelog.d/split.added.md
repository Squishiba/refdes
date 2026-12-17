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
