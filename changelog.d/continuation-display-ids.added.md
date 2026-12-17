- **Continuations get display ids.** A log entry that declares `follows:`
  with no `id:` is no longer permanently id-less: the next writable command
  mints it the next number in its type's series, through the same
  `.refdes/ids.yaml` ledger and never-reuse rule as `refdes id`, and the
  load-write notice counts it (`minted 1 id(s) while loading`). Numbers
  follow the thread (oldest entry first), so a continuation of `LOG-001`
  lands on `LOG-002`. The surrogate key is minted and kept exactly as
  before — it stays the identity under the label; the id is added, never
  changed. `refdes id` keeps allocating heads and now previews continuation
  mints under `--dry-run`; `--no-write` mints nothing and says so.
  Threads, worklists, capture announcements, the site and the editor's
  task pane all name entries by the id. `refdes continue` in the editor
  mints a keyed tip's missing id in the same transaction as the
  continuation. See `docs/ids.md` and `docs/design/log-entry-ids.md`.
