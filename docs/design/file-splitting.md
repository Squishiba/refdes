# Optional file splitting for long multi-entry files

Status: Decided — design pass 2, 2026-12, to be implemented (v1 scope:
`.md` + `.yaml`, logical-file editor view). The owner's four answers of
2026-12 are recorded in §7 and wired through §1, §2, §4 and §6.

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

- chunk 1: `items/logs.md` — the original file, truncated at the split
  point; the manifest block is the tool's one addition (recorded, §5), and
  every original byte below it is untouched (`defaults:`/leading prose
  keep their place);
- chunks 2..N: `items/logs.02.md`, `items/logs.03.md`, …, each opening with
  the manifest block, then the entries it carries, verbatim.
Every chunk self-describes — chunk 1 included — so no chunk is orphanable.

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
`.yaml` list files split under the same model and are **v1 scope** (§7.1).
A list file is a mapping document with `defaults:` and an `items:` list
(`parse_list_file`, `parse.py:1859-1869`, `parse.py:1879`), and YAML
comments are invisible to that structural loader, so chunk manifests here
are comment lines: each chunk opens with the tool's line
`# refdes-split: {file: reqs.yaml, part: 2, of: 3, split_of: 9f2ac1…,
preamble: <bytes>}`, and chunks 2..N then carry a **verbatim copy** of
chunk 1's preamble — the original head bytes up to the first entry's start
(`defaults:`, `items:`, any comments) — so every chunk's entries inherit
identically, and the merge is byte arithmetic over the recorded spans
(§5): the manifest records the byte length of every inserted region, and a
verbatim copy is information-preserving by construction.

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
  dated entry above; a leading undated run opens chunk 1.
- `number_range`: `ids.split_id` (`ids.py:110`), per declared prefix; an entry
  with no display id yet (pending, `parse.py:2014-2026`) counts into the
  chunk its file position puts it in.
- `markers`: a block whose only key is `split: true` between entries forces a
  break (same marker-block mechanism; spelling decided, §7.4; recognized
  only where `files.<path>.markers` is on, off by default so prose `---`
  rules stay literal — `parse.py:1721-1725` keeps them safe by default).

Precedence: `files.<path>` beats `by_default.<type>` beats "no splitting"
(the default posture — adopting the feature never reorganizes a project that
did not ask, matching how `boards:`/workspaces opt in, `boards.py:7-10`).
Triggers are a union: any one exceeded plans a break. Enforcement is
permanently **report + command** (decided, §7.2): `refdes check` gains a
warning naming files over their limits — never a release-gate rule — and
nothing auto-writes (load-time writing is the key-minting posture,
`loader.py:104-115`, far too strong here).

## 3. Operations: `refdes split`

```
refdes split <file> [--by entries=N] [--by lines=N] [--by dates=<span>]
                    [--by numbers=N] [--by markers] [--dry-run]
refdes split <file> --undo          # merge all chunks back into the original
refdes split <file> --replan        # re-cut chunks to current config
refdes merge <file>                 # alias of --undo
```

`<file>` names a chunk, its logical file, or a not-yet-split file, of
either serialization (§1). `--by` repeats; given flags override config for
this run. `refdes split <file>
--dry-run` prints the planned chunk boundaries (ids and line counts) without
writing, following `refdes keys adopt --dry-run` ("show the complete plan
without writing", `refdes keys adopt --help`).

Atomicity, in the established shape:

- `cli.main` wraps every writing command in `project_write_lock` before the
  load (`cli.py:4300-4308`, `write_lock.py:19-85`), and editor saves take
  the same lock (`serve/edit.py:352-360`); `split` needs no new lock, only
  the `--no-write` refusal (`cli._refuse_no_write`, `cli.py:99`).
- Compute the whole plan in memory, verify the full result, and write
  nothing until every file is proven — the `revise.apply()` safety model
  verbatim (`revise.py:22-27`), and the multi-file precedent of
  `keys adopt` ("Any failure restores every touched file", `--help`).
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
- **Order.** Entry order is manifest `part:` order, then file order within
  a chunk. Thread order is content-driven (`follows:` edges,
  `docs/design/living-notes.md`), not file position, so `refdes thread` and
  `refdes work` are unchanged by design.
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
- **Editor (v1, owner-required, §7.3): one logical file = one textarea.**
  Today's contract is per *file*: `expected_revision` is the revision "of
  the target FILE" (`edit.py:181`), `file_revision` is sha256 of its bytes
  (`edit.py:340-346`), a mismatch is a `Conflict` with a diff and "nothing
  is merged" (`edit.py:487-489`, save steps 1-7 `edit.py:13-45`), under the
  same disk lock a split holds (`edit.py:352-360`). The logical save
  generalizes each piece: the request carries `expected_revisions:
  {path: revision}` covering every chunk (the server hands the client one
  `logical_revision` = sha256 over the sorted (path, revision) pairs), a
  mismatch on any chunk is that chunk's `Conflict` + diff, never a merge;
  the client sends the whole new logical text, the server re-cuts at entry
  boundaries preserving membership (entry → `part:` by id/key; a new entry
  inherits the part of the entry above it; a manual marker opens a chunk),
  runs the same delta diagnostic gate on the concatenated candidate (step
  6, `edit.py:32-37`), journals all chunks through the journal that
  already "replaces several files" (`editor_journal.py:1-8`,
  `editor_journal.py:574`), lands them in one lock section
  (`edit.py:13-24`), and threads each file's expected revision into that
  replace's own read, as today's swap does (`edit.py:44-45`,
  `edit.py:625`). The sealed guard is per entry: a save rewriting a span
  of an entry where `seal.is_sealed` (`seal.py:407`) is true is refused
  — the single-file refusal generalized (`edit.py:491-495`) — and
  manifest lines are tool-owned, never entry text.

## 5. Reversibility

`refdes split <file> --undo` must reproduce the original file **byte for
byte**. The construction makes this a theorem, not a promise:

- The split is a *cut on line boundaries between entry blocks* — a pure
  redistribution of original lines, plus the manifest regions at the chunk
  heads (below them, every original byte — chunk 1 included — is
  untouched). No line is re-emitted: the `textio` fidelity contract ("LF
  stays LF", `textio.py:200-234`) exists to protect edits
  (`textio.py:1-41`); a copy never enters it.
- A manifest inserted into an existing head (chunk 1, re-splits) takes the
  neighbour's line ending, the documented rule for inserted lines
  (`textio.py:25-32`, `SourceText.ending_at`, `textio.py:179-187`).
  CRLF files split as CRLF.
- A file whose last line has no trailing break: that ending belongs to the
  last chunk's last line (`textio.py:259-284`), and the merge's concatenation
  restores exactly that byte shape.
- The merge is byte arithmetic over recorded spans: the manifest records
  the byte length of every region the tool inserted (the manifest region
  itself in every chunk; the head *preamble copy* in list-file chunks
  2..N), and the inserted text is only ever the manifest (tool-owned) and
  a verbatim byte copy of chunk 1's preamble. Merge strips the recorded
  spans, concatenates chunks 2..N onto chunk 1, and verifies the
  reconstruction in memory — against the manifest's recorded `split_of`
  (sha256 of the pre-split bytes; the first split's value derives from the
  file as found) — before writing anything, refusing loudly on mismatch
  with all files untouched; a hand-edited manifest breaks the arithmetic
  into that loud refusal, never a corrupt merge. No git dependency (see
  living-notes decision 3).
- The preamble copy (list files) inherits the *same bytes* of
  `defaults:`/`items:` (`parse.py:1859-1869`, `parse.py:1879`), so the
  reparse equality is exact and the splice reverses exactly — comments
  and CRLF inside the preamble included; the manifest comment line takes
  its ending from the line below the insertion (`textio.py:179-187`).
- `--replan` re-cuts from the current chunks; `split_of` is carried across
  re-cuts, so reversibility survives any edit sequence.

## 6. Implementation phases

Phase 1 — parsing + config (read-only):
- `parse.py`: recognize the `split:` marker block (md; pattern of
  `section:`, `parse.py:1793-1827`) and the `# refdes-split:` comment
  (list files; the loader is structural, `parse.py:1864-1869`); expose
  logical grouping in the parse result; a manifest block counts as block 0
  before `defaults:`.
- `model.py`: `Item.logical_file`/`split_part` fields; `Project.split`
  settings beside `sigfigs` (`model.py:1154-1183`).
- `schema.py` (`_KNOWN_SETTINGS`, `schema.py:79-87`) + `configcheck.py`
  nested validation of `split:`.
- `check`: over-limit warning + manifest cross-check (missing/duplicate
  `part:`, `of:` mismatch, digest present).
- Tests: `tests/test_split_parse.py` (marker blocks, fences, `defaults:`
  ordering, comment manifests, CRLF fixtures).

Phase 2 — `refdes split` writer, md + yaml (one engine):
- new `split.py`: plan (cut points per triggers) → verify (reparse
  equality, sealed-hash re-check, `split_of`) → write via
  `textio.atomic_write_text`; `--dry-run` plan print.
- `cli.py`: register `split`/`merge`, `_refuse_no_write` (`cli.py:99`); the
  lock is inherited from `cli.main` (`cli.py:4300-4308`).
- Tests: `tests/test_split_roundtrip.py` — byte-exact split→merge identity
  on `.md` and list-file fixtures incl. comments and LF/CRLF/mixed/
  no-trailing-newline, sealed-log fixtures green, board scoping intact,
  load-write idempotence (`loader.load_tree`).

Phase 3 — editor logical-file view (v1, §7.3):
- `serve/edit.py`: the logical save of §4 (`expected_revisions` map,
  `logical_revision`, membership-preserving re-cut, multi-chunk journal +
  single lock section, per-chunk `Conflict`, per-entry sealed guard);
  the `serve/` UI shows one textarea over the logical text (manifest lines
  hidden) with chunk tabs.
- Tests: `tests/serve_*` fixtures — a save lands all chunks as one
  journaled unit, a stale chunk yields its own `Conflict` with diff, a
  sealed-span rewrite is refused (`edit.py:491-495` precedent).

Phase 4 — surface, docs, verify:
- `refdes audit`: split-manifest section beside board/workspace moves.
- Docs: user page (`docs/splitting.md`) + settings reference
  (`docs/schema-reference.md`) + `docs/cli-reference.md` entry; full suite
  once (`python -m pytest -q -n 4 --dist worksteal`, README.md:409).

## 7. Owner decisions (2026-12)

1. **`.yaml` list files are v1, not deferred.** "Make yamls reversible too.
   It should be part of v1." Designed: preamble copy + manifest-recorded
   byte spans (§1), byte-arithmetic merge (§5), writer and roundtrip
   tests in phase 2.
2. **Enforcement: plain warning, permanent.** Over-limit files warn under
   `refdes check`; never a release-gate rule; only the explicit command
   re-cuts (§2).
3. **The logical-file view is v1.** One logical file = one textarea with
   the multi-file revision contract of §4 (phase 3); per-chunk textareas
   are not the shipped surface.
4. **Manual-marker spelling: `split: true`** — the single-key marker block
   of §2; no second `split-here:` concept.
