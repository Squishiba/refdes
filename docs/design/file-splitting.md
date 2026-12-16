# Optional file splitting for long multi-entry files

Status: Proposed — design pass 1, 2026-12. No implementation.

Owner decisions (Jared, 2026-12), taken as constraints, not options:

- splitting is **optional** and applies to **any multi-entry file**, not only logs;
- it must be **configurable, reversible, and constantly editable**: merge back,
  re-split, move entries between chunks;
- triggers (any configurable subset): **max lines per file, max entries per
  file, date span, item-number ranges, manual split markers**;
- the motivating case is a `log.md` past ~500 lines becoming unwieldy.

Everything below is claims about current behavior, cited to the code on
`main` as of this pass (0.8.1). `refdes schema` prints the merged *item* JSON
Schema, not the config schema; nested config validation is
`configcheck.validate_settings`, called from `schema.load_project`
(`schema.py:783`, `configcheck.py:19-24`).

## 1. The model

Today: `items/**/*.md` holds one or more items, each YAML front-matter plus a
markdown body (`parse.py:5`), split by `md_front_matter_blocks`
(`parse.py:1575-1651`); a closing `---` does double duty as the next item's
opener (`parse.py:1629-1632`), fenced code protects `---` lines
(`parse.py:1517-1539`), the first block may be file-wide `defaults:`
(`parse.py:1687-1713`) and a `section:` block retypes what follows
(`parse.py:1793-1827`). Discovery is a plain walk of `items/`
(`parse.source_files`, `parse.py:1969-1992`); each item records
`source_file`/`source_line` from the file it was parsed out of
(`parse.py:1246-1249`, `model.py:596-597`).

**A logical file is an ordered set of chunk files on disk plus a manifest
carried in the chunks' own front matter.** A split of `items/logs.md` becomes:

- chunk 1: `items/logs.md` — the original file, truncated at the split point,
  bytes otherwise untouched (its `defaults:`/leading prose keep their place);
- chunks 2..N: `items/logs.02.md`, `items/logs.03.md`, …, each opening with a
  manifest block, then the entries it carries, verbatim.

**Manifest choice: a `split:` front-matter block in each chunk, not a sidecar
`.refdes/` entry.** Argued:

1. Chunk files are *authored content*; `items/` discovery never consults any
   sidecar (`parse.py:1969-1992`), so grouping must be readable from the files
   themselves. A `.refdes/splits.yaml` would make a plain `git mv` of a chunk
   a silent desync — nothing in the file says what it belongs to.
2. `.refdes/` is tool state, mostly derived and regenerable
   (`boards.yaml` records last-built board, `boards.py:9-16`; `schema.json`,
   seals, ids). The committed-marker exceptions (`keys-adopted.yaml`,
   `adopt.py:21-27`) mark *state transitions*, not authoring structure.
3. Self-description survives copy, shallow clone, and export — living-notes'
   own rationale for content-addressed history ("works in exports and shallow
   clones", `docs/design/living-notes.md` §model; decision 3 on Git).

The manifest block uses the existing single-key marker-block pattern
(`_only_key`, `parse.py:628-645`; precedents `defaults:` and `section:`):

```markdown
---
split: {file: logs.md, part: 2, of: 3, split_of: 9f2ac1…}
---
```

`file:` names the chunk-1 basename (the logical identity), `part:` is the
authoritative order (`of:` is a cross-check, warn-only). The parser must learn
to recognize a block whose only key is `split:` as a marker, not an item —
today such a block would build as an item with unknown field `split:` —
exactly the shape `section:` already solved (`parse.py:1793-1827`). A
recognized split block counts as block 0 for the `defaults:`-must-be-first
rule (`parse.py:1687-1713`): a split chunk's `defaults:` block follows it.
The `.md` serialization is v1 scope; `.yaml` list files (bulk items sharing
`defaults:`, `parse.py:8`) are deferred (§6 phase 3, Q1).

## 2. Configuration (`refdes-project.yaml`)

All project settings live in `refdes-project.yaml` (`schema.py:65-77`); a new
top-level key joins `_KNOWN_SETTINGS` (`schema.py:79-87`; unknown keys are a
hard error, `schema.py:232-237`), is validated in `configcheck.py:19-24`, and
lands on `Project` beside `sigfigs` (`model.py:1154-1183`).

```yaml
split:
  by_default:            # per-type defaults, keyed by item type
    log:
      max_entries: 50            # entry blocks per chunk
      max_lines: 400             # SourceText lines per chunk file
      date_span: 3mo             # newest-minus-oldest date: within a chunk
      number_range: 100          # ids.split_id numbers per chunk (ids.py:110)
  files:                 # per-file overrides, keyed by logical path
    items/logs.md:
      max_entries: 25
      markers: true              # honour manual split markers in this file
```

Semantics per trigger:

- `max_entries` / `max_lines`: counted over what the parser already computes —
  blocks (`parse.py:1575-1651`) and lines (`textio.SourceText`,
  `textio.py:123-141`). Chunk boundaries land only between entry blocks.
- `date_span`: from each entry's `date:` field (optional on `log`,
  `standards/hardware/v3/base.yaml:295`); an undated entry travels with the
  dated entry above it, a leading undated run opens the first chunk.
- `number_range`: `ids.split_id` (`ids.py:110`), per declared prefix; an entry
  with no display id yet (pending, `parse.py:2014-2026`) counts into the
  chunk its file position puts it in.
- `markers`: a block whose only key is `split: true` between entries forces a
  break (same marker-block mechanism; recognized only where
  `files.<path>.markers` is on, off by default so prose `---` rules stay
  literal — `parse.py:1721-1725` keeps them safe by default).

Precedence: `files.<path>` beats `by_default.<type>` beats "no splitting"
(the default posture — adopting the feature never reorganizes a project that
did not ask, matching how `boards:`/workspaces opt in, `boards.py:7-10`).
Triggers are a union: any one exceeded plans a break. Enforcement is **report
+ command**, not a build gate: `refdes check` gains a warning naming files
over their limits; nothing auto-writes (load-time writing is the key-minting
posture, `loader.py:104-115`, far too strong here).

## 3. Operations: `refdes split`

```
refdes split <file> [--by entries=N] [--by lines=N] [--by dates=<span>]
                    [--by numbers=N] [--by markers] [--dry-run]
refdes split <file> --undo          # merge all chunks back into the original
refdes split <file> --replan        # re-cut chunks to current config
refdes merge <file>                 # alias of --undo
```

`<file>` names a chunk, its logical file, or a not-yet-split file. `--by`
repeats; given flags override config for this run. `refdes split <file>
--dry-run` prints the planned chunk boundaries (ids and line counts) without
writing, following `refdes keys adopt --dry-run` ("show the complete plan
without writing", `refdes keys adopt --help`).

Atomicity, in the established shape:

- `cli.main` wraps every writing command in `project_write_lock` before the
  load (`cli.py:4300-4308`, `write_lock.py:19-85`); the editor saves take the
  same lock (`serve/edit.py:355-360`). `split` needs no new lock, only the
  `--no-write` refusal (`cli._refuse_no_write`, `cli.py:99`).
- Compute the whole plan in memory, verify the full result, and write
  nothing until every file is proven — the `revise.apply()` safety model
  verbatim (`revise.py:22-27`), and the multi-file precedent
  (`keys adopt`: "Any failure restores every touched file",
  `refdes keys adopt --help`).
- Each file lands with `textio.atomic_write_text` (temp + fsync + replace,
  `textio.py:361-388`); chunk 1 is rewritten last, from the verified plan, so
  a mid-run crash never truncates the pre-split file. Verification re-runs
  `md_front_matter_blocks` over the in-memory concatenation, requiring every
  item to construct identically: patcher guarantee 5 generalized to the file
  set (`patcher.py:14-25`).

Git story: chunk files are ordinary tracked files; a split is one modification
(chunk 1 truncated) plus N−1 additions, a merge the reverse. The tool writes
the working tree only, never stages, commits, or `git mv`s. The manifest's
`of:` cross-check is what tells `refdes check` a chunk was renamed or deleted
behind the tool's back — a warning naming the missing part, never a repair.

## 4. Invariants

- **ids and keys are untouched.** Entries move as byte-identical spans; the
  `id:`/`key:` lines travel inside them. Key minting and link expansion are
  content-driven, keyed per item (`loader.py:104-143`), and `id`/`key` are
  patcher-protected fields (`patcher.py:44-49`). No id is allocated, renamed,
  burned, or rewritten; `former_ids` is not involved.
- **A sealed entry's bytes never change.** Sealing locks the entry's *content
  hash* (`seal.verify`, `seal.py:435-568`; the hash payload is
  type/fields/links/body with whitespace-normalized body,
  `build._hash_payload`, `build.py:2318-2396` — no file path), and the seal
  record's key line must still match (`seal.py:133`, `seal.py:527-531`). A
  verbatim move therefore cannot redden a seal; a split that *re-emitted* text
  could. Hence the hard rule: split points fall only between entry blocks,
  entry text is copied, never re-serialized (the patcher's contract: "never
  serializes an untouched value", `patcher.py:9-11`); the post-write
  verification re-hashes every sealed item and refuses the operation on any
  hash move. The editor's refusal to *edit* sealed items (`edit.py:491-495`,
  `seal.is_sealed`, `seal.py:407`) is a mutation rule, not a location rule —
  splitting is not an edit of the entry.
- **Order.** Entry order is manifest `part:` order, then file order within a
  chunk. Log/thread order is content-driven (`follows:` edges,
  `docs/design/living-notes.md`), not file-position-driven, so thread views
  (`refdes thread`) and the worklist (`refdes work`) are unchanged by design.
- **`source_file` changes; board/workspace do not.** Items in chunks 2..N
  report the new `source_file` (`parse.py:1246-1249`); diagnostics,
  `refdes ls`, and audit lines simply name the chunk
  (e.g. `build.py:293`). Chunks live in the same directory, and
  board/workspace scope derives from directory segments only
  (`boards.py:37-72`), so the board manifest sees no move (moves are
  warnings anyway, `boards.py:11-16`). Site pages are per item slug
  (`{item.slug}.html`, `render.py:422`) — no URL churn. History snapshots
  keep the source location they captured (`history.py:301`); they are
  never rewritten, and the next capture records the chunk.
  `provisional_handle` embeds `source_file:source_line`
  (`model.py:722-739`) — in-memory only, never persisted, so it follows
  automatically.
- **Editor.** The save contract is per *file*: `expected_revision` is the
  revision "of the target FILE" (`edit.py:181`), `file_revision` is sha256 of
  its bytes (`edit.py:340-346`), a mismatch is a `Conflict` with a diff and
  "nothing is merged" (`edit.py:487-489`, save steps 1-7 `edit.py:13-45`),
  under the same disk lock a split holds (`edit.py:352-360`). One file = one
  textarea stays mechanically true: each chunk is a file; a save racing a
  split gets the ordinary `Conflict` and reloads. "One logical file = one
  textarea" is an editor-surface projection (chunk tabs), not storage — Q3.

## 5. Reversibility

`refdes split <file> --undo` must reproduce the original file **byte for
byte**. The construction makes this a theorem, not a promise:

- The split is a *cut on line boundaries between entry blocks* — a pure
  redistribution of original lines, plus a tool-inserted manifest block at
  each chunk head (chunks 2..N; chunk 1 keeps its original head bytes). No
  line is re-emitted: the `textio` fidelity contract ("LF stays LF",
  `textio.py:200-234`) exists to protect edits (`textio.py:1-41`); a copy
  never enters it.
- Manifest lines inserted into an existing head (chunk 1 case, re-split) take
  the neighbour's line ending, the documented rule for inserted lines
  (`textio.py:25-32`, `SourceText.ending_at`, `textio.py:179-187`;
  `append_ending`, `textio.py:292-308`). CRLF files split as CRLF.
- A file whose last line has no trailing break: that ending belongs to the
  last chunk's last line (`textio.py:259-284`), and the merge's concatenation
  restores exactly that byte shape.
- The merge strips exactly the recorded manifest blocks, concatenates chunks
  2..N onto chunk 1's bytes, and verifies the reconstruction in memory —
  against the manifest's recorded `split_of` (sha256 of the pre-split bytes;
  (the first split's value derives from the file as found) — before writing
  anything, refusing loudly on mismatch with all files untouched. No git
  dependency; git is the human's second layer (living-notes decision 3,
  `docs/design/living-notes.md`).
- `--replan` (move entries between chunks, change triggers) re-cuts from the
  current chunks; the digest of the *logical* content is preserved across
  re-cuts, so reversibility survives any edit sequence.

## 6. Implementation phases

Phase 1 — parsing + config (read-only):
- `parse.py`: recognize the `split:` marker block (pattern of `section:`,
  `parse.py:1793-1827`); expose logical grouping in the parse result; split
  blocks count as block 0 before `defaults:`.
- `model.py`: `Item.logical_file`/`split_part` fields; `Project.split`
  settings beside `sigfigs` (`model.py:1154-1183`).
- `schema.py` (`_KNOWN_SETTINGS`, `schema.py:79-87`) + `configcheck.py`
  nested validation of `split:`.
- `check`: over-limit warning + manifest cross-check (missing/duplicate
  `part:`, `of:` mismatch, digest present).
- Tests: `tests/test_split_parse.py` (marker blocks, fences, `defaults:`
  ordering, CRLF fixtures).

Phase 2 — `refdes split` (the writer):
- new `split.py`: plan (cut points per triggers) → verify (reparse equality,
  sealed-hash re-check, digest) → write via `textio.atomic_write_text`;
  `--dry-run` plan print.
- `cli.py`: register `split`/`merge`, `_refuse_no_write` (`cli.py:99`); the
  lock is inherited from `cli.main` (`cli.py:4300-4308`).
- Tests: `tests/test_split_roundtrip.py` — byte-exact split→merge identity on
  LF/CRLF/mixed/no-trailing-newline fixtures, sealed-log fixtures green,
  board scoping intact, load-write idempotence (`loader.load_tree`).

Phase 3 — surface + extensions:
- editor: logical-file view (chunk tabs) in `serve/` (Q3);
- `refdes audit`: split-manifest section beside board/workspace moves;
- `.yaml` list files (each chunk re-emits shared `defaults:`; byte-reversal
  via recorded inserted text) — gated on Q1.
- Docs: user page (`docs/splitting.md`) + `docs/config`-area settings
  reference (`docs/schema-reference.md`), `docs/cli-reference.md` entry.

## 7. Open questions for the owner

1. **`.yaml` list files.** Byte-reversible splitting of list files (shared
   `defaults:`, `parse.py:8`) requires re-emitting a `defaults:` header per
   chunk. Accept v1 = `.md` only, list files get a "not splittable yet"
   diagnostic?
2. **Enforcement teeth.** Proposed: `check` warns, never blocks, and only the
   explicit command re-cuts. Should an over-limit file ever be a release-gate
   rule (`release_gate:`, `schema.py:291-338`) instead of a plain warning?
3. **Editor surface.** Is the per-chunk textarea (today's mechanical truth,
   §4) acceptable for v1, with the logical-file view as phase 3 — or must the
   editor show one logical file immediately?
4. **Manual-marker spelling.** Reusing the marker-block mechanism with
   `split: true` as its own `---` block is the minimal-parser choice; is it
   distinctive enough in prose-heavy files, or should it be
   `split-here: true` (a distinct word, at the cost of a second marker
   concept)?
