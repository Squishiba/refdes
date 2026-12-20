# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]
### Added

- **Solving for an unknown in a ```calc block.** A line can now ask for the
  value that makes an equation true instead of stating one:

  ````markdown
  ```calc
  Vin  = 0.8 V
  Rtop = 10 kohm
  Rbot = ? Vin * (1 + Rtop/Rbot) = 3.3 V over 1 kohm .. 1 Mohm
  ```
  ````

  The search is a bisection inside the written range (`..`, the ASCII spelling
  of `…`, the same symbol tolerance intervals print with), so the bracket is
  required and a range containing no crossing is an error naming both ends
  rather than a guess. The unknown takes the range's low unit, and the root is
  an ordinary calc value: the item's calc table, `{{Rbot}}`, cross-item
  references, the live editor's calc panel and the content hash all read it the
  way they read any assignment. Adding `near E24` or `near E96` to the line
  reports the two series values flanking the root and what the expression gives
  at each, labelling the one that does not undershoot the target with `prefer`;
  those are presentation on the row's note, never the stored value. See
  `docs/math.md`, "Solving for an unknown".
- The item body box (markdown editor + live calc column) is now resizable:
  drag the thin grip under the box to set its height (320–4000 px), so a
  long log can fill the screen instead of scrolling inside a fixed 280 px
  window. The height is remembered per browser, like the column's
  show/hide choice.

# Boards API fragment

`refdes serve` gained `GET/POST /api/boards`: the editor can now read the
board registry and manage it — add a board, remove one (with a `not_empty`
409 naming the item count, and a `force` that drops only the config entry),
reorder the registry, and rename one (name and/or `path:`). A rename rewrites
every `board:` pin that names the board (block-style item pins, `defaults:`
pins in flow style, Markdown front matter), renames the board's seal file,
and — for an explicit repath only — moves the board's folder under `items/`,
refusing `folder_exists` when the target directory is already there. Config
edits keep comments and formatting outside the `boards:` block, go through
the editor's write journal, and honour `--no-write`, the launch token, and
the Origin check.


- **Board management in the editor.** A new Boards panel (`#/boards`,
-
  reached by the Boards button under the sidebar's scope controls) lists the
-
  project's `boards:` registry in config order with each board's label, path
-
  and item count, and offers add, rename (name/path), remove -- with a
-
  confirm step that relays the server's not-empty refusal and only offers
-
  "Remove anyway" when the refusal lists the count -- and up/down
-
  reordering, all over `GET/POST /api/boards`. The server's answers are the
-
  authority: every successful op re-renders from the returned board list
-
  and refreshes the sidebar's board scope through the existing rebuild
-
  signal.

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

- The editor has an interactive tutorial. The new Tour button in the top
  bar walks the live editor with a spotlight ring, a dimmed backdrop and a
  step popover (Back / Next / Finish, Enter and Escape; nav steps jump
  routes and missing targets are skipped). A Help toggle in the popover
  (or Shift+H) turns on hover help: clicking any documented element pops
  a pixel card explaining it. First-time visitors on the items list get a
  one-time "Take the tour?" bar; progress persists per browser and is
  cleared by Finish. Worked-example steps can mount live demos.

- **The rendered site's 404 page explains itself.** A missing page now
  names the path it was asked for, and the one page shape that produces
  links nobody can follow — a link pinning the target's surrogate key
  (`ID@key.html`: written by pre-0.9.0 sites, and by current builds when
  the link's key no longer resolves to an item) — is named as such. The
  page links the target's page when it exists; only when it does not
  does it say the key is not in the project, matching the builder's own
  diagnostic (the loss is the key, never the label, whose display half
  may be stale). A stale site gets the `refdes build` pointer; an asset
  name with a plain `@` (`logo@2x.png`) gets the plain page, not the
  lecture. Traversal attempts and missing launch tokens keep the generic
  refusal: the description helps a reader following a real link, not a
  probe.

- **Nested project markers are named, not silently obeyed.** A
  `refdes-project.yaml` ABOVE the project you are building (a `refdes init`
  run inside a project writes a blank stub, and every command from that
  directory then builds the stub — the real project goes invisible) now
  surfaces as a warning naming both files; deliberate nesting (a monorepo
  of projects) keeps working — the warning is information, never a block.
  A `refdes-project.yaml` inside `items/` is never legitimate and still
  blocks the build, with an error naming the cause (a stray init in a
  subdirectory) where it used to fail as a cryptic parse error.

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

### Changed

- **Id'd continuations' pages move to their id slug — redirected for one
  release.** An entry that was minted a display id now gets `<slug>.html`
  (e.g. `log-002.html`) where it used to live at `<key>.html` (e.g.
  `bk8059gzh97.html`). For this release only, every site build also writes
  the entry's old key-slug page as a redirect stub to the id page, so old
  links keep working. The stubs are manifest-tracked, so the next release
  retires them with no cleanup step — update permanent links (PR
  descriptions, external docs) to the id slug during this window.
  The dev server is unaffected: `/items/<key>` always resolves keys.

- Image uploads from the browser editor are filed into an `assets/`
  subfolder of the item's own directory (created on first upload) instead
  of landing beside every item's markdown file, so the folder you browse
  and review stays clean. The inserted reference (`assets/<name>`) is
  updated automatically. An explicit destination directory behaves as
  before: it must already exist. Existing uploads are left where they are.

### Fixed

Fixed: the live calc column's rows are placed level with the lines of a
fence anywhere in the body, not only in the first screenful. The 0.7.2
refactor mirrored only the fenced lines for placement, so in any body
taller than the visible box the whole row stack rendered off-screen
(the summary counted the results; the rows were invisible).

- The design-log timeline's "amends"/"addresses" links to key-pinned
  targets (`ID@key`, the form a writable load writes into link text)
  addressed `id@key.html`, which is a 404; the address, link text, and
  `data-ref` now carry the target's display id, like every other link
  surface (issue #532). A malformed key-pinned `checks: against:` row
  likewise showed the raw composite; it now shows the display half.

- The LLM Review panel (New Item page) opens aligned and readable. It was
  built with CSS classes that had no stylesheet behind them, so it rendered
  in browser-default styling: fixed-width textareas, inline selects, and an
  unaligned stack. Scope selects now align label-to-control in a grid, the
  prompt/YAML/destination boxes fill the panel width, and status and problem
  lines use the editor's standard colors.

- The VS Code "Open in editor" CodeLens no longer does nothing when the
  editor server cannot start. The click now says why (no project root, a
  server that failed to boot earlier in the background) and offers
  **Retry** / **Show server log** in the same message, so a sticky failed
  boot cannot silently swallow every later click.

- The editor tour's "open an item" step says *click any item* — and the
  tour overlay was eating the click. Practice steps now let clicks through
  to the real UI, and the tour advances on its own the moment the goal is
  met (the item opens). The steps that spotlight the item pane (fields,
  format bar, calc column, save bar, side panel) open the first list row —
  and keep an item you opened yourself — instead of navigating to the
  list, which hid the very pane they pointed at, so they showed in the
  real app for the first time. The first-run "Take the tour" invite bar no
  longer sits under the Navis pill: while the bar is open, the pill and
  its panel shift below it.

## [0.7.2] - 2026-12-15

### Breaking

- **Breaking:** the inline calc span — a single-backtick code span of the
  form `name := expr [| unit] = result` whose stored result the build
  verified — is removed. A code span containing `:=` is ordinary code again.
  The release-gate rule `release_gate.inline_calc_results`, the editor's
  `:=` format-bar button, and the Live Calc column's **Fill**/**auto-fill**
  go with it. Write the calculation in a ```` ```calc ```` block and put the
  value in the sentence with `{{name}}` interpolation (docs/math.md).
- The browser editor's Live Calc column now evaluates the draft's
  ```` ```calc ```` blocks live, Calcpad-style, beside the text: each
  `name = computed` row sits level with its equation line, and the column
  wraps cleanly when the editor is resized narrower (fixing the clipped
  text and header).

### Added

- Editor: hovering a Navis row in the Navis pane now shows a hover card with the full marker text plus the linked item's title, body and status, without having to click into the item.

- The editor's item list can now find items by id. The `q` search covers
  item ids as well as titles and tags (the same haystack `refdes ls`
  searches), and a dedicated `?number=` filter selects items by the
  trailing numeric entry number of their id — a single number (`7`,
  `007`), an inclusive range (`10-25`), or a comma-separated list of
  both (`3, 7, 10-15`). It combines with every other filter and
  cross-filters the sidebar facets and the group counts like them; a
  malformed value is a 400 naming the bad token, never an empty list.

- The browser editor's Filters disclosure has an **Entry number** text filter,
  so the list can be narrowed to one entry number or a range (`42`, `10-20`).
  It is a filter like any other: it travels in the URL hash, so the view is
  deep-linkable and survives a reload, it shows as a removable `number: 42`
  chip above the list, and the scope row's counts follow it (it is not one of
  the grouping filters). The search box now says `id, title, or tags`, naming
  the id it already searches.

- Added six matching 12x12 1-bit pixel icons to the editor icon set: `review`
  (checklist clipboard), `copy` (overlapping pages), `import` (download tray),
  `validate` (checked shield), `note` (response bubble), and `number` (`#`
  badge).

- The browser editor's New Item page gained a collapsible **LLM Review**
  panel (`review.js`, mounted by `create.js` below the Create button):
  *Load / Copy LLM prompt* fetches the copy-pasteable review prompt
  (`GET /api/review/template`, scoped by the optional Board/Workspace
  selects) and copies it to the clipboard when the browser allows it;
  pasting the LLM's YAML reply back and pressing *Validate* previews the
  planned import (`dry_run`), and *Import review* writes it, linking
  straight to the created item. Server validation errors render as plain
  text and the pasted YAML is kept for a fix-and-retry. The panel is a
  closed `<details>` and fires no request until a button is pressed.

- New optional LLM review workflow: `refdes review template` prints a prompt
  and YAML skeleton an LLM answers with (optionally scoped with `--board` /
  `--workspace`, `--json` for tooling), and `refdes review import
  <file|->` turns the model's YAML reply into a `log` entry with one task per
  finding — severity/location/note ride along as task-row keys, tags land in
  the `tags` field when the type declares one and are folded into the body
  when it does not. `refdes review import --dry-run` shows the planned id,
  destination and tasks without touching the disk; a bad review exits
  non-zero and prints every validation error.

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

- The Tasks pane's Save can now answer a task, not just tick it: a tick
  whose second element is a mapping (`[task id, {state, note}]` or a
  note-only `[task id, {note}]`) writes that task row's `note:` on the
  continuation entry. A note that trims to empty removes the row's note;
  a non-string note is refused, and untouched rows carry every field they
  had (`severity`, `location`, `note` alike) into the continuation
  verbatim. The route's pair shape is unchanged.
- The interactive preview Tasks pane grows a per-row inline Note field
  (a `Note` toggle opening a one-line input, prefilled from the row's
  `data-refdes-task-note`): a drafted note rides the tab's draft like a
  tick does, counts toward the unsaved count, Discard and Save, and
  travels in the same Save request. A note-only draft saves on its own;
  a conflict's Keep mine restamps the drafted note with its row.

### Changed

- The editor's Navis button and panel now float fixed over the editor pane
  and follow you as you scroll, instead of scrolling away with the item
  header. The pill keeps clear of the side panel: it shifts to the panel's
  right edge when the panel is expanded, to the rail when collapsed, and
  back to the viewport edge on the create and empty-selection views.

### Fixed

- The browser editor's `workspace ▸ board ▸ type` scope selectors are no longer
  cut off. The sidebar holding them was a shrinkable flex item whose basis was
  its own content height, so a list of many items squeezed it down to a few
  pixels and only a sliver of the scope row stayed visible (worst on a
  short, scaled laptop screen). The sidebar now keeps its content height, and
  the list is the half that flexes and scrolls.
- The scope dropdowns are wider: they used to cap at `118px`, which clipped
  longer board, workspace and type names. They now use the width of the row,
  and the search box, scope row, attention line, **Filters** panel and filter
  chips no longer pad inside the sidebar's own padding, so the row has that
  width to use.

## [0.7.0] - 2026-12-13

### Added

- The browser editor's body now shows a hover card for a live-calc span after a
  quarter of a second: the calc's name and a status badge, the computed value in
  large type (`text says …` when the span is stale), the expression and its
  unit, and a **Fill** button exactly when the live-calc row has one. While the
  card is open the span and its result row are outlined together, and hovering
  a result row outlines it and its span together the other way (no card from
  the results side). The outline is keyed to the calc's id, so it survives a
  debounced recompute and a field edit without flickering; auto-fill and
  **Fill** rewrite the text, which clears it the same way typing does, and it
  clears when the hovered span is deleted or edited away. Cards and outlines
  close on scroll, **Escape**, typing, or leaving both span and card. The card
  omits `uses` / `used by`: the `/calc` response carries no dependency data.

- The browser editor's item list now marks a row whose item has unsaved
  changes (a small dot, tooltip and accessible name `unsaved changes`), so
  you can see which items are still dirty after you switch away. The marker
  appears on the first edit and clears on Save, Discard, or when the last
  pending change is undone, updating in place without rebuilding the list,
  and shows for a draft a reload restored from the browser tab before you
  open that item again.

- The browser editor's body now shows hover cards for `[[ID]]` references and
  `[text](url)` links. Hovering a reference for a quarter of a second shows its
  id, type, board, title, status dot, stage and check, an **Open** link and the
  *Ctrl/⌘ + click to open* hint, using the rows the id list already fetched (no
  request per hover); an unknown id says so only when the id list loaded
  complete. A link card shows the address. **Ctrl/⌘ + click** opens a reference
  as an item link and a link in a new tab with `noopener`, but only for `http`,
  `https` and `mailto`; a plain click still places the caret and a drag still
  selects text. Cards close on scroll, **Escape**, typing, or leaving the span
  and card, and do not outlive the item view.

- While the side panel is a rail, one line under the item header's metadata
  summarises the outgoing links: `governed_by BND-THM-001 · part_of, refines:
  none · edit links`. The ids open their item, verbs with nothing on them
  group as `…: none` (editable verbs, plus a read-only item's own verbs),
  and **edit links** opens the panel on
  its Links tab (an item with no editable link verbs reads **show links**).
  The line is one row (a long list clips with an ellipsis and
  **edit links** stays in place), absent while the panel is open, and it
  follows every collapse and expand at once.
- Fixed: the rail now marks which tab is open (the accent edge was left
  transparent); the Links count follows pending (unsaved) link adds and
  removes immediately; and a side panel rebuild that restores the scroll
  position no longer pulls back a reader who has started scrolling.

- The browser editor's styled source now also styles `[[ID]]` references
  (blue and underlined, with an unknown project id in red and wavy), including
  a `DISPLAY-ID@key` composite, `#field` fragment and `|label`. `[text](url)`
  links, Navi markers (`<!--navi: …-->`) in an amber band, fenced code blocks
  (``` or ~~~, with nothing styled inside), `---` dividers, and blue list and
  quote markers with italic quote text are drawn too. The id list is a second
  `/api/items?limit=5000` request (the item list sends no limit, so the
  server's default 500 applies), made once per page and refreshed after a
  project rebuild — immediately with a body open, otherwise on the next
  mount — never per keystroke; a truncated answer marks nothing unknown.

- The browser editor's body now shows its markdown styled: a highlighted copy
  sits behind the see-through textarea. Bold, italic, strikethrough, inline
  code, calc spans and headings are drawn with the same monospace font, size
  and line height, so the live calc rows keep their level; typing, selection,
  undo, the formatting bar, drafts and Fill still run through the textarea. A
  read-only body stays a plain `<pre>`.

### Changed

- The browser editor's item view now uses a compact header: `ID — title` with
  the **Navis** button beside it, then one metadata line carrying the type and
  board chips, stage, check, `file:line`, and the import/seal state.
- Fields set on an item stay in a two-column grid; fields whose value is only
  inherited are folded into one `Inherited: … — override` line, and
  **override** turns them into the same controls.
- One Save bar sticks to the bottom of the item pane and appears only while a
  field, the body, or a link change is unsaved, naming what is pending; Save is
  the only primary button in that bar. Drafts stay per item when you switch items.

- The browser editor's filters and item list are now one left column: the filters on top, with a scrolling list of two-line rows beneath (a status dot, the id, and the type/board, then the title clamped to two lines). A **☰** button collapses the column to a 42 px rail and the browser remembers the choice. With no filter or search active, up to three recently opened items appear under **Recent** above **All items**.

- The browser editor's Links tab now has a chip-style link editor: one row per
  editable verb with its declared target type(s), the current links as chips
  with a remove **×**, pending adds as green chips and pending removes as
  struck-through red chips, each with an undo. **add** opens a type-ahead that
  lists nothing until you type, caps at eight results (same board first,
  already-linked items greyed out), and works by keyboard (arrows, Enter,
  Escape). The incoming links are read-only `verb  ID  title` rows with
  clickable ids.

- The editor's live calc results now sit in a column beside the body text
  (Calcpad-style) instead of a panel under the textarea. Each row is level
  with the visual line where its calc span ends, wrapped lines included;
  rows that would overlap stack down. A header strip shows a one-line
  summary (`4 results · 1 stale`, or `none yet`), and a toggle hides and
  restores the column (remembered per browser). Drag the divider to resize
  it. The body textarea, its draft and the save path are unchanged, as are
  the auto-fill preference, Fill button and debounce.

- The browser editor's formatting bar now draws 1-bit pixel icons (24 px,
  crisp) on the buttons that have a matching glyph: bold, italic,
  strikethrough, code, code block, heading, bullets, numbered, quote, hr,
  link and table, plus the refdes row's calc, image and source buttons. The
  reference, figure, span, value and navi buttons keep their text labels.
  Icon-only buttons keep their accessible names and gain tooltips; Save,
  Discard and the Navis toggle keep their visible text beside their icon.

- The browser editor's left column now narrows the item list with a scope row
  of `workspace ▸ board ▸ type` dropdowns (each value shown with its count)
  instead of the Browse tree. The workspace and board levels hide when the
  project has only one value for them, changing a level clears lower levels
  that no longer exist under it, and **clear** resets all three. A "needs attention" line adds one-click **failing** and **open**
  filters, every other facet and text filter moves behind a **Filters**
  disclosure that remembers whether it is open, and active filters show as
  removable chips above the list.

- The browser editor's item view now has a docked side panel on the right with
  **Links**, **Checks**, **Coverage** and **Preview** tabs, opening on Links.
  The link pickers and the outgoing/incoming lists, the checks and diagnostics,
  coverage, and the rendered preview moved out of the old blocks below the
  body; the live calc column and the Save bar stay where they were. The Checks
  tab label shows the failing-check count, and the preview iframe is created
  only when its tab is first shown.
- The side panel collapses to a 46 px rail of tab icons with a toggle in the
  same top-right spot, and a rail icon opens its tab. The rail shows the link
  count and a red failing-check count. The open tab and the collapsed choice
  are remembered per browser; a window narrower than 1200 px starts as a rail,
  and an explicit expand lasts until the page reloads. A re-render keeps the
  open tab, the rail state, the panel's scroll position and focus in a link
  picker.

### Fixed

- `refdes check` now shows a date value as the author wrote it. YAML turns an
  unquoted ISO date into a `date` object, so a date field in a project whose
  `date_format:` is not ISO, an enum field holding a date-shaped word, a
  `tags:`/`options:`/`tasks:` entry, a citation `page:`, a link target, an
  `on_change:` mode, an item `type:`, a `supersedes:` target's status, and a
  hand-edited lockfile record all reported `datetime.date(2026, 1, 5) is not
  a valid date` -- a Python constructor call, not the keystroke. They now say
  `2026-01-05`. Quoted strings keep their quotes.

- The browser editor's styled source no longer paints `[[ID|x]y]]` or a
  bare/broken `@` as a reference when the server would reject it; only a
  composite `DISPLAY-ID@key` is kept as the deliberate extension.
- A forced id-set refetch that fails after a rebuild is retried on the next
  mount instead of the old set short-circuiting the retry.

- The browser editor's link popup now scrolls: with many matches it is capped
  and scrolls inside its own box (arrow-key selection scrolls the chosen row
  into view) instead of growing off the bottom of a short window.
- Opening a link popup, searching, then navigating to another item and back no
  longer reopens the popup with the old search: the popup state is kept only
  across a same-item refresh, not across item navigation.
- The incoming-links title fetch now runs only when the Links tab is shown, and
  its result is reused across items in the same revision, so opening items that
  never show the Links tab no longer fetches the whole item list each time.

## [0.6.1] - 2026-12-03

### Added

- `GET /api/items` now returns `groups`: one `{workspace, board, type, prefix,
  count}` row per distinct workspace/board/type combination among the items that
  match the active filters, sorted by workspace, then board, then type (nulls
  first), with the type's declared prefix (or null when it has none). Counts
  cover every matching item, not just the `limit` page, so a client can render a
  selectable, filterable workspace/board/prefix tree without joint-count queries.

### Changed

- The browser editor's sidebar now browses items as one workspace -> board ->
  type tree instead of three flat Type / Board / Workspace facets. A row's
  prefix is shown beside its type; clicking a workspace, board, or type filters
  the list, and clicking the row that is already highlighted clears that level
  and below (a partial deep link such as `?board=` highlights and clears the
  same way). The tree is fed by a second `/api/items` request that drops the
  three grouping filters, so it stays open after a selection instead of
  collapsing to the chosen board.

- In the browser editor, the structured link pickers now sit directly under an
  item's field table, above the body, instead of at the bottom of the Edit
  block; the candidate list is taller. Saving and discarding are unchanged.

## [0.6.0] - 2026-11-30

### Breaking

- **A `calc` name assigned twice in one item is now a build error, not a
  silent overwrite.** Variables are shared across every `calc` block in an
  item (`docs/math.md`) through one item-wide `env` dict, so a name reused in
  a second block, or a second time in the same block, silently kept
  whichever definition ran last -- both `{{NAME}}` interpolation and any
  `checks:` entry against that name read whatever value happened to win,
  regardless of where in the document it appeared. That's a correctness bug
  (the wrong value picked up silently), not a cosmetic one, so it's an error
  rather than a warning: a project that happened to rely on the overwrite,
  even unintentionally, will now fail to build until the duplicate is
  renamed. The message names the variable and both source lines (built on
  the previous entry's line tracking): `'x' is assigned twice in this item
  -- first at line 12, again at line 21. ... rename one of them, e.g. 'x' ->
  'x_2'.` A name reused across *different* items is unaffected -- scope
  still resets per item, unchanged from before.
- **The bundled standard moves to `hardware@3`.** Seven changes, arriving
  together because none was ever published on its own:
    1. A new link verb, `governed_by` (inverse `governs`), authored on
       `requirement`, targeting `[requirement, bound]` -- "this specific
       fact must comply with a general rule stated elsewhere," a gap
       `refines` (a narrower version of the *same* statement) and
       `constrained_by` (a machine-checkable numeric limit, the case where a
       `bound` and `checks:` are actually involved) both left open.
    2. `satisfies` widens to `[requirement, bound]` on `decision` and
       `component` (each was `[requirement]`) -- a `bound` could be
       `verified` or `addressed` but never *satisfied*, permanently
       uncoverable regardless of how much design work answered to it, since
       coverage reads only the `addressed_by`/`satisfied_by`/`verified_by`
       backlinks and `constrained_by` was never one of them (see
       [coverage.md](docs/coverage.md#which-links-feed-coverage)).
       `component` also gains `constrained_by: [bound]` (previously no path
       to a bound at all) and a `checks:` field, so a component can
       demonstrate compliance with a bound without a `decision` invented
       purely to host the check. Reviewed against real authoring before
       release (issue #7 findings 7 and 22) and folded into this version
       rather than shipped narrow and corrected later as a breaking `@4`.
    3. `requirement.text`/`bound.text` merge into `body:`, and `test.method`
       does too -- `title` and `body` become the only free-prose fields any
       type carries. `title` is now optional on `requirement`/`bound`,
       falling back exactly as `Item.title` already does for every type
       missing one. `body:` is `required: true` on both, the direct
       replacement for what `text: required: true` used to guarantee, but
       enforced as a **warning**, not a build-blocking error -- a
       requirement with no statement isn't one, but a stub still needs to
       exist while it's being drafted. `method:` was never required, so
       folding it into `body:` doesn't make `body:` required on `test`.
       `rationale`, `source`, `note`, and the log's `summary` all stay
       exactly as they were.
    4. `citations` moves out of `component`'s hand-rolled field list into
       an includable `field_sets:` entry under the one field name
       `citations:`, included by both `component` and `decision`.
       `component.datasheets` is renamed `component.citations` -- breaking
       -- and `decision` gains the same field, so a decision can cite the
       document its reasoning came from instead of only a component being
       able to name its datasheets. `refdes standard upgrade --to 3`
       carries the rename (`datasheets:` -> `citations:`), with the same
       hash-carrying, refuse-and-roll-back behaviour as the rest of the
       migration.
    5. `decision` gains `recorded_by: [log]` -- the inverse of a `log`'s
       existing `records:` verb, now declared on `decision`'s own `links:`
       block. A sealed log entry folds its links into its content hash and
       so can never be edited to point forward at a decision written after
       it; `recorded_by:` lets the decision itself point back at the entry
       that recorded it. Purely additive.
    6. `log` declares `sealing: history` (living-notes plan Phase H5; see
       the `sealing: history` entry under Added): a log entry is no longer
       sealed, and editing one is no longer a build error -- a captured
       entry gets the `edited after captured` warning instead, an
       uncaptured one nothing. Existing `.refdes/log-seal*.yaml` files keep
       being read as legacy-seal markers. A project that wants the old lock
       back for its log writes `types: log: sealing: build` in
       `refdes-schema.yaml`. One case turns *stricter*: a retired calc unit
       spelling inside a formerly sealed entry was a warning and is now a
       build error, which `refdes calc-rewrite` can now fix.
    7. **`decision` is retired; the history-backed `log` absorbs it**
       (threads phase 4a, `docs/design/threads.md` §5). A verdict and a
       design-log entry are the same thing -- a dated point on the project's
       timeline that records what happened and why -- and the split forced
       every decision to be authored twice: a `decision` item, plus a `log`
       entry with a `records:` edge pointing at it. The merged `log` takes
       over `decision`'s vocabulary: `title:` becomes `summary:`, and
       `status`/`rationale`/`options`/`checks`, the
       `satisfies`/`constrained_by`/`selects`/`supersedes`/`blocked_by`
       links, `satisfying_statuses: [accepted]` and `check_severity: error`
       all move onto `log`. `date:` is optional and `status:` has no
       default, so entries written before the merge keep their meaning;
       `legacy_prefixes: [DEC]` keeps migrated items' DEC ids warning-free
       while new items mint `LOG` ids. A new link verb, `follows` (inverse
       `followed_by`), declared on `log` and restricted to `[log]` targets,
       is how an entry names the earlier entry it continues -- the thread
       relation `records:`/`recorded_by` used to approximate -- and it is
       `trace: false` like the verb it replaces. Part 5's `recorded_by:`
       addition is superseded by this merge: `records`/`recorded_by` leave
       the vocabulary with it. The `design-debate` preset (`debate`,
       `option`, `claim`, `position`) retires with the type it was built
       around; enabling it at `version: 3` is a load error naming it.
       `refdes standard upgrade --to 3` carries a v2 project across in the
       same refuse-and-roll-back transaction as the rest: `type: decision`
       to `type: log`, `title:` to `summary:`, and every `records:` edge to
       `follows:` -- kept a structured link, because structured links are
       what the surrogate-key machinery keeps current across a target
       rename, while a `citations: - item:` entry is bare-id data nothing
       maintains.

       **A migrated `records:` edge becomes a live thread edge, and the
       first writable command after the upgrade captures history.** This is
       the part worth reading before upgrading. The upgrade itself writes
       bare targets (`follows: [DEC-001]`) and no events; the next command
       that loads the project *writably* -- `check`, `build`, `index`, `id`,
       `fetch`, `audit`, anything but `--no-write` -- then does exactly what
       it does for a hand-authored `follows:` edge: it freezes each migrated
       edge to its target's current thread tip and captures that target's
       snapshot:

       ```
       $ refdes check
       captured DEC-001: LOG-001 now follows it
       (minted 2 key(s) and rewrote 1 reference(s) while loading)
       2 items, 0 errors, 0 warnings
       ```

       The item file now reads `follows: [DEC-001@k9585h4cgtm]` and one event
       has landed in `.refdes/history/events/`. From then on, editing the
       old decision is reported like any other edited-after-captured entry:

       ```
       WARNING items/dec.yaml:5 [DEC-001] -- DEC-001: edited after captured --
       current semantic content differs from the snapshot in followed event
       067082b9-...; captured when LOG-001 followed it. If the edit was a
       correction, revert it and append a new entry with `amends: [DEC-001]`
       instead; otherwise there is nothing to do.
       ```

       So an edge you wrote as inert documentation ("this entry is about that
       decision") comes back as a real thread edge, and the decision it
       names is now under capture -- editing it warns instead of passing
       silently. It is still a warning, never a build error, and
       `--no-write` in between changes nothing about when it happens. If you
       would rather not have those edges frozen, drop the `follows:` lines
       before the first writable command.

       One more field-semantics change rides along, because the merged `log`
       is also the standard's activity log: `date` moves from
       `on_change: log` (outside the content hash) to `on_change: invalidate`
       (inside it), so a migrated decision's date now invalidates its
       downstream links. Nothing orphans -- `title` -> `summary` and
       `records` -> `follows` are the only losses -- but a date edit that
       used to be invisible in a baseline diff is not any more.

  `refdes init` pins `version: 3` from now on. `refdes new <type>` now hints
  at `body:` after the closing fence -- it's reserved, not a schema field,
  so it never showed up in the scaffold's per-field loop before this.

  **A project pinned at `version: 1` or `version: 2` is completely
  unaffected** and stays that way until it chooses otherwise. To move:
  `refdes standard upgrade --to 3`, which renames `text:`/`method:` to
  `body:` in every item file that still writes them, `datasheets:` to
  `citations:` on any component that still writes it, and merges `decision`
  items into `log` (retyping them, renaming `title:` to `summary:` and
  `records:` edges to `follows:`), carries content
  hashes forward in every stamped baseline and seal, and refuses (rolling
  back) rather than silently overwriting or orphaning content on any item
  that already has body content of its own -- merge the two by hand first,
  then upgrade. Parts 1, 2, and 5 need no migration; all three are purely
  additive. Part 6 needs none either: `refdes history migrate-seals`
  records the legacy seals in `.refdes/history/` if you want them there,
  and changes nothing about how the build treats them.
- **`{{calcblock block=""}}` is a build error, not a render of the owner's
  unnamed calc block.** The parameter has always been specified to name a
  *named* block (`docs/design/named-calc-blocks.md` §5.4), but matching
  compared it against the unnamed fence's own empty block tag, so `block=""`
  silently rendered the owner's unnamed rows under a caption whose block
  half was a dangling separator, on a table no `#calc:` link could ever
  address. The error now reads ``{{calcblock item="DEC-PWR-001" block=""}} —
  block="" is not a calc block name -- calcblock renders a named ```calc
  block. DEC-PWR-001 names: losses, supply.`` (and the existing "none is
  named" wording when the item names nothing). A page that meant the unnamed
  rows now gives that fence an `id="..."` and names it.

- **Breaking:** under `hardware@3` the per-type prose fields fold into the
  reserved `body:` key: `requirement.text:` and `bound.text:` become
  `body:`, and `test.method:` becomes `body:` (with `component.datasheets:`
  renamed to the shared `citations:` in the same migration — all four in
  `v3/migration.yaml`, all four applied by `refdes standard upgrade --to 3`
  in its refuse-and-roll-back transaction). Under a v3 pin a requirement
  that still spells `text:` fails the build: `text:` is no longer a
  declared field, and the fold is why — the merged `log` and every prose
  type now read one key, and v1/@2 keep the old names. `refdes standard
  upgrade` refuses (before writing anything) any item that already has
  body content of its own — a list-file `body:` or markdown prose after
  the closing fence — because the rename into the reserved `body:` key
  would silently orphan one of the two texts
  (`revise.check_body_merge_conflicts`); the refusal names the item, the
  fix is to merge the two texts by hand, then re-run the upgrade. On the
  v3 side there is no command to undo the fold — `refdes rename` cannot
  map two fields onto one key — so a hand-renamed `body:` back to `text:`
  only makes sense by dropping the pin to 2.

- **Breaking:** the `name : unit = expression` calc spelling is retired.
  Any old-spelling line in a project is now a build error that names the
  exact rewrite for that line, and `refdes calc-rewrite` converts a whole
  project in one transactional pass. The one exception: a retired line
  inside a *sealed* append-only entry is reported as a warning instead of
  an error — a sealed entry cannot be edited without resealing, so the
  build refuses to break history it cannot fix. Retired lines still
  evaluate (a sealed entry must keep rendering its numbers, and
  `calc-rewrite` compares every value before and after), so the fix is
  mechanical: run `refdes calc-rewrite`, review the diff, rebuild.
  Misplaced tolerances (`P : W ± 10% = V * I`) report the same way and
  rewrite to `P = V * I ± 10% | W`.

- **`refdes check --refresh` now fails when a pinned citation cannot be
  re-fetched.** It reported the failure as a warning and exited `0`, so a CI
  drift guard went green through a network outage — having checked nothing — and
  green on a datasheet the vendor had deleted, while `docs/cli-reference.md`
  promised "Exits non-zero on drift, same as on any other error". No bytes
  arrived, so there is nothing to compare the pin against: that is not a drift
  finding, but it is a check that did not happen, and the run now says so and
  exits `1` —

  ```
  ERROR   <project> — could not refresh https://…/tps62913.pdf: <urlopen error [Errno 111] Connection refused> -- upstream drift was NOT verified for this citation (no bytes arrived, so there is nothing to compare the pin against)
  ERROR   <project> — 1 pinned citation could not be refreshed, so upstream drift was NOT verified for it -- the run cannot claim to have checked it. Fix the network or the urls, or pass --allow-unreachable to treat an unreachable source as a warning and let the exit code reflect only real findings (you then get no guarantee that every pinned source was checked at all)
  ```

  **If your CI runs `check --refresh`, this is a change you have to make
  deliberately.** Either accept the new exit code — a drift guard that passes
  through an outage is not a drift guard — or pass the new
  **`check --allow-unreachable`**, which reports each unreachable citation as a
  warning and lets the exit code reflect only real findings. What that flag gives
  up is stated in its `--help` and in the docs: whatever could not be fetched is
  left unverified, so a deleted datasheet passes exactly as a dead network does.
  Drift findings and ordinary project errors still exit non-zero under it — it
  changes the severity of "could not check", never the verdict on "checked, and
  it differs".

  A partial outage is not a special case: every url is still attempted, the ones
  that answered are compared and reported as usual, and the unreachable ones
  account for the error count. An HTTP error status (`404`, `500`) is classified
  as unreachable rather than as a finding, which is what the code already did
  with it and what `refdes fetch` does — a failed citation, never a changed
  document. A redirect is not unreachable: `fetch_bytes` follows 3xx inside
  `urlopen`, so a hop that lands on a 200 is compared on its final bytes, as
  `fetch` pins it.

- **A citation's `page:` is checked now, in two ways.** It used to be free
  text that nothing validated, ever: `page: "99"` on an eight-page datasheet,
  `page: "0"` and `page: "eight"` all passed `check`, `build`,
  `build --require-citations` and `audit`, showed `ok` in the citations table,
  and published a dead `#page=` fragment into the site.

  A `page:` that is not a positive integer — `0`, `-1`, `eight`, `xiv`, `1.5`,
  `2-4` — is now a **declaration error**, refused at load beside every other
  malformed citation, because no file is needed to know `#page=eight` is not a
  page. It uses the editor picker's own page grammar, now shared rather than
  duplicated (`citations.page_number`, which `serve` also opens pages with), so
  the browser can never open a page the build would have refused to publish.

  A `page:` past the end of the document is checked against the real page count:
  `refdes fetch` counts the pages of the bytes it is pinning, records that count
  in the lockfile next to the sha256 (`page_count:`), and checks every cited
  page for that path while it still has the document open — including pages
  belonging to items outside the run's `--item`/`--path` scope, for the same
  reason a re-pin re-resolves every section. So a `page: "6"` pinned against an
  eight-page datasheet and re-pinned against the four-page revision that
  replaced it is reported at the re-pin — `docs/ds-main.pdf: page 6 is not in
  this document -- it has 4 page(s)` — and at every later `check` and `build`,
  which read the count out of the lockfile and never open a PDF. It is a warning
  naming the citer, escalated to an error by `refdes build --require-citations`,
  the same severity a `section:` that resolves to nothing gets; the pin still
  lands, because the pin is not what is wrong.

  Counting pages needs the optional `refdes[pdf]` extra, so a citation pinned
  without it records `page_count_error:` instead of a count and `check` reports
  the page numbers as *not checked*, with the reason and the command that
  establishes them — the same soft row, and the same words, as a `section:`
  fetched without the extra. A lockfile that records neither key makes no claim
  about its pages (hand-written, or written before this), so nothing is checked
  against it and nothing is reported; the first `refdes fetch` records the
  count. `state` is about the bytes and is unchanged — a citation whose sha256
  is right and whose page is wrong is still `"ok"`, with the page problem in
  `detail`, where a `section:` failure already showed. See
  [citing a datasheet](markdown.md#citing-a-datasheet).

- A citation's `url:` field is now `path:` — one field for "where the
  document is", dispatched on scheme. `http`/`https` means remote, fetched
  and hashed exactly as before; anything else means a file inside the
  project, relative to the project root (the directory holding
  `refdes-project.yaml`), slash-separated. A local file is pinned by
  `refdes fetch` reading it from disk (no network), re-hashed at every
  build, and published with the site as a content-addressed copy at
  `assets/citations/<sha256><ext>` so the rendered link points at the bytes
  the pin vouches for. A local file that changed since it was pinned is a
  warning naming every item that cites it (an error under
  `--require-citations`); a cited local file that doesn't exist is an error.
  Absolute paths, drive letters, backslashes, `..` escapes, symlinks out of
  the project, and `keep_copy:` on a local path are refused, never guessed.
  `refdes fetch --url` is now `refdes fetch --path`. A stale `url:` fails
  validation with a message naming the rename; `refdes standard upgrade
  --to 3` rewrites hardware@2 content automatically, and the lockfile needs
  no migration (remote keys always carry `http(s)://`).

- A citation's `vendor:` field is now `keep_copy:` — the old name read as
  "the company that makes the part" next to `part_number:`, when it meant
  "keep a local copy of the fetched bytes" (vocabulary-review.md S1; owner
  approved 2026-09-20). The lockfile key `vendored:` is now `kept_copy:`
  (past tense: a resolved fact beside `fetched`, not the authored intent
  flag), the on-disk directory `.refdes/vendor/` is now `.refdes/copies/`,
  and the release-gate rule `missing_vendored_copies` is now
  `missing_kept_copies`. No old spelling passes silently: `vendor:` in a
  citation entry fails validation with a message naming `keep_copy:`, a
  `vendored:` lockfile record and a stranded `.refdes/vendor/` directory
  each produce a loud diagnostic instead of quietly downgrading copied
  citations to hash-only. `refdes standard upgrade --to 3` rewrites
  `vendor:` inside citation entries alongside `url:` → `path:` — the field
  shipped under hardware@2 (v0.3.0–v0.5.0), so released projects need the
  rewrite. Projects that configure the renamed rule must update the key in
  `refdes-project.yaml`; the old key errors with the rename spelled out.

- **A key written twice in a config file is now a configuration error.**
  `refdes-project.yaml` and `refdes-schema.yaml` had the same silent loss as
  item files did, and the same cause: YAML resolves a repeated mapping key by
  keeping the last value, and says nothing about it. A second `site:` block
  replaced the first outright — `refdes check` reported `0 errors`, exit 0, and
  the project rendered under the title nobody remembered deleting, with no
  diagnostic anywhere that a `site:` had gone missing. In `refdes-schema.yaml`
  the loss is larger still: a `types:` block declared twice takes every field
  the first block declared out of the merged schema, so each item using one of
  them reports a missing field rather than a broken config. Nested repeats count
  too — two `title:` lines inside one `site:` block, two `presets:` lines inside
  `standard:` — as does a `revise` mapping file, where a repeat drops one of the
  two renames the file asked for and applies the other. The message is the
  item-file one verbatim, through the same detector, so a repeat reads the same
  way whichever file it is in:
  `configuration error: refdes-project.yaml: duplicate key 'site' in one mapping
  (lines 1 and 14) -- YAML keeps the last, so the value on line 1 is lost.` It
  carries the line of *each* occurrence, which is more than any other
  configuration error gives you: a repeat is the one config problem whose whole
  diagnosis is two line numbers. Every repeat in the file is named in the one
  error, and the check runs before any setting is read — the settings checks
  were judging a mapping the file does not contain. The commands that write the
  config (`refdes standard add-preset`, `remove-preset`) refuse a repeated key
  as well, since they append to the text of a `presets:` the loader is not
  reading. Refdes's own state under `.refdes/` is deliberately not covered: a
  repeat there is a refdes bug rather than an authoring slip, and seal hashes,
  baseline diffs and `audit` all read those files and would each need their own
  decision.
- **What you have to do:** a project whose config spells a key twice now stops
  loading, on every command, with `configuration error: ... duplicate key ...`
  and exit 2. Before this change the same file loaded and the earlier value was
  gone; if you have hand-merged a config, or appended a block to one, look for
  the setting you meant to keep and check what the one that lost was saying —
  `git log -p` on the config file is the fastest way to see which block arrived
  when. Delete one of the two, or merge what both were setting into the one you
  keep. A project with no repeated key anywhere sees no change at all.

- **`refdes.yaml` is retired; a project's config is now two files.**
  `refdes-project.yaml` becomes the project marker and holds every project
  setting — everything it already held, plus `site:`, `id:`, `boards:`,
  `units:`, `on_change:`, `workspaces:`, `standard:`, `equations:` and `imports:`.
  `refdes-schema.yaml` is new and optional: it holds the project's own schema
  overlay (`types:`, `link_types:`, `sets:`) and nothing else, so most
  projects — the ones taking their whole vocabulary from the standard pinned by
  `standard:` — have no such file. The old split contradicted
  `refdes-project.yaml`'s own stated boundary in both directions, which is why
  `refdes.yaml` read as unclear: it held two unrelated jobs while a sibling
  claimed half of them.
- **What you must do:** split your `refdes.yaml` in two by top-level key —
  settings into `refdes-project.yaml`, any `types:`/`link_types:`/`sets:`
  into `refdes-schema.yaml` — then delete `refdes.yaml`. `refdes revise` cannot
  do this for you: it rewrites item files, not config layout. A project still
  carrying a `refdes.yaml` fails to load with an error naming both replacement
  files rather than being silently ignored or half-loaded, because a setting
  left behind in the retired file is a setting that quietly stops applying. The
  same guard runs the other way: a `types:` left in `refdes-project.yaml`, or a
  setting left in `refdes-schema.yaml`, is an error naming the file it belongs
  in.

- **A key written twice in one mapping of an item file is now a build error.**
  YAML resolves a repeated key silently by keeping the last value, so a
  duplicate was never visible anywhere: not in the file, not in the build, not
  in the rendered site. The shape that causes it is a one-line deletion. In a
  list file an entry opens with `  - key: <key>`; delete that line to drop an
  item's key and the entry's `- ` marker goes with it, so the entry's remaining
  fields become the *previous* item's fields. Three items became two, and
  because YAML kept the last of the two `id:` values, one of them left the
  model with no diagnostic of its own. The only trace was whatever reference the
  vanished id left dangling somewhere else -- and, when the merged entry kept
  the original's `key:` line, no trace at all: every inbound composite resolved
  onto the item that swallowed the other one and `refdes check` reported
  `0 errors`, exit 0, ready for `refdes release` to stamp a baseline over it.
  Any repeat is now reported, not just an `id:`: a repeated `body:` loses the
  earlier text from every rendered page just as quietly. One error per repeated
  key, naming the file, the line of *each* occurrence, the key, and the id the
  entry ended up with --
  `duplicate key 'id' in one mapping (lines 14 and 17) -- YAML keeps the last,
  so 'REQ-PWR-002' is dropped for 'REQ-PWR-003'` -- plus the remedy, which names
  the shape to look for (`put the '- ' back on its own line`). A repeat inside
  a file's `defaults:` block is reported as such, since a value lost there is
  inherited by every item in the file. Covered in Markdown front matter too,
  and in a nested mapping, not only an item's own top-level keys.
- **A file that reports a duplicate key is no longer rewritten by the load.**
  `refdes check` mints `key:` lines and expands bare references on every
  writable load. Doing that to a file whose mappings are known to be lossy
  moves the very lines the author has to read, and in the merged-entry shape it
  froze live references in *other* files onto the item that swallowed the
  vanished one -- in the same load that had just discovered the merge. Such a
  file is now left byte-identical: no key minted into it, no reference written
  into it, and the items in it publish no key rather than one that exists only
  in that process. The withholding is per file, so a clean file in the same
  project is still normalised. `refdes revise apply`, `refdes keys adopt`,
  `refdes keys restore` and `refdes calc-rewrite` refuse before writing
  anything, as they do for any build error. `refdes id` is the one command that
  still writes: it allocates ids for the pending items it can see, anchored to
  each item's own entry, and exits 1 with the load errors printed.
- **What you have to do:** if your build now fails with `duplicate key`, one
  mapping spells a key twice. In a list file, look for an entry that is missing
  its `- ` marker -- the entry above it will have two `id:` lines, or two of
  whatever else the two entries shared. Put the `- ` back on its own line above
  the `id:`, or delete the line you did not mean to keep. Before this change the
  same file loaded, and an `id:` lost this way took an item out of the model
  without a word: if you have merged item files by hand, check the ones you
  touched, since a merge that dropped a `- ` is exactly what this reports and
  nothing reported it before.

- **`component`'s `equivalent` link verb is now `drop_in`** — the pair that
  records interchangeability between two parts is now `drop_in` (no review
  needed) and `alternate` (functionally close, check before substituting).
  `equivalent` reads as the weaker of the two — "sort of equivalent" — which
  is backwards from what the verbs mean: the one that used to carry that word
  is the one that needs no review at all, and the difference between them is
  safety-adjacent, so the unambiguous industry phrase goes on the verb that
  means a part may be swapped without anyone re-checking it. Nothing else
  about the pair changes: both stay self-inverse, declared on `component`,
  restricted to `component` targets, and `alternate`'s required `rationale`
  is untouched. `refdes standard upgrade --to 3` rewrites every `equivalent:`
  line in a hardware@2 project automatically. A project pinned at
  `hardware@3` that still writes `equivalent:` fails the build with an error
  naming `drop_in` — an unknown link verb is normally only a warning, and an
  edge that silently stops being an edge is exactly the thing that must not
  pass quietly; the targets are still applied under the new name in the
  failing build, so nothing else in the report cascades off their absence.
  `hardware@1` and `@2` are untouched and keep spelling it `equivalent`. (A
  project pinned at `v1` or `v2` sees none of this.)

- **Breaking:** the bundled standard library ships `hardware@3`, and
  `refdes init` now pins new projects to it — v0.5.0's `init` wrote
  `refdes.yaml` with `standard: {base: hardware, version: 2}`; this
  release's writes `refdes-project.yaml` with `version: 3` (verified by
  running `refdes init` on a fresh directory). A new project therefore
  starts on the v3 vocabulary: one `body:` for prose (see the companion
  fragment on the `text:`/`method:` fold), `drop_in` for interchangeable
  parts, the merged `log` type (`decision` is retired), and no presets —
  `standard.add-preset` against a v3 pin reports
  `hardware@3 (available: [])`. Nothing changes for an existing project
  on its own: `hardware@1`/`@2` keep their frozen bytes, and the pin is
  what promises that; a v2 project sees v3 only when its author runs
  `refdes standard upgrade --to 3`. A project that hand-edits
  `standard.version:` to 3 without upgrading its content fails the
  build — the standard's own renames (`equivalent:` on a component,
  `text:` as a required field) are errors under v3, not warnings.
  See [upgrading from 0.5.0](upgrading.md) for the ordered path.

- **Breaking:** the project setting `history:` is renamed to `on_change:`, and
  the item front-matter override `history:` is renamed to `on_change:`. The old
  name collided with the history store and `refdes history` command family,
  while the key always set the default `on_change` mode (vocabulary-review.md
  P2; the owner lifted the hold on 2026-10-10). The value shape and precedence
  are unchanged: item field override, then whole-item mode, then schema field,
  then project default. An old spelling is a hard error naming `on_change:`;
  `refdes revise` cannot express either rename, so rename the setting in
  `refdes-project.yaml` and the override in each item file. The history store,
  `sealing: history`, and the per-field `on_change:` schema attribute are not
  renamed.

- **A field name that is a confident misspelling of a declared field is now a
  build error.** `partnum: TPS123` written where `part_number:` belonged used to
  cost a warning: `unknown field 'partnum' on component. Did you mean
  'part_number'?`, exit 0, site written -- and because `part_number` is what
  feeds the parts index, the part silently dropped out of the one report the
  field exists to feed, with no error anywhere to explain where it went. The
  did-you-mean was the good part and is kept; what changed is the severity. The
  same reasoning already governed a misspelled *link* verb -- `sattisfies:` for
  `satisfies:` has always failed the build, because a dropped traceability edge
  is not something a warning should be trusted to catch -- and a misspelled
  field is that same loss one level down: not a field you wanted that the schema
  lacks, but the field you wanted with its value going nowhere. The message now
  reads `unknown field 'partnum' on component -- did you mean the field
  'part_number'? A misspelled field name silently drops it instead of erroring.`
  and `refdes check` and `refdes build` both exit 1 on it. The value is still
  loaded under the key as authored, exactly as the link-verb error has always
  done it, so the file you are fixing still holds what you wrote. **Only a
  confident match changes severity.** A key with nothing close to it -- within
  the same 0.6 similarity the suggestion already used, unchanged -- has no typo
  interpretation: forward-compatible metadata, a field a future schema version
  will declare, deliberate extra data. That stays a warning with its wording and
  its hint exactly as they were, and the build stays green, which is the same
  posture the served API takes toward an unrecognized query parameter. A
  suggestion pointing at something that is not a declared field of the type --
  `boardd:` near `board:` -- likewise stays a warning. **What you have to do:**
  if your project has a field name that is one or two characters off a declared
  one, its build now fails until you fix the spelling; and check what that field
  was supposed to say, because the value has been sitting under the wrong key
  and out of whatever report it feeds. A project that only carries genuinely
  novel fields sees no change at all.

- **A scalar written for a list-shaped field is now a build error.** `tags:
  "power, analog"` -- a quoted string where a `[power, analog]` list belonged
  -- used to build clean: `refdes check` reported `0 errors, 0 warnings` and
  exited 0, and the value was stored as the *single* tag `"power, analog"`
  rather than two tags. Nothing downstream could tell the difference, and
  neither could a reader: `refdes ls --tag analog` still "found" the item,
  because tag matching is a substring test, so the wrong value looked right
  everywhere it could be looked at. A field declared `type: list` (or
  `checks`, `citations`, `options`, `tasks`) that receives anything other than a YAML
  list is now refused by name, by type, and with the value that was found:
  `field 'tags' is a list field, but it was given a string 'power, analog' --
  write it as a list, one entry per value (tags: [first, second])`. The value
  is never split on a delimiter: a comma guess is right for `"power, analog"`
  and silently wrong for a tag that legitimately contains a comma. The
  browser editor's create form already refused exactly these fields with
  exactly this reasoning, and now the loader and the editor share one
  constant (`model.NON_SCALAR_FIELD_TYPES`) rather than two copies of the
  same list. A link verb is unaffected and stays lenient: `satisfies: REQ-001`
  as a bare scalar is one target, one edge, and loses nothing. A project that
  has a scalar on a list-typed field today will now fail to build until the
  field is written as a list -- which is the whole point, since the value it
  was building with is not the value it looks like.

- **Breaking:** `field_sets:` is renamed to `sets:`. The rename lands with
  the composition widening (docs/design/composition.md): a set now carries
  `links:` and `body:` as well as fields, so the old name described less
  than the thing is. Rename the key in `refdes-schema.yaml` — the entries
  themselves are unchanged; a project still writing `field_sets:` gets an
  error naming the rename, not a bare unknown-key. Bundled standards
  already released (`hardware@1`, `hardware@2`) keep their frozen bytes and
  the loader reads either key from a bundle file; everything written from
  here speaks `sets:`.

- **`decision` is retired and the history-backed `log` absorbs it**
  (threads phase 4a, `docs/design/threads.md` §5). A verdict and a
  design-log entry are the same thing — a dated point on the project's
  timeline that records what happened and why — and the two types forced
  every decision to be authored twice: a `decision` item for the verdict,
  plus a `log` entry with a `records:` edge pointing at it. The merged
  `log` takes over `decision`'s vocabulary: `title:` becomes `summary:`,
  and `status`/`rationale`/`options`/`checks`, the
  `satisfies`/`constrained_by`/`selects`/`supersedes`/`blocked_by` links,
  `satisfying_statuses: [accepted]` and `check_severity: error` all move
  onto `log`. `date:` is optional and `status:` carries no default, so
  entries written before the merge keep their meaning;
  `legacy_prefixes: [DEC]` on the type keeps migrated items' DEC ids
  warning-free while new items mint `LOG` ids as always.
  `refdes standard upgrade --to 3` carries a v2 project across in the
  same refuse-and-roll-back transaction as the rest of the migration:
  `type: decision` to `type: log`, `title:` to `summary:`, and every
  `records:` edge to `follows:` — kept a structured link, because
  structured links are the spelling the surrogate-key machinery keeps
  current across a target rename, while a `citations: - item:` entry is
  bare-id data nothing maintains.
- **The migration manufactures a thread, and the first writable command
  after the upgrade captures history.** A `records:` edge was often written
  as inert documentation — "this entry is about that decision" — and it comes
  back as a real `follows:` thread edge, which the tool then maintains. The
  upgrade itself writes bare targets and no events; the next *writable* load
  (`check`, `build`, `index`, `id`, `fetch`, `audit` — anything not
  `--no-write`) freezes each migrated edge to its target's current thread tip
  and captures that target's snapshot:

  ```
  $ refdes check
  captured DEC-001: LOG-001 now follows it
  (minted 2 key(s) and rewrote 1 reference(s) while loading)
  2 items, 0 errors, 0 warnings
  ```

  The file now reads `follows: [DEC-001@k9585h4cgtm]` and one event has landed
  in `.refdes/history/events/`. From then on, editing that old decision is
  reported as edited-after-captured — still a warning, never a build error —
  naming the event that captured it. If you don't want those edges frozen,
  delete the `follows:` lines before your first writable command after the
  upgrade.
- **`log.date` moves from `on_change: log` to `on_change: invalidate`**,
  because the merged type is also the standard's activity log. A migrated
  decision's date now counts toward its content hash, so editing it
  invalidates downstream links and shows up in a baseline diff where it
  previously did not. No item orphans (`title:` → `summary:` and `records:` →
  `follows:` are the only losses), and `date:` stays optional.
- **The `design-debate` preset (`debate`, `option`, `claim`, `position`)
  is retired** with the type its grouping was built around. A project
  enabling it at `hardware@3` gets a load error naming the preset;
  migrate the entries to plain `log` items linked by
  `follows:`/`supersedes:`, or declare the four types in your own
  `refdes-schema.yaml` to keep them verbatim.

- **Breaking:** a link verb named like one of the engine's reserved
  front-matter keys (`id`, `type`, `body`, `former_ids`, `key`, `prefix`,
  `board`, `workspace`, `on_change`) is now a load-time configuration error
  (exit 2) naming the verb and the key it collides with -- a project that
  declared one must rename the verb to load again. Before this, front matter
  spelled that key for the engine and never for the link, so the verb could
  never be written on an item. The loss was silent -- a clean exit and no
  link -- for the list spelling `on_change: [MEMO-002]`, for a `body:`
  collision (the target was absorbed into the item's body), for a
  `prefix:`/`board:`/`workspace:` collision (absorbed as the item's own
  prefix/board/workspace hint), and for the list spelling `id:` (it silently
  became the item's id). The rest errored, but about the wrong thing: a
  scalar `on_change: MEMO-002` came back as a bogus "must be one of
  invalidate, log, ignore" error; `type:` errored as an unknown type in
  either spelling; a scalar `id:` naming a live item failed as a duplicate
  id (naming nothing live, it silently renamed the item); `key:` was read as
  the item's own surrogate key and rejected as malformed; and `former_ids:`
  was read as the item's own former ids and rejected for naming a live id.
  The check reads `parse.RESERVED` and `parse.OVERRIDABLE`
  rather than restating them, so the whole class is guarded, including
  reserved keys added later, and both ends of a verb are checked (a
  declared `inverse:` too). No bundled standard verb collides; only a
  project that declared such a verb sees the new error — which is the
  point: it previously had links it could not write.

- **Breaking:** the `on_change` mode `log` is renamed to `timeline`
  (vocabulary-review.md P9). The mode's whole meaning is "this change
  belongs in the field-level timeline the history layer has not built
  yet", and `timeline` says that without borrowing the name of the `log`
  item type. The rename covers the mode in every spelling: the project
  `on_change.default`, type/field/body annotations in `refdes-schema.yaml`
  and the bundled standard (all of `hardware@3`'s annotations now read
  `timeline`), the `refdes audit` report and `refdes schema --json`, item
  front-matter overrides (scalar, `mode:`, and `fields:` entries), and the
  docs tables. The old spelling's posture is P2's hard-error posture, gated
  by the standard pin: a v3 pin or no pin gets a load-time error naming
  `timeline` — for the settings default and schema annotations it is a
  configuration error (exit 2); on an item the error is reported and the
  override is still applied as `timeline` for that build, so nothing
  cascades off its absence. A project pinned to `hardware@1` or `@2` keeps
  reading `log` and keeps seeing it: the released standards spell the mode
  that way in their own yaml, so an ungated hard error would make the
  released standard itself fail to load — the pinned vocabulary is what
  the pin promises. `refdes rename` cannot rewrite mode values (its
  mapping sections rename keys), so a v2→v3 upgrade surfaces these errors
  and the author renames by hand; each error names the new spelling.
  `timeline` and `log` behave identically today — the difference is only
  the name, and the name is what P9 fixed.

### Added

- **hardware@3: `bound` now `extends: requirement`** (`docs/design/extends.md`
  phases 3-4). `bound` declares only its delta (`limit`, its own docs, the
  `refines`/`derives_from` targets); `coverable`, `coverable_statuses`,
  `body`, provenance/stewardship and `part_of` come from `requirement`. The
  resolved schema is pinned by an oracle test against the pre-conversion dump
  -- identical field for field and hash-, seal- and baseline-neutral. `bound`
  un-declares the `governed_by` link it would inherit with `governed_by: null`,
  a new `extends:` mechanism: `verb: null` in a child's `links:` removes an
  inherited link (not `[]`, which means unrestricted). An overlay writing that
  null for a link the type only inherits suppresses it (see the changelog
  fragment `extends-overlay-link-null`). No
  migration. The design-debate preset does not adopt
  `extends:` until after threads Phase 4.

- **`extends:` consumers and `coverage.group_inherited`** (`docs/design/extends.md`
  phase 2). A subtype is accepted anywhere a link target list names its
  parent (link validation, `conforms_to:`/`includes:` group tests, the
  verifier set, the JSON-schema completion text); a list naming the subtype
  still refuses the parent. Coverage needs nothing more: a subtype inherits
  `coverable:`/`satisfying_statuses:` and is scored by the parent's rules. New
  project setting `coverage.group_inherited`, **default `true` for every
  project, existing ones included** -- decided 2026-09-19, overturning the
  spec's own `false` default. With it on, an existing project that rebuilds
  gets subtype rows badged `(bound)` and sorted with their parent on
  `coverage.html`, subtype counts folded into the parent's summary row, and
  `{{index type=<parent>}}` listing subtype items under it; set
  `coverage.group_inherited: false` for the old output. `{{index}}` also takes
  `subtypes="true|false"` to override the setting per block. A project with
  no `extends:` sees no change.

- **`extends:` -- single-level type inheritance, engine** (`docs/design/extends.md`
  phase 1). A type may declare `extends: <type>` and write only its delta:
  `fields:`/`links:` merge by key (an override replaces the whole definition),
  `body:` and every scalar (`coverable`, `coverable_statuses`,
  `satisfying_statuses`, `preview`, ...) are inherited unless the child gives
  its own. `prefix:`, `label:` and `plural:` are identity properties and are
  never inherited -- a child missing any of them is a load error, as is
  extending a type that itself extends (`types.thermal_bound.extends names
  'bound', which itself extends 'requirement'. Single-level inheritance only;
  ...`), extending a set, an unknown type, or itself, a preset extending
  another preset's type, making a parent-required field optional, or lifting a
  parent's `append_only`. Resolution runs on the fully merged schema, so an
  overlay edit to a parent reaches its children. `ItemType.extends`,
  `Project.subtype_map` and `is_subtype()` expose the relation; consumers
  (link validation, coverage, index, completion) follow in later phases, and
  the bundled standard adopts it last. Nothing in hardware@3 uses it yet.

- **Surrogate keys, layer 2: hashing on the key, and link expansion**
  (`docs/design/keys.md`). Two changes, landed together because the second
  has to be provably neutral against the first:
    1. **Content hashing** (`build.compute_hashes`, `HASH_FORMAT = 2`): a
       link target now contributes its *resolved key* to the owning item's
       content hash, not the display-id text. Renaming an item's display id
       no longer churns the hash of anything that links to it -- verified
       empirically against this repo's own project (renaming `REQ-PWR-002`
       changed 0 of the 19 other items' hashes, including all 6 that link to
       it) rather than merely asserted. An existing stamped baseline or
       seal, recorded under the pre-keys hash definition, is carried
       forward automatically the first time it's next compared or verified:
       if the item's content demonstrably hasn't changed (its hash under
       the *old* definition still matches what's stored), the stored hash
       is silently upgraded in place; if it doesn't match, the entry is
       left untouched and reported as `uncomparable` rather than guessed
       at. Baselines record which format each entry is in (`hash_format:`);
       seals, having no per-entry field to spend on it, self-describe by
       construction once upgraded (see `seal._matches_sealed_hash`).
    2. **Link expansion** (`refdes/links.py`): a bare `satisfies: [REQ-001]`
       is expanded in place to `satisfies: [REQ-001@k7f3m2q9x4b]` the first
       time it resolves to a keyed item, the same automatic-side-effect
       posture key minting already has, gated by the same `--no-write`.
       Resolution now reads only the part after `@`; the display half is
       never consulted, not even as a fallback for an unresolvable key.
       Frozen once written -- this module never rewrites a composite it
       already produced, and never touches a flow-style list entry
       (`- {id: X, satisfies: [Y]}`), a disclosed, narrow gap left bare
       rather than half-handled.

  Fixing hashing surfaced five other places that resolved a link target by
  treating it as a bare display id and would otherwise have silently
  misbehaved the moment a target got composite-expanded: `blocked.py`'s
  chain/root resolution, `blocks.py`'s `{{cascade}}` walker, coverage's
  satisfied/verified/addressed accounting, the cross-workspace lint, and
  `stub-tests`'s already-covered check. All five now read a new
  `Item.resolved_links` field (`resolve_links`'s own resolved output)
  instead of raw `links`. `checks: [{value, against}]` is a separate
  mechanism, not a `links:` reference, and is not covered by expansion --
  `against:` stays a bare id and is not yet rename-safe.

  Still design-only at the time of this entry: the corruption lint, `refdes
  keys adopt`, the display-half refresh-on-rename mechanism, and anything in
  `revise.py` or `former_ids.py`. All four have since shipped — see the
  `changelog.d/` fragments (`key-corruption-lint.added.md`,
  `keys-adopt.added.md`, `key-label-refresh.added.md`,
  `revise-keys-cleanup.changed.md`) and `docs/design/keys.md`'s own
  implementation-status paragraph, which is the accurate, current record.
- **Surrogate keys, layer 1: format and minting** (`docs/design/keys.md`).
  Every local item now gets an opaque, immutable 11-character `key:` --
  10 random Crockford-base32 data characters plus a Damm check character,
  minted automatically by any command that loads the project (`refdes/keys.py`,
  wired into `cli._load()`) and written back next to `id:`, the same
  write-back path `refdes id`/`former_ids:` already use. `key` joins
  `parse.RESERVED` -- hard-reserved like `id`, not overridable like `prefix`,
  so a hand-rolled schema declaring its own `key` field can't shadow
  identity. A new global `--no-write` flag suppresses minting for a
  genuinely read-only pass (CI, inspecting someone else's project, a
  bisect); an item with no key yet still parses, validates, and builds --
  a key is a precondition for being durably referenced, not for existing.
  The design doc's own recommendation changed during implementation: the
  check character is Damm, not the originally-recommended Luhn mod 32 --
  see the doc's amended §1 for the measured numbers behind that call. This
  is the format-and-minting slice only; link resolution, hashing, the
  corruption lint, and `refdes keys adopt` were later layers, design-only at
  the time of this entry and since shipped (see the layer-2 entry above and
  `docs/design/keys.md`'s implementation-status paragraph).
- `refdes audit` reports `allocated` ledger entries with no live item and no
  `former_ids:` explaining them (issue #6, finding 10 part 2's narrower,
  informational half). Not a fix for hand-typed id reuse after deletion --
  investigated at length and found undetectable from project state alone,
  see `docs/ids.md`'s "Numbers are never reused" and
  `docs/design/keys.md`'s "Why this is the root fix" -- only for the window
  between a deletion and any later re-typing of the same id, and only when
  `refdes audit` happens to run during it.
- `refdes index`'s output now includes `next_ids`, the next free number per
  id prefix (one more than `ids.high_water()`'s own reported maximum,
  unioned across live items and the ledger's burned/allocated history). Lets
  an editor offer the next id as a completion while a new item's id is still
  being hand-typed -- the one population id completion never covered, since
  a brand-new item's id doesn't exist yet to be completed from.
- A GitHub Actions workflow (`.github/workflows/docs.yml`) that runs
  `refdes build` inside `docs-site/` on every push to `main` and publishes
  the result to GitHub Pages. Before this there was no point between a
  change landing on `main` and someone being able to browse the current
  reference docs as an actual rendered refdes site -- `docs-site/`'s output
  is gitignored on purpose (`_docs/`) and was never committed, so a human
  had to clone the repo and run the build by hand. Requires GitHub Pages to
  be switched on for this repo (Settings -> Pages -> Build and deployment ->
  Source: GitHub Actions) before the first run can deploy; not something
  this change can do on its own.
- Documented the difference between `source:`, `note:`, `rationale:`, and
  `body:` in `docs/authoring.md` -- previously only inferable by reading
  each field's `on_change:` mode in the schema itself (`note:` wasn't
  mentioned anywhere in the docs at all).
- `refdes build --dry-run`: renders the site for real (same output
  directory, real HTML) without sealing new log entries -- the one command
  with a permanent side effect on an ordinary run that had no way to preview
  first. Unlike `id`/`revise`/`stub-tests`'s own `--dry-run`, which print a
  preview and write nothing, this one still writes -- only the seal-recording
  side effect is skipped. Output is watermarked with a "Draft build" banner
  on every page so a preview render can't be mistaken for the sealed site.
- VS Code id completion (`editors/vscode/extension.js`) now also matches
  against an item's source file and board, not just its id and title --
  typing `power` narrows the dropdown to items declared in `power.yaml`, or
  on the `power` board, exactly as typing `REQ-IO` narrows by id prefix
  today. Both were already in the index payload `refdes index` sends the
  extension; this is a filter-text change only.
- `refdes ls`: a filterable, human-readable listing of existing items (id,
  type, board, title), for everyone not using the VS Code extension --
  `index`/`index --compact` is the same data but a whole-project JSON blob
  built for editor tooling, with no filtering and unreadable without piping
  it through something else. `--type`, `--board`, `--file`, `--tag`, and a
  free-text positional query that matches title *and* `tags:` -- tags: is
  `on_change: ignore`, so retagging never invalidates anything downstream,
  which is what makes it the right place to invest in findability, and what
  makes reaching it in search worth doing.
- `lint_own_tags: true` (`refdes-project.yaml`, default off): warns on an
  item whose `tags:` are entirely inherited from its file's `defaults:`, or
  absent entirely -- as hard to find later as having no tags, since a
  file-level tag set is identical across every item in the file and just
  re-encodes which file it's already in. A bare presence check would fire
  on almost nothing (`tags:` is nearly always set once in `defaults:`, so
  every item in the file inherits a non-empty list); `inherited_fields`
  (this release's `defaults:`-provenance tracking) is what makes the real
  signal checkable. Opt-in, following `boards.lint_tokens()`'s own
  precedent: `tags:` is optional by design, and plenty of projects won't
  want the noise. Sequenced after `refdes ls --tag`/free-text search, since
  the lint only points at something actionable once search can act on it.
- `{{index}}` gains a `tag="..."` parameter scoping the listing to items
  carrying that tag -- the same single named filter `board=` already is,
  validated against the tags some local item actually carries (with the
  usual did-you-mean on anything else, and deliberately not a query
  language). `tags:` is the one grouping field that follows neither board
  nor type lines, and `{{index}}` was the only surface unable to select
  on it.

- Baseline diffs now report display-id renames as `relabelled` when the baseline and current item share a surrogate key, instead of reporting a removal and addition.

- **A board can declare `conforms_to: [GRP-…]`** — per-(item, board) coverage
  for cross-cutting contracts. A platform-wide requirement ("every board with an
  ARM MCU uses the standard 10-pin debug header") is a single item, so coverage
  reported it `satisfied` the moment *any one* board complied. Name a
  `hardware@3` `group` in a board's registry entry and every member of that
  group gets its coverage computed again for that board, counting only that
  board's own satisfiers — a satisfier with no board counts for no board, while
  still satisfying the item for the project as a whole. Every pair still short
  of `satisfied` is a warning naming the board; `coverage-<board>.html` gains a
  **Conforming contracts** table listing those members with their stage on that
  board even when the requirement lives elsewhere, and `coverage.html` marks the
  item with `not yet satisfied on boards: …`. A `conforms_to:` target that is
  not an existing group item is a **build error**, never a silently empty
  obligation set — the same posture as an unregistered `board:`. A project with
  no `conforms_to:` anywhere builds and renders exactly as before.
  (docs/design/backlog.md finding 24; see
  [multiple boards](../docs/multi-board.md#conforming-to-a-shared-contract).)
- **`conforms_to:` must be a list of group ids** — `conforms_to: GRP-001` was
  iterated character by character, so a missing pair of brackets surfaced as a
  "does not exist" error per letter. A non-list value, or a non-string element,
  is
  now one configuration error naming the board and the key. And the
  not-satisfied-on-board warning only appends its `— see
  coverage-<board>.html` pointer when that page will actually be rendered: a
  board with no items of its own gets no report pages, and its warning no
  longer points at one.

- A board can now declare `includes: [GRP-...]` in the `boards:` registry:
  the members of those group items are displayed and listed on that board's
  scoped pages — document, parts, references, log, and `{{index board:}}`
  tables — labelled "shared, via GRP-...", and a board whose only parts are
  included ones now gets a parts page instead of none. Included items are
  never counted: summary numbers, coverage rows, and the release gate still
  cover only items the board owns, and the membership manifest, per-board
  seals, board-move warnings, and `items.json` are unchanged. Validation
  mirrors `conforms_to:` exactly — a bare string is a configuration error
  and a target that is not an existing group is a build error.
  (docs/design/backlog.md finding 33)

Item creation in the browser editor (Slice 3). `ids.py` splits the pure
planner `plan_new_id()` (what id WOULD be minted, nothing reserved) from
`reserve_id()` (the ledger mutation, called only inside the same transaction
as the file write). `serve/edit.py` gains `create_item`, running under the
same per-project write lock as `apply_edit`: it plans the id, mints a key,
validates fields against the resolved schema (a declared `date` field
defaults to today in the project's own `date_format` via the new
`dates.format_date`), composes the item text from the scaffold's initial
field set and the patcher's round-trip-checked scalar emitter, gates the
whole thing through an overlay load (exactly one more item, no new errors,
the new id resolving with the minted key), writes atomically, and only then
reserves the id -- a failed creation burns nothing. Three destination
shapes: append an entry to an existing YAML list file, append a fenced
document to a multi-item Markdown file, or create a new single-item
Markdown file; the destination arrives as a suggestion from the type's most
common source file and stays a plain overridable path. An explicit id
override is honoured verbatim or refused against the prefix's high-water
mark, never renumbered. Amending a sealed log is pure creation: a new
entry carrying an `amends:` composite from `links.composite_for`, with the
sealed entry's bytes never touched. API: `GET /api/create/schema`,
`GET /api/create/preview` (pure id preview and destination suggestion),
`POST /api/items/create`. The UI gains a New Item form (`#/new`) reusing
the editor's field controls, now factored into `controls.js`, with a live
id preview that reserves nothing, and sealed append-only items offer
"Amend this sealed log" linking to the pre-filled form.

- Document browser image upload in the Markdown authoring guide, including
  file limits, upload-then-save behavior, conflicts, and sealed-entry handling.

Structured link editing in the browser editor (Slice 2). The patcher gains
`AddLink`/`RemoveLink` ops that edit all three source shapes a link list
takes today -- scalar, flow list, block list -- in place: a scalar widens to
a flow list keeping the original spelling, a block list grows at its own
indent, and the last target leaving deletes the verb entry. Comments in any
covered span refuse, same contract as `SetField`. The edit service resolves
the target under the write lock, validates it against the schema's declared
target types for the verb, and always writes the `DISPLAY-ID@key` composite
from `links.composite_for` -- a target with a null artifact key is refused,
never written as a bare id. `POST /api/item/<ref>/edit` accepts
`add_link`/`remove_link` with `{verb, target}`; `GET /api/item/<ref>` now
lists each editable verb with its allowed target types and current targets.
The editor UI grows a picker per verb -- current targets with remove/undo,
a filtered candidate list from the same `/api/items` API, adds and removes
riding the existing draft, save, revision, and conflict machinery.

- **New docs page: the browser editor guide.** `docs/browser-editor.md`
  documents the `refdes serve` editing surface for authors: the eleven
  formatting buttons and their four keyboard shortcuts (what happens with a
  selection, with a bare caret, and on a second press), the seven refdes
  buttons — the `[[ID]]` picker, the calc-fence and inline-span skeletons
  and the save gate that refuses to write them unfilled, figure/value
  insertions, the images and sources panels — the live inline calc panel
  (stale/ok/error rows, update-while-I-type, the Fill button), the
  per-browser font setting, draft/save/discard, and the read-only rendering
  of a sealed log entry. Nav, CLI-reference, and markdown pointers added;
  design-doc v1 item 5 marked shipped. Every behaviour on the page was
  verified in live browser runs (Chromium and Firefox) against `refdes
  serve`; the create form has no bar, and the skeleton-gate messages quote
  the build verbatim.

- A named calc block can be linked from prose: `[[DEC-PWR-001#calc:losses]]`
  links to that block's table on its owner's page, at the anchor naming gives
  it. `[[DEC-PWR-001#calc:losses|DEC-001's losses calculation]]` sets the link
  text. Like a `#field` fragment it links and never inlines, so it cannot go
  stale when the numbers move (docs/design/named-calc-blocks.md §5.3).
  The `calc:` prefix is required: field names are schema-declared and block
  names are author-chosen, and a bare `#losses` would have to be resolved by a
  precedence rule nobody reading the page can see. A miss is a warning, never
  an error — a broken prose link must not fail a build — and it names what the
  target does have: `[[DEC-PWR-001#calc:loess]]: DEC-PWR-001 has no calc block
  named 'loess' (it names: losses, supply).`, or, when the target's blocks are
  unnamed, `add id="..." to its fence to make this link work`. Renaming a
  block breaks links pointing at the old name loudly at the referring line; it
  breaks no arithmetic, because no arithmetic refers to blocks. A `#calc:`
  fragment on a `[[fig:...]]` or `[[cite:...]]` reference is the warning those
  forms already produce for any fragment — neither is addressed by fragment.

A calc block can now read another item's value by name:
`V_in = DEC-PWR-001.V_in`, optionally with the pipe unit
(`V_in = DEC-PWR-001.V_in | V`). The reference is a real dependency: calcs
evaluate in dependency order across items, the target is stored expanded as a
`DISPLAY-ID@key` composite and refreshed on rename by the same rule as every
other structured reference, and units and tolerances flow through untouched.
A missing item, a missing name, or a target whose own calc failed is a loud
error at the referring line — never a silent default — and a cycle between
items is an error naming the full path (`calc reference cycle: a -> b -> a`).
The rendered calc table and the index export show the reference readably.
References into imported items are refused with a message. See docs/math.md.

- A calc reference can name one of the target's declared fields: `Rds =
  DEC-001.$rds_on | mohm` reads the field's saved value (a plain quantity)
  in a fence line or an inline span. The read is the saved item, so it
  creates no dependency edge — `X.$field` inside `X` is legal, and the
  field's value is not part of the referring item's hash, so editing the
  field moves the computed result, not the referring item's content hash.
  Bare `ITEM.name` keeps resolving to the calc value, and warns when the
  target has a field of that name (empty, null, and list-valued fields
  included). Undeclared, empty, list-valued, and non-quantity field values
  are loud errors naming the field, as is a field spliced into larger
  arithmetic.

- Calc blocks accept the Calcpad-style unit spelling: the unit a result is
  presented in goes after the expression — `P_mW = V_out * I_load | mW` —
  converting and asserting the dimension exactly like the old
  `P_mW : mW = V_out * I_load` did. Whitespace around `|` is optional; the
  unit accepts compounds (`W/in^2`), aliases, and house units. Writing both
  spellings on one line is an error naming both. Prose references gain the
  same form: `{{P_diss | mW}}` presents that value converted to `mW`, and a
  unit of the wrong dimension is a build error at the reference rather than a
  silent fallback. The old `: unit` spelling is retired — see
  `calc-colon-units-retired.breaking` and `refdes calc-rewrite`.

- **Calc blocks can call named equations the project defines** (new
  `equations:` block in `refdes-project.yaml`, documented in `docs/math.md`), so a
  formula is written once and reused instead of retyped per output, per
  rail, per input: declare
  `current_limit: {params: [K, V, R], expr: K * V / R}` once and call
  `current_limit(2500, 0.8 V, 3.3 kohm)` from any calc block on the site.
  Calling one is not a new evaluator — arguments bind to `params` and the
  body evaluates exactly as if written inline, so units come from the
  arguments (`V / kohm` returns amps, and passing a mass where a resistance
  belongs is an ordinary dimensionality error at the call site) and
  tolerances propagate as usual, whether carried by an argument or attached
  to the result. `note:` on each equation is provenance (a datasheet page,
  an application note) for whoever maintains it; nothing reads it at build
  time. The namespace is project-wide, like `units:`. Three rules: an
  equation may call another equation, but a cycle is a build error naming
  the path that closes it (`equation cycle: a -> b -> a`); an equation
  cannot shadow a built-in (`sqrt` has to mean one thing everywhere, so
  redefining it is rejected, not silently preferred); and arity is checked
  against `params` by the same call path that checks built-ins, so
  `current_limit() takes 3 argument(s) (K, V, R), got 2` reads like any
  other call error.

- `refdes calc-rewrite`: transactionally rewrites retired
  `name : unit = expression` calc lines into the pipe form
  `name = expression | unit`, inside ```calc fences in item bodies only
  (Markdown and YAML block scalars; prose and `{{name}}` references are
  never touched). Indentation and comments survive byte-for-byte, and the
  command is idempotent. Like `refdes revise`, the whole plan is verified
  before anything is written, the rewritten project is reloaded and fully
  validated, and every calc's evaluated result and unit are compared
  against before -- any change in what a calc computes rolls every file
  back. Content hashes and calc hashes are carried forward across stamped
  baselines, so a spelling-only rewrite is not reported as a content
  change or as stale arithmetic. Sealed append-only entries are never
  rewritten: each old-spelling line inside one is listed (file:line, id)
  and left working on the old spelling until history-backed resealing
  lands. `--dry-run` reports every file and line on a throwaway copy of
  the tree (the same validation runs); `--no-write` behaves as dry-run.

- A calc block can read a named number from a repo-local CSV:
  `eff = source("analysis/power-budget.csv", "tps62913_half_load_eff") | 1`.
  The file is a same-item `citations:` path with a `key,value` table;
  `refdes fetch` extracts each used key once and pins it in
  `.refdes/citations.yaml` (`values:`), and `check`/`build` read only the
  lockfile. The `| unit` is mandatory and labels the bare number; every
  ambiguity (missing/duplicate key or header, blank or non-numeric cell,
  units, `1,000`, non-ASCII digits, overflow) is a fetch error that leaves the
  old pin untouched. A changed source file **warns loudly** — naming the file,
  key, locked vs current value and the exact `refdes fetch --update --path …`
  that accepts it, on the console and on the rendered calc row — while the
  build keeps using the locked value; `--require-citations` makes it an error.
  `fetch --update` prints `old -> new` and an advisory note on an exact 1000x
  change. See docs/math.md.

- A `{{calcblock}}` block renders one named calc block's rows on a narrative
  page: `{{calcblock item="DEC-PWR-001" block="losses"}}` prints the same
  table the owner's own page prints — expression, result, bounds, unit
  assertion, comment, anchor and caption — under a caption line naming the
  owning item (linked) and the block. It reads the rows the build already
  computed (`item.calcs`, tagged by `CalcLine.block`) and never evaluates
  anything: a row whose expression would fail today still renders exactly as
  the owner's page renders it, error row included, because the failure is the
  owner's and the build already reported it at the owner's line. One directive
  renders one block — there is no `all=`, no `board=`/`tag=` narrowing, and no
  render-everything mode, so two blocks on one page is two directives. Local
  items only: an imported item is refused with an error pointing at the
  upstream project's own page. Errors are named, never silent — an unknown
  block name lists the names the item does have, an item that computes nothing
  says so, and the parameter set is closed (`block`, `item`). The block is
  display-only: it is never hashed, never sealed, and `build --no-write`
  produces byte-identical output. (docs/design/named-calc-blocks.md Phase 3)

- **A dead `status:` default now warns instead of passing silently.**
  A list or Markdown item file whose `defaults:` declares a `status` value
  no item in the file actually carries — every entry's own value won, or no
  entry has been written yet — is dead configuration, and gets a
  project-suppressible warning naming the fix (set an item's status, or
  drop the `status:` key from `defaults:`). The warning is entirely
  content-derived: nothing about the file's name or location is read, so
  renaming or reorganizing a file changes nothing that fires.
- **`refdes new <type> --list` prints a list-file skeleton.** One
  `defaults:` block carrying the type and the status field's declared
  default (omitted when the type declares no status field), then one empty
  entry — the layout recommended in `docs/parts.md` for a board's
  candidate shortlist. It prints the mapping form every list file must
  have, writes nothing (so redirecting it into place and backing it with
  `--no-write` are both safe), and `refdes init`'s closing message now
  points at that layout section.

- **Changelog entries are now one fragment per change.** `CHANGELOG.md`'s
  `[Unreleased]` section is no longer edited by hand, so concurrent changes no
  longer collide on the same section. Each change that deserves an entry
  contributes `changelog.d/<slug>.<category>.md` (see `changelog.d/README.md`),
  and `python release.py cli <version>` folds the pending fragments into
  `[Unreleased]` and deletes them. What a release will contain is now a
  directory listing instead of a diff.

- A type's `check_severity:` may now be written as a mapping from `status`
  values to severity levels, so the same failing check is reported at
  different levels across an item's life — `candidate: info`,
  `selected: error` — instead of one level per type. The mapping must cover
  every declared status or declare a `default:` fallback; an uncovered
  status, an unknown key, a bad level, or a mapping on a type with no
  `status` field are all load errors naming the fix. Scalar
  `check_severity:` is unchanged, byte for byte: projects that never use
  the mapping form see identical diagnostics, ordering, and exit codes.
  The `info_check_failures` release gate resolves severity per item, so a
  status change alone can move a failing check between the (default-off)
  info bucket and a build-blocking error.

- The test suite now runs on Python 3.13 as well as 3.11. Each job installs
  the project normally (`pip install -e ".[dev]"`), so pip resolves the newest
  dependencies that interpreter can take, and those sets are not the same
  version: `60 uA` in a calc rendered as `60 µA` on 3.11 and `60 μA` on 3.13
  from the same source tree, because pint 0.26 -- the first pint installable
  on 3.12+ -- spells its micro prefix U+03BC GREEK SMALL LETTER MU where 0.25
  spelled it U+00B5 MICRO SIGN, and it is the interpreter that decides which
  pint gets installed. `pyproject.toml`'s classifiers have claimed 3.11
  through 3.13 for a while and only one of them was ever executed. The new job
  is ubuntu-only and the existing 3.11 job is unchanged on both OSes, so this
  costs one runner rather than three.

- A citation entry can declare an optional `id:` (letters, digits, `-`, `_`
  only), unique across the whole project the same way a figure id already is
  — a duplicate is a build error naming both locations, and an invalid one is
  rejected at declaration. `[[cite:<id>]]` (or `[[cite:<id>|label]]` for
  custom text) links to that citation's own row on the page of the item that
  declared it; an unknown id warns and renders in red, and a `#field`
  fragment on a cite reference warns exactly as it does on a figure
  reference. The matching row on the item page carries `id="cite-<id>"`. A
  citation with no `id:` renders exactly as before. See [citing a
  datasheet](markdown.md#citing-a-datasheet).
- `revise` now also reports a stale `[[ID#field]]` fragment when the same
  rename mapping renamed that field on the id's own type, even when the id
  itself did not change.

- A citation entry can declare `section:` — the title of a heading in the
  cited PDF instead of a page number. `refdes fetch` reads the document's own
  outline (bookmarks) and records the page that title points at in
  `.refdes/citations.yaml`, next to the sha256; builds never open a PDF, so
  `build` and `check` stay offline and hermetic. The resolved page fills both
  places `page:` already did — the `#page=N` fragment on the link and the Page
  column — and an explicit `page:` wins if both are present, with a warning
  naming both when they disagree. Titles are matched exactly and
  case-sensitively after whitespace is collapsed; nothing is fuzzy, and a
  section that cannot be resolved is a `FAILED` line from `refdes fetch` and a
  nonzero exit, never a silent skip or a guessed page: no outline in the PDF,
  no entry with that title (the closest titles are offered), the title appears
  more than once (every page it is on is listed), the file cannot be parsed,
  `pypdf` is not installed, or — on `--update` — the section is gone from the
  new revision, which says so along with the page it used to be on. A failed
  lookup still leaves the pin recorded, and drops the unresolved section from
  the lockfile rather than leaving it pointing at a page the new bytes may not
  have. `section:` needs the bytes, so it is allowed on a local `path:` and on
  a remote citation with `keep_copy: true`, and refused at build time on a
  hash-only remote citation. Resolution needs the new optional extra
  `refdes[pdf]` (`pip install refdes[pdf]`), which is imported lazily and only
  by the features that read a PDF, so a project with no `section:` and no
  datasheet to browse never imports it. A `section:` with no
  resolved page in the lockfile warns at build, and is an error under
  `--require-citations`. A page belongs to the bytes it was read out of: the
  lockfile records the sha256 the pages were resolved against, `build` checks it
  before using one, and a page resolved against different bytes warns and renders
  no page instead of linking into the wrong revision. So re-pinning a path
  re-resolves every section any item cites for it — including items outside the
  run's `--item`/`--path` scope — and drops any section that stopped being
  cited; and a local file that changed since it was pinned is not resolved
  against at all without `--update`, which is what the failure tells you to run.
  See [citing a section by name](markdown.md#citing-a-section-by-name).

- A `{{compare}}` block renders a candidate-comparison table on a page:
  `{{compare type="component" against="BND-PWR-011, BND-PWR-012"
  columns="part_number, status, calc:I_out, calc:I_q"}}` lists this
  project's own items of that type — ID-ascending, always — with one
  column per bound showing the item's recorded check outcome (`pass +88%`,
  `fail −33%`, or an em dash when nothing was recorded). The block only
  reads checks the build already evaluated; it never evaluates a bound
  against an item itself, so a value with no `checks:` entry shows the em
  dash rather than a computed verdict. Optional filters: `board=`,
  `status=`, `subtypes=`, `tag=`. A bound no row in the selection checks
  against warns, naming the bound and the page, and an empty selection
  renders a paragraph instead of a table. The block is display-only: it
  is never hashed, never sealed, and `build --no-write` produces
  byte-identical output. (docs/design/candidate-parts.md §3)

- Docs: three vocabulary-review fixes, no engine or standard change.
  `docs/links.md` gains a "Which compliance verb?" table for `refines`,
  `derives_from`, `governed_by`, `constrained_by`, `satisfies` and preset
  `met_by`, with the two columns that decide the choice — feeds coverage,
  and changes the target or just points at it — read off the resolved
  `hardware@3` schema and `build.compute_coverage`; it also records that
  the `met_by` preset no longer exists in `hardware@3`, which ships no
  presets at all. `docs/coverage.md`'s "Which links feed coverage" is
  restated with no exception: the suffix never tells you whether a link
  feeds coverage; the type's `satisfying_statuses` and `verifying_statuses`
  do (the legacy authored-`verified_by` spelling is now presented as what
  the rule implies, not as an exception to it). `docs/standard-library.md`
  gains "Three questions before naming a new thing", the pre-naming check
  for anyone adding a word to a standard, preset or project overlay.
  Nothing to do.

- The editor server gains `POST /api/item/<ref>/continue`, the HTTP face of
  the continuation operation: a JSON body of `{"ticks": [[task id, wanted
  state], ...], "expected_revision": "<file revision>"}` appends an entry to
  the tip's thread carrying the tip's ticked-up task list, answering with the
  same shapes as `/edit` (200 applied, 409 conflict with the current file,
  422 refusal, 400 malformed request) under the same launch-token, Origin and
  `--no-write` gates. The task pane's Save UI reaches it in this same
  release.

Links at creation. `POST /api/items/create` gains a `links` field: an object
mapping a declared link verb to the one or more targets it should carry, so
authoring "a test that verifies these two requirements" is one request instead
of a create plus one `add_link` edit per link (the create form could set scalar
fields and nothing else, which made every link a second round trip). It is
`amends:` generalised, not a second mechanism: `serve/edit.py` resolves each
verb under the same per-project write lock, against the same read-only snapshot
the item text is planned from -- the verb must be declared by the type, each
target must exist and be of a type the verb accepts, and what is written is
always `links.composite_for`'s `DISPLAY-ID@key`, never the spelling the client
sent. A target may be named by display id, surrogate key, or a composite the
client already resolved as far as it could, in which case the key half is what
resolves and a composite naming no key is refused rather than trusted. Each
verb becomes one line in the flow-sequence spelling the standard's own items
write (`verifies: [REQ-001@…, REQ-002@…]`), appended through the existing
`link_lines` seam, so the resolved links are in the item's very first write and
all three destination shapes -- YAML list file, multi-item Markdown file, new
single-item Markdown file -- carry them without any destination-specific code.
Anything that does not resolve refuses the whole creation with nothing written:
an undeclared verb (naming the verbs the type does declare), a target of the
wrong type (naming the types the verb accepts), a target that is not in the
project, a target carrying no artifact key (which would drop the identity the
link is for), the same target named twice -- compared on what the refs resolve
to, so `REQ-001`, its bare key and `REQ-001@key` are one target asked for twice,
which is what `add_link` already refuses on an existing item -- and the same
verb requested twice, once as `amends:` and once inside `links:`. A request with
no `links` is byte-for-byte what it was before.
Malformed `links` -- not an object, an empty target list, a target that is not a
string -- is a 400 at the HTTP edge, the same shape/meaning split as `fields`:
what could not be a request is the route's, what does not resolve is the
service's 422.

- The test suite includes a cross-platform lint (`tests/test_crossplatform_lint.py`): multi-line text-mode fixture writes in byte-asserting tests and unnormalized `os.path.relpath` results in `src/refdes` are frozen in a ratchet baseline that fails when any file's hit count rises, and demands the baseline be lowered when a count falls (`python tests/crossplatform_lint_baseline_update.py`).

- Added `tools/docs_context/refs.py`, a maintainer-only tool (not shipped in the package) that parses a docs page with the site's own markdown parser and prints one JSON object of fact cards for every code ref, file ref, `refdes` command and link the page makes; it is strictly read-only, refuses paths that escape the repo before opening them, and runs a command's `--help` as a list argv only when refdes's own argparse accepts the verb path.

- Added `tools/docs_context/server.py`, a read-only local web viewer for the
  references one docs page makes — a maintainer-only tool, not shipped in
  the package, that imports DC-1's `refs.py` and so needs the refdes
  project dependencies: run
  `python tools/docs_context/server.py docs/<page>.md` and open the printed
  loopback URL to see, per block, the code refs, file refs, commands, and
  links the page makes, each with its DC-1 card and a red flag on anything
  broken (missing file, cited line past the file end, missing symbols, broken
  anchor, unknown command). Polls the file's mtime and re-renders in place on
  edits; stdlib only, loopback only, GET/HEAD (every other method is a 405
  JSON), writes nothing. A page edit that touches no command now re-resolves
  in milliseconds: the per-command `--help` cards are memoized per repository
  and verb path, keyed on the CLI source's (mtime, size), so editing
  `src/refdes/cli.py` — the help those cards quote — invalidates them and the
  next resolve re-runs the (list-argv, shell-free) spawns.

  Each card now carries three ask buttons (explain / misread / match) answered by
  a local model as a READING AID only: `POST /api/ask` takes nothing but a block
  line, a ref index, and one of the three fixed question names, builds the prompt
  from the server's own current analysis (the browser can never supply prompt
  text), and answers with plain text rendered via textContent. One request at a
  time (409 busy); `--llm-url` (default `http://127.0.0.1:8080/v1`) and
  `--llm-model` control the endpoint, which must be loopback — a non-loopback
  url is refused at startup, before any socket opens, so the prompt never
  leaves the machine.
  The loopback rule is literal: only the name localhost and loopback ip
  literals (127.0.0.0/8, ::1) are accepted -- a lookalike name like
  127.evil.com is not -- and redirects from the endpoint are refused, so
  the prompt is never resent to a url the guard did not vet.

  The viewer can now follow the editor's cursor: `POST /api/focus` takes
  `{path, line}` (the same guards as `/api/ask`: the `X-Docs-Context: 1`
  header, own-Origin, 415 on a non-JSON body, a 1024-byte body cap), and
  when the path names the served doc the server resolves the line to its
  block from its own cached analysis and remembers it IN MEMORY ONLY (a
  lock-protected, monotonically increasing seq; nothing is ever written to
  disk); any other path is answered by string comparison alone
  (`{"followed": false, "reason": "other-doc"}`), never opened.
  `GET /api/focus` reports the remembered focus cheaply (never parses), and
  the page polls it on the existing mtime interval: with the default-on
  follow checkbox, the focused block is selected and scrolled into view; a
  manual click wins until the next posted focus; a page opened for another
  doc is never moved.
  (The viewer answers requests on one thread per connection, and
  the focus POST made the analysis cache a second concurrent writer, so the
  cache hit-check, eviction and store run under one lock — two threads
  evicting at the 32-key cap used to race the eviction — while the analysis
  itself stays outside the lock.)

- Docs: three places that left the reader to guess now say it. `docs/concepts.md`
  has a "Which grouping?" table setting `board`, `workspace`, `group`, `section`,
  `tag` and `{{tree}}` against what each is for, whether it is data, a path or a
  rendered view, and whether coverage reads it; the same page says, where
  `component` first appears, that the world calls it a part and the site's Parts
  page is the components page. `docs/standard-library.md` has a "When a thing is
  finished with" table for `retired`, `superseded`, `obsolete`, `eliminated`,
  `rebutted` and `on_hold`: which type's `status` declares each word, what it
  does to coverage, and that `on_hold`, `blocked_by:` and `blocked` are three
  different kinds of stuck — with `eliminated` and `rebutted` recorded as
  `design-debate` preset words that a `hardware@3` project never resolves.
  Vocabulary review P15, P17 and P18; no behaviour changed, nothing to do.

- Docs: a walkthrough of the served preview's task pane for threaded logs —
  opening the **Tasks** pane, ticking rows as a per-tab draft, **Discard**,
  the leave-page prompt, **Save** (one new continuation entry at the thread
  tip, with the predecessor captured in the same operation), and the
  **Keep mine** / **Keep theirs** / **Copy it out** conflict panel — plus
  the read-only cases (built page, `--no-write`, a tip with no `id:` or key).

- Update user-facing documentation for recently landed features:
  - `refdes audit` baseline diff now includes `relabelled N` line (same surrogate key, new display id) with explanation
  - Structured link targets rewritten to `DISPLAY-ID@key` composites; display half refreshes on rename; `--no-write` suppresses expansion
  - `--no-write` global flag: documents all suppressed side effects and explicit write command behavior
  - `refdes keys adopt`: new command section with `--dry-run`, report lines, adoption marker, transactional/idempotent behavior
  - Surrogate keys: user-facing explanation in IDs guide covering identity, link resolution, baselines, seals, board membership, corruption detection
  - Key corruption diagnostics: malformed key, duplicate key, key changed/deleted since baseline, older baseline audit info
  - Content hash versioning (`hash_format`): every stored hash records the format it was computed under, so the hashing rules can change without invalidating all existing hashes. Entries whose recorded hash still matches their current content under the older rules migrate automatically; anything else is left untouched and reported as `uncomparable` by `refdes keys adopt` rather than guessed at
  - Board manifest after adoption: key-keyed storage, stale entries pruned for deleted items
  - Log ordering uses project's `date_format:` for chronological sorting
  - `refdes check` warns when `.refdes/schema.json` is older than config (and "not refreshed" under `--no-write`)
  - Fix `--no-write` help text and clarify `revision`/`release` accept global `--no-write`

- `refdes check` and `refdes build` now warn when an item that was captured
  into `.refdes/history/` (a `follows:` predecessor) has since been edited:
  `LOG-001: edited after captured -- current semantic content differs from
  the snapshot in followed event <id>; captured when LOG-002 followed it`.
  This is a warning, never an error: the exit code and the build are
  unchanged, and the history store is only ever read. A corrected (superseded)
  capture does not warn; edits to an `on_change: log` field do. The
  `items.json` index carries the same fact per captured item as a
  `captured` / `edited_after_captured` pair (absent for uncaptured items).

- The browser editor's New Item form completes the docs' promise
  (`docs/design/browser-editor.md`, "Creating items": type, then
  board/workspace where configured): when the project registers `workspaces:`,
  the form renders a Workspace select next to Board, the chosen key rides
  `GET /api/create/preview` as `?workspace=`, and `POST /api/items/create`
  carries it in `fields.workspace` -- which the create service has accepted
  all along (`serve/edit.py`'s `_creation_fields` and the emitted
  `workspace:` line). `suggest_destination` narrows by workspace the way it
  already narrowed by board (both given: the intersection, with the same
  fallback when nothing sits in it), so the preview and the save agree on the
  destination, and an undeclared value is refused by the overlay gate
  (422), not written. `#/new?workspace=` pre-selects it, mirroring `?board=`.

- **The browser editor can edit an existing item.** `GET /api/item/<ref>` now
  carries an `edit` block — the file revision the view was loaded against, and
  per field whether it is editable, what control to draw (a text input, or a
  select carrying the enum's own choices), and, when it is not editable, the
  reason (`sealed`, `id/key/type are identity`, `not a scalar field`).
  `POST /api/item/<ref>/edit` is the HTTP face of the write service that
  already existed: same token, Host and Origin gating as the other mutating
  routes, same body-size and content-type limits, `who: local`. Applied is 200
  with the file's new revision, so the next save can name it; a stale revision
  is 409 with the current span text and a diff; a refusal is 422 with a reason;
  an edit that would break the build is 422 with the blocking diagnostics. In
  the view, editable scalars get a control and the body a textarea; the draft
  lives in the browser (mirrored to sessionStorage, with a leave-page guard),
  the save button says *unsaved* until it is not, and a conflict offers
  keep-mine, keep-theirs or copy-by-hand — never a merge. Read-only fields say
  why where they sit. Link editing and item creation ship in this same
  release; id/key editing does not. (docs/design/browser-editor.md, part
  3b-ii.)

- The browser editor's formatting bar has a code-fence button (`` ``` ``): with the caret it inserts an empty fenced code block as its own paragraph with the caret inside, and with a selection it wraps the selection in a fence (a longer fence when the selection itself contains a ``` line). There is no keyboard shortcut.

**Browser font settings for the body editor** (`in-prog-logs/editor-format-toolbar-design-20261029.md`, slice 3). The editor now has a font control above the body textarea for choosing the font family, size, and line height used while editing. The preference is per browser in `localStorage` under `refdes.editor.font`, with a JSON shape of `{family, size, lineHeight}`; missing, invalid, and private-storage failures fall back to the defaults instead of throwing. The change is applied to the textarea through CSS custom properties only, so the saved body text, preview, and project settings remain untouched.

**Formatting bar for the browser editor** (slice 1,
`in-prog-logs/editor-format-toolbar-design-20261029.md`). `formatbar.js` adds
the core body-formatting row: bold, italic, strikethrough, code, heading,
bulleted list, numbered list, block quote, link, table, and horizontal rule.
Every mutation goes through one shared textarea path: Case A tries
`execCommand('insertText')` so a normal browser input event commits the draft
and one toolbar insertion stays one native undo step; Case B splices the
textarea value, dispatches exactly one synthetic `input` event, and records the
shared `refdes.live-calc.fallback` session flag so the bar and the live-calc
panel stand down together. In Case B the bar says undo may need more than one
step in that browser. The bar uses real focusable buttons with labels,
prevents focus stealing on mousedown, gates clicks and shortcuts while a save
is in flight, and binds only the checked shortcuts: `Ctrl/Cmd+B`,
`Ctrl/Cmd+I`, `Ctrl/Cmd+K`, and `Alt+Shift+5`.
`insertIntoBody` and `insertSourceLine` now use the same mutator.

**An image picker in the browser editor** (Phase 0 of
`docs/design/editor-image-upload.md`). Open an item, and the body control now
carries a picker: it lists every image under your declared `site.assets:`
directories — the same set the build searches, so a reference the picker offers
is a reference a build resolves — with a thumbnail, the file's name and path,
and its size. Pick one and the line to insert is composed for you, relative to
that item's own source file, with the alt text defaulted to the filename's
stem; the text lands in the draft and reaches disk on the ordinary Save, with
the usual revision check, delta gate, and conflict screen. Nothing is uploaded
and no new write endpoint exists: the picker can only reference images the
project already has, and a filename markdown would percent-encode (one with a
space in it, say) is listed but marked as not referenceable rather than handed
over as text the save would refuse. Thumbnails come from the rendered preview
the server already serves, under the same session cookie as every other preview
page, so there is no new file-read surface.

`GET /api/images?item=<ref>` is the list itself, and a `--no-write` server
answers it like any other read.

**Image upload conflicts against other documents** (Phase 2, "Conflicts" of
`docs/design/editor-image-upload.md`) — the phase that closes the hole Phase 1
shipped open, because an upload is not a local operation: a new file can make
an unrelated document ambiguous, can capture a bare-name reference another item
already resolves, and a replace changes what every referring item shows.

`POST /api/assets` now takes `expected_hash` — the binary `expected_revision`.
The client re-issues with the hash the last response returned and that *is* the
confirmation; the bytes then go down through `serve/edit.py`'s `_atomic_replace`
(temp, fsync, `os.replace`, re-read, compare, restore on disagreement) inside
the same project write lock the create path holds, and the response says
`replaced` rather than `created`. A hash that no longer matches is a 409
carrying the **current** hash, so the client can re-fetch and decide again; a
hash for a file that is gone is a 409 too, never a quiet downgrade to a create;
a malformed hash is a 400, because a value that could never match is a typo
rather than a conflict. There is no diff of two PNGs: the conflict names path,
size, both hashes and who is looking at it.

Two refusals, both computed before the write from what the *build* already
decided, never from a re-derivation of the rule:

- **§9.1 ambiguity** — a write that would put a second file with that leaf on
  the `site.assets:` search path is refused, naming both paths. The condition
  is the build's own: `build._search_image_matches` would return more than one
  candidate afterwards, and more than one is a build error naming every
  candidate, not a tie-break. A destination that is not on the search path —
  which is §4's default — cannot trip it.
- **§9.2 capture** — a write that would silently re-point an existing bare-name
  reference is refused, naming each affected item, its source file, and what
  its image resolves to right now. A src that resolves beside its own source
  file always wins over the search, so nothing would error: the page would just
  show a different picture. The check reads `Project.image_results`, the
  per-item resolution the last build already recorded.

A **replace** additionally discloses §9.3's blast radius: the 409 the author
reads before confirming, and the 200 after, both carry `referenced_by` — every
item whose body currently resolves to the file, with its source file and the
srcs as written. A disclosure, not a refusal: an author who re-shoots a
diagram expects every document using it to change. Refusing a replace of a file
a *sealed* entry references is §10, and is still Phase 3.

`serve/upload.py` now takes the built `Project` rather than a root path, since
the checks are questions about what the build resolves; `serve/api.py` passes
the snapshot's project and maps the new fields (`conflict`, `current_hash`,
`current_size`, `referenced_by`, `refusal`, `details`). Nothing about a client
that does not send `expected_hash` changes.

**Image upload refuses where a seal is involved** (Phase 3, "Seals" of
`docs/design/editor-image-upload.md` §10) — the two refusals that turn §9.3's
*disclose and let the author confirm* into a flat no, because what is protected
is not the author's ownership of a file but a sealed record's immutability.

A seal hashes an entry's fields and its normalized body text, and the body text
of an entry with an image contains `![alt](path)` — the **path**, not the bytes
behind it. So the bytes a sealed entry points at sit outside everything the seal
protects while being the one thing that decides what the sealed page shows. The
build side of that already shipped: `HASH_FORMAT` 5 folds each referenced
image's resolved path and digest into the entry's hash, so a hand edit to the
file moves `content_hash` and the existing modified-since-sealed error fires.
This is the editor side, which ships independently of it.

`POST /api/assets` now refuses in two places, both before a single byte is
written, both inside the project write lock:

- **An upload *for* a sealed entry.** The request already carries the item it is
  for, and that item is now checked with `seal.is_sealed` — the exact predicate
  `apply_edit` applies to a body save under the same lock, so the two refusals
  cannot disagree about which entries are frozen. The body edit that would
  reference the image is itself refused, so any bytes written here could only be
  an orphan on an entry that can never take the reference. An explicit `dest`
  elsewhere does not launder it: the reference still has to reach that entry's
  body. An append-only entry that no build has sealed yet is not frozen and
  takes the upload normally.
- **A replace, or a create, of a file a sealed entry references.** Replacing the
  file behind a sealed entry's image would change what that record displays
  while its hash still verifies — the audit trail says untouched, the page shows
  a different picture. Creating a file at a path a sealed entry's bare `src`
  would capture is the same damage by way of §9.2's relative lookup winning.
  Both refuse, **naming the sealed item**, its source file, and the src as
  written.

No `expected_hash` buys either write back, which is why these are 422 refusals
rather than 409 conflicts: a conflict is a question, and there is no answer here
that lets the write proceed. Re-uploading the **identical** bytes stays the §5
no-op it has always been — nothing about what any sealed page displays changes,
so there is nothing to refuse. A replace with no sealed referrer is unchanged:
still a confirmable 409 with §9.3's `referenced_by` disclosure, whose rows now
also carry a `sealed` flag — the same field the refusal is decided on, computed
the same way, so the disclosure and the refusal cannot disagree about who is
looking at the file. A sealed refusal's `details` carry every referrer, sealed or
not: the message names the entries that are the reason, and the blast radius is
still worth seeing.

`serve/upload.py` gained `_sealed_target_refusal`, `_sealed_replace_refusal`,
`_sealed_capture_refusal` and `_mark_sealed`; `store_asset` takes the item the
upload is for, and `serve/api.py` passes the request's `item` through. Nothing
about a client that never touches a sealed entry changes. §10 also says *delete*:
this endpoint deletes nothing (§11), so that half has no editor surface to
refuse yet, and the rule is written into the module docstring so the next
endpoint that removes a file knows it applies.

**Byte uploads for the browser editor** (Phase 1, "Bytes" of
`docs/design/editor-image-upload.md`). `POST /api/assets?dest=<dir>&name=<file>`
-- or `item=<handle>` to default the destination to that item's own source
directory -- takes the raw bytes as the request body and writes one file: no
multipart, no base64, no metadata outside the query, no directory created,
nothing else touched. Both halves of the destination are validated on their
own (`security.safe_relative_parts` plus real-path containment, `.refdes/`
refused) and never joined as a client-supplied path. The type is read from
the bytes -- PNG, JPEG, GIF, WebP by signature -- and the extension has to
agree with what the sniff found; `.svg` refuses outright, because the only
thing between an uploaded SVG and a same-origin script is the preview's CSP,
and the client's `Content-Type` decides nothing. The §5 collision table is
four rows: absent writes, identical bytes are a no-op that still returns the
path and hash, different bytes refuse naming the existing file's path, size
and hash, and a name differing only in case from an existing file refuses
rather than producing two files no two checkouts agree on. Nothing is ever
silently renamed or suffixed, and the write underneath is `serve/edit.py`'s
`_atomic_create` -- create-must-not-exist -- so a destination that appears
between the check and the write is refused, not clobbered. The size cap
(`MAX_ASSET_BYTES`, 8 MiB) is enforced twice: against `Content-Length` before
a body byte is read, and against the bytes in hand. A successful upload forces
the preview rebuild rather than waiting for the debounced poller, and returns
`from_source` -- the path rewritten relative to the item's source file, which
is the exact spelling the editor inserts into the draft. The endpoint writes
bytes only: no `.md` or `.yaml` is touched, and the reference reaches disk
through the ordinary `set_body` save, so the existing gate is what rejects a
body naming a file that is not there. `serve/upload.py` is the new service;
the route rides the existing token, `Origin`, Host and `--no-write` gate. The
`expected_hash` replace path and the checks against other documents are
Phase 2, the sealed-target refusals Phase 3.

- New internal module `editor_journal.py`: the transaction journal behind
browser-editor saves -- record a save's originals in
`.refdes/editor-transaction/` before touching any live file, remove it on
success, and `recover()` the originals after a crash. The save wiring and
the `refdes recover` command that reads the journal ship in this same
release.

- `serve`: every editor save is now journaled. Before an edit or create
replaces an item file, the save records that file's exact current bytes (and
its absence, for a created file) in `.refdes/editor-transaction/`, and
clears the journal once the save has landed. A process killed between those
two points leaves the journal visible, and the project is then gated: every
project-loading command -- `check`, `build`, `index`, `ls`, `id`, `fetch`,
`audit`, `schema`, `rename`, and `serve` itself -- refuses with exit 2 and a
message naming `refdes recover`, which restores every journaled file to the
bytes recorded before the save touched it (deleting files the save created),
verifies each rolled-back replacement against the manifest's sha256, and
clears the journal. A corrupt manifest is refused with exit 2 and kept as
found, as is a live file matching neither recorded hash or missing from
disk -- recover changes nothing when the live state is one the
transaction does not describe; a journal directory with no manifest at
all recorded no transaction and is cleared with exit 0; `recover` on a
clean project exits 0 and writes nothing, and under
`--no-write` a pending journal is a refusal (there is no read-only
recovery). Journal scope is the item files: the accept pair's
`.refdes/citations.yaml` pin and a create's `.refdes/ids.yaml` reservation
are outside the journal's control-namespace rule, so a kill between the
pair's two writes leaves the pin inert and recovery restores the item half
to its complete old state. A save whose journal cannot be armed is refused
with nothing written -- an unwritable `.refdes/`, a target path the journal
refuses (a Windows device name, a colon, a path that escapes the root
through a symlink), a journal left pending from an earlier kill -- an
unarmed save is the kill-with-no-recovery the journal exists to end. A
reported write failure clears the journal only when the disk says nothing
landed; over a write that landed in part, the journal stands and the
refusal names `refdes recover`.

# serve: the browser editor's refdes buttons

Slice 2 of the editor toolbar design: the formatting bar gains a refdes
group of its own.

- `[[ID]]` opens a picker popover over the textarea: every item in the
  project, sorted by display id, with type-ahead filtering by id and title
  (the same convention as the link picker, now shared in `pickers.js`),
  keyboard activation (arrows/Enter/Escape), an honest notice when the
  fetched page is a prefix of the project, and an honest banner when the
  fetch fails. Picking inserts `[[ID]]` at the caret, or `[[ID|selection]]`
  wrapping the current selection; focus returns to the textarea.
- The skeleton buttons insert the §H-4 snippets: `` `name := 0 | V` ``
  (name selected), a `` ```calc `` block landed after the enclosing fence
  (name selected), `[[fig:]]` and `{{}}` with the caret inside the
  brackets (a selection is wrapped and kept selected). The two calc
  skeletons are the §H-4 placeholders that intentionally fail the gate
  until completed -- a skeleton save is blocked with the gate's own
  message, and the text survives. `[[fig:]]` and `{{}}` insert literal
  text and save cleanly (an empty figure reference warns at build); the
  live-calc panel guides completion of the calc skeletons.
- Image and Source buttons focus the existing panels below the textarea.

All seven buttons are real `<button>`s with aria-labels, share the bar's
isSaving gate and the undo-friendly mutator, and are inert in the read-only
editor (no bar at all).

- Document the browser editor's source-value picker in the Markdown
  authoring guide: its prerequisites (this item's own citations, a calc
  fence, `refdes[pdf]` for PDFs), the CSV row and PDF page flows, the
  empty-unit rule, the one-save body-and-pin write, and what the panel
  refuses and says when it does.

- `refdes fetch` now warns about a large download instead of saying nothing at
  all. A remote citation fetched over 100 MB (`FETCH_SIZE_WARN_BYTES`) prints
  one `WARNING` line naming the citation, the size it turned out to be, and
  where the bytes went — the kept copy's `.refdes/copies/<sha256><ext>` path,
  or that no copy was kept. Nothing is capped and nothing is refused: the pin
  still lands, the summary still says `0 failed`, and the exit code is the one
  a small fetch produces, because a datasheet is allowed to be enormous. Before
  this, `fetch_bytes` was one `urlopen` and one `resp.read()` with no
  `Content-Length` inspection and no bound of any kind, so a 26 MiB
  octet-stream was pinned in 0.49 s and reported like any other pin. The size
  is measured on the bytes actually received rather than the `Content-Length`
  header, because the received length is the length of the pin (what was
  hashed, what `bytes:` records, what a kept copy was written from) and a
  chunked response carries no header at all. There is therefore also no
  pre-download cap: a large body is read into memory before the warning
  appears, and there is no content-type check — what a citation's bytes are is
  the author's decision. `refdes check --refresh` is not covered; it pins
  nothing and keeps no copy. `docs/cli-reference.md` documents the threshold,
  the warning, and the 30-second per-operation socket timeout, which no docs
  page mentioned before.

- `[[ID#field]]` is now a reference: it links to that field's row on the
  target item's page, the way `[[fig:id]]` links to a figure. `[[ID#field|label]]`
  sets the link text; without a label the link reads `ID#field`. It is a link,
  not a substitution — the field's value is never copied into your prose. The
  field must be declared on the target's type: an undeclared one warns, naming
  the item, the field, and the type, and renders in red like any other
  unresolved reference. A field declared but empty on that item links fine: it
  lands on a collapsed empty row in the fields table. A field whose content is
  shown in its own section — `options`, `checks`, a citations field — lands on
  that section.
  A citations field is not addressable this way — a fragment reaches the
  whole `datasheets:` list, not one entry; see `citation-ids.added.md` for
  addressing a single citation. See [cross-references](links.md).

A writable load that freezes a `follows:` edge now also captures the
predecessor's snapshot into `.refdes/history/` as a `followed` event and
announces it on stderr: `captured LOG-A-011: LOG-A-012 now follows it`.
Re-pointing a frozen edge at a different predecessor on a later save adds a
`followed-corrected` event naming the superseded key; the original event is
never deleted or rewritten. Re-running the same load writes nothing new, an
old-branch replay regenerates the identical event path and bytes, and
`--no-write` writes nothing anywhere under `.refdes/history/`. If an event
write fails, the frozen edges roll back to their authored text so no edge
is ever frozen without its event. (Living notes phase H2.)

- A retired id is now findable everywhere an item is: `refdes ls` free text
  matches `former_ids:` under the same substring and case rules as ids,
  titles and `tags:`, so `refdes ls REQ-PWR-001` prints
  `NEED-PWR-001  need  The 3V3 rail shall supply 1.2 A continuous. (formerly REQ-PWR-001)`
  instead of "no items match" — before this, `refdes audit` and the built
  `items.json` were the only places that knew where an old id had gone. A
  retired id that has since been reused by a different item resolves to that
  live item, and the item still recording the old one is named in a note
  under the table (that combination is already a build error).
- The built item page lists the item's own former ids under the title, so a
  reader who followed an old id from a schematic or a commit message lands on
  a page that says what it used to be called.
- Hover preview cards carry a **formerly known as** row for a renamed item, and
  so does the VS Code extension's hover (`GET /api/item/<ref>` returns
  `former_ids`; the hover falls back to the index row when no `refdes serve` is
  running). Matches what a prose mention of a retired id has always rendered.

- **`hardware@3` adds a `group` type (prefix `GRP`)** — a named collection of
  items ("the PCIe interface spec") that never stands in for its members.
  Membership is declared by the *member*, pointing at the group with a new
  `part_of:` link (available to `requirement`, `bound`, `decision`, `test`,
  and `component`); a group never lists its occupants, and `contains` exists
  only as the computed inverse backlink of `part_of`, so a group can never
  silently enlarge its own meaning as its contents grow. The two properties
  this type exists to guarantee are negative ones: a group is
  `coverable: false`, so it never appears in coverage and never acquires a
  coverage stage, and it is deliberately absent from every `satisfies:`
  target list, so nothing may claim it — the asymmetry that keeps a group
  from discharging its members' obligations by being satisfied itself, the
  failure mode this addition was framed against. To gather items under a
  name, author `part_of: [GRP-…]` on each member; a group's contents are
  read through its `contains` backlinks. (A project pinned at
  `v1` or `v2` sees none of this.)

- **`hardware@3`'s `component.status` gains `rejected`, and
  `component.check_severity` becomes status-dependent.** The component enum is
  now `[candidate, selected, rejected, obsolete]` — a part this design
  considered and did not choose is recorded as `rejected`, deliberately not
  `obsolete` (that keeps meaning "the part is no longer usable going forward"),
  and a `rejected` part never satisfies coverage. `component.check_severity`
  ships as a mapping keyed by status —
  `{ candidate: info, selected: error, rejected: info, obsolete: info }` — so a
  rejected part failing a criterion is recorded as the reason it was rejected
  (info, not a build error) while a selected part failing one stays an error.
  Projects that want the old behaviour write `check_severity: error` in their
  overlay. (Projects pinned at
  `v1` or `v2` see none of this.)

- **`sealing: history` — an append-only type backed by captured history
  instead of the build-time lock** (living-notes plan Phase H5). A type-level
  key, `sealing: build | history`. The bundled `hardware@3` `log` declares
  `history`, so a `hardware@3` project's log entries are no longer sealed (a
  project can opt its log back into the lock with `types: log: sealing:
  build` in `refdes-schema.yaml`); `build` stays the default for every other
  type, and `hardware@1`/`hardware@2` are untouched. On a `sealing: history`
  type, a build seals nothing; an edit is never a
  build error (a captured entry gets the `edited after captured` warning; an
  entry never captured gets the `edited while uncaptured` warning while a
  legacy seal record still holds its prior hash, and nothing when no record
  names it);
  a bare `follows:` on an entry a seal file already mentions freezes and is
  captured instead of being refused as "already sealed"; existing seal files
  are read as legacy-seal markers ("recorded hash only; original content was
  not captured"), whose records `build`, `check`, `--reseal` and `revise`
  never change or delete -- though a seal file shared with a type still on
  `sealing: build` is re-serialized whole when that type legitimately writes
  to it, so its bytes (e.g. an old header) can change with the legacy records'
  data intact; deleting an entry one mentions is a
  warning naming the record and the seal file, not an error;
  `build --reseal` says `sealing no longer applies to the '<type>' type;
  nothing was rewritten` and captures nothing. A changed key under a legacy
  seal record stays an error. `audit` marks history-backed rows in "Append-only
  entries edited after sealing" as legacy seals and gains an "Entries edited
  after captured" section. `sealing: history` requires `append_only: true`, and
  a subtype cannot declare it under a parent that keeps the build lock.
  Switching a type to `history` -- including picking up this default for
  `log` -- has one surprising side effect: a retired calc unit
  spelling inside an existing (formerly sealed) entry, which was only a
  warning because the entry could not be fixed without resealing, becomes a
  `retired_unit_spelling` build error -- and `refdes calc-rewrite`,
  which skipped sealed entries, now rewrites it. See `docs/design-log.md` §
  History-backed types.

- `revision`/`release` stamps now record a baseline snapshot event per keyed item in the history store, and each item page gains a history disclosure showing what the history store captured for that item at each stamped baseline — with an explicit "no snapshot was recorded" row for baselines whose snapshot predates (or failed to reach) the store, and no panel at all for projects with nothing to show.

New `refdes history` command group (living notes phase H4):

- `refdes history capture <item>` captures the item's current semantic
  snapshot into `.refdes/history/` as a manual `captured` event and
  announces it (`captured LOG-A-011: manual capture`). It says
  "captured", never "final": the item stays editable and a later edit is
  the same `edited after captured` warning any other capture gives.
  Idempotent — a second run writes nothing and announces nothing. An
  explicit capture carries `occurred_at`; the automatic `follows:`
  capture deliberately does not.
- `refdes history redact <item-or-object> --confirm` removes matching
  history objects and events and writes one auditable `redaction` event
  naming what was removed by digest and event id only — never repeating
  its content — and prints the Git/clones/published-copies warning in its
  own output. Without `--confirm` it refuses (exit 2) and writes nothing.
  Redaction events are never themselves redaction targets; a snapshot
  another event still references survives until the last one goes.
- `refdes history migrate-seals [--capture-current]` reads the legacy
  seal files (`.refdes/log-seal*.yaml`) and writes one `legacy-seal`
  marker event per record — recorded hash only; original content was not
  captured — leaving the seal files untouched. `--capture-current` also
  captures current content, as a clearly dated `migrated-current` event
  (never labelled seal-time text), for sealed items whose live content
  still matches the recorded hash.

All three refuse under `--no-write` through `_refuse_no_write()` rather
than pretending they wrote something.

- An `<img src>` written as a bare filename — `![curve](curve.png)`, no `/` in
  it — that does not resolve beside its own source file is now looked up in the
  directories your `site.assets:` list already declares, `#include <foo.h>`
  style: only those directories, never a walk of the project tree. A `src` that
  resolves relative to its source file still wins exactly as before, so no
  existing document changes; a multi-segment path that fails stays a plain
  does-not-exist error. A bare name found in more than one declared directory
  is a **build error** at the reference site naming every candidate — there is
  no first-match tie-breaker — and a name found nowhere is an error naming the
  directories that were searched. Two same-named files nobody references are
  not an error. See [images and other local
  files](docs/markdown.md#a-bare-filename-found-on-the-search-path).

Image upload in the browser editor (docs/design/editor-image-upload.md §17
Phase 4, "Client"). The image panel gains a drop zone and a file input: drop
or pick a PNG/JPEG/GIF/WebP and the author sees the exact bytes as a
browser-built `data:` preview -- the editor CSP already allows it -- before
anything is sent. Pressing Upload posts the raw bytes to `POST /api/assets`
through a new `postRaw` in api.js (metadata in the query, the launch token
still api.js's alone; no multipart, no base64, §11), and on success the
server's `from_source` spelling is inserted into the body draft as
`![stem](from_source)` -- default alt text from the filename stem, §7 -- to
reach disk through the ordinary Save, the ordinary revision check, and the
ordinary delta gate. A 409 conflict opens the editor's own conflict-box
convention in binary form: no diff of two binaries, but the facts to compare
-- path, current size and hash versus the picked file -- plus the §9.3 list
of items a replace would change, and two actions: Replace (re-issue with the
returned hash as `expected_hash`, which §15.7 makes the confirmation) or
Cancel. A refusal -- including §10's sealed refusals -- is shown as a hard
stop with the server's reason and never a confirmable replace, because no
`expected_hash` unlocks a seal.

- Imported `items.json` artifacts now carry surrogate keys, so cross-project links freeze to `DISPLAY-ID@key`, survive upstream display-ID renames, and refresh their readable labels.

- **A ` ```yaml ` fence in an item's body that declares one of its own type's
  fields is now a warning.** Writing `checks:` as a fenced yaml block in the
  body — the shape `docs/checks.md` used to show beside the ` ```calc ` fence —
  renders as literal text and the check silently never runs; `refdes check`
  reported 0 errors. The build now warns at the fence, names the inert key,
  and says to move it into the front matter. A yaml fence of example code with
  no such key stays silent.

- The browser editor's live-calc panel now computes spans from the unsaved
  draft, not just from the saved item. Typing in a form field input re-runs
  the panel on the same debounce the body keystrokes use: a span in the
  edited item that names one of its own fields (`DEC-001.$limit`) evaluates
  against the drafted value, so a row moves `ok` -> `stale` (or out of an
  error) as you type, and a `Fill` then lands the computed text — with
  nothing written to disk until you save. References from the edited item to
  *other* items' fields keep reading the saved items, so the preview's
  dependency surface matches the build's: the same input state, saved into
  the project, produces `refdes check`'s verdicts label-for-label. The
  `fields` bag on the `/calc` route, previously validated and carried, is
  consumed; its values must be scalars (collections and `null` are a 400,
  the same rule the save route applies).

- **Inline calc spans inside an HTML comment are inert, and an unclosed
  `<!--` is a warning.** A commented-out paragraph is a deliberate act of
  disabling, not a live calc, yet a calc span written inside it was scanned
  like prose: a stale stored result in a comment warned, and an expression
  that cannot evaluate errored, on text the author had written off (finding
  R12-F1 of the run-12 release-gate simulation):

  ```markdown
  The divider is settled: <!-- `Vout := 1 V * 2 = 99 V` --> done.
  ```

  `refdes check` and `build` now skip spans inside `<!-- … -->` comments the
  way they skip fenced code, across lines. An opener that is never closed
  protects nothing — the rest of the body renders as a comment — so it warns
  once at its line and treats the rest of the body as comment text, mirroring
  the unclosed-fence warning. A `<!--` inside a code span, and a `-->` with
  no opener, stay literal; a fence marker inside a comment is comment text
  and a comment opener inside a fence is fence content, each judged by
  whichever scanner is outside.

- `release_gate:` gained `inline_calc_results` (default
  `{release: true, revision: false}`): a stale inline-calc stored result in
  an editable item — the build's `inline calc Vout: stored result says X,
  now computes Y` warning — now fails `refdes release`, naming the item's
  display id (for an id-less continuation, its surrogate key when one has been
  minted, otherwise the warning's file and line), the span, and
  the warning's reported source line (the span's line in Markdown, falling
  back to the item's entry line for a list-file `body:` key). A build seal,
  or an unedited capture whose
  live content still matches its snapshot, is exempt and keeps its warning:
  the gate guards editable prose, never frozen text. The capture exemption
  follows the captured text, not upstream values that move later. Editing an
  item after capture restores editable text, so a stale span there is not
  exempt. With an editable, unsealed stale span in play, an unreadable history
  store fails the release gate closed and names the store.
  Missing results and calc errors
  already failed the ordinary build floor, and `refdes revision` is
  unaffected. Turn it off per project with
  `release_gate: { inline_calc_results: { release: false } }`.

- A single-backtick code span of the form `` `name := expression | unit = result` ``
  in an item body is now an **inline calc**: `check` and `build` evaluate the
  expression with the ordinary calc grammar and verify the stored result.
  A stored result outside half of its last written place (trailing zeros and
  exponents included) is the warning
  `inline calc <name>: stored result says X, now computes Y`; a missing
  result, an unparseable span, an expression failure, and an incompatible
  stored unit are errors at the span's line. Nothing rewrites the source.
  Inline names share the item's calc scope and source order with fences, and
  `{{name}}` renders them; spans without `:=` are ordinary code, and a
  double-backtick span is never triggered. Calc fences that read cross-item
  values or `source()` keys *only* through inline spans are not yet seen by
  the build's evaluation order or by `refdes fetch` — keep such reads in a
  fence for now. See `docs/math.md`, "Inline calc".

- `refdes check` now rejects surrogate keys changed or removed from an item still carrying the same display id as the most recent revision or release baseline; `refdes audit` reports vanished keys referenced only by older baselines as informational history.

- **`refdes check` now rejects corrupt surrogate-key identity at its source:**
  keys must be exactly 11 lowercase Crockford-base32 characters with the
  correct check character; duplicate keys name both claiming items and source
  locations; and a composite link whose well-formed key no item declares is an
  error even when its readable label still matches a live item. Malformed link
  keys are reported as corruption with instructions to restore them from git,
  not misreported as deleted targets.

- Refresh stale display labels in `DISPLAY-ID@key` structured links after an item rename, while preserving the key and refusing ambiguous rewrites when the old label names another live item.

- Add `refdes keys adopt [--dry-run]` to transactionally mint surrogate keys, expand structured links, and re-key every baseline and nonempty seal file, with explicit uncomparable-entry reporting and byte-for-byte rollback on failure. A committed, self-describing `.refdes/keys-adopted.yaml` marker makes subsequent baselines and seals use immutable surrogate identity.

- **Live inline calc in the browser editor.** The body editor
  recalculates inline calc spans while you type: the draft goes to the
  server on a short debounce (`POST /api/item/<ref>/calc`, evaluated in
  Python — the browser never learns the grammar) and a panel under the
  textarea lists each `:=` span as ok, stale, or error with its computed
  value, carrying the same message `refdes check` reports. Stale rows
  carry a Fill button; with the panel's "update results while I type"
  checkbox on — on by default, saved per browser under
  `refdes.live-calc.autofill` — stale result slots fill themselves as you
  pause, each fill one Ctrl+Z away and landing in the draft only. Where a
  browser's native undo cannot carry the edit, the panel says so,
  auto-fill stands down for the session, and Fill keeps working. The
  panel writes no text you did not ask for and touches no file:
  `check` and `build` remain the verdict.

- **`tasks:` on the `log` type (living notes H6), and a new field type to
  declare it with.** A log entry may carry the thread's task list as
  `tasks:` rows — each a mapping with a stable `id`, the task's `text`, and
  its `state` of `open`, `done` or `dropped`. Task ids must be unique within
  a list and an unknown state is a build error naming the row and, when a
  known word was close, saying so. The list lives at the thread, not the
  entry: `chains.fold_tasks()` folds it under the living-notes §5 rules —
  the nearest own declaration wins (inherited `defaults:` do not declare),
  an omitted `tasks:` preserves the prior list, an explicit `tasks: []`
  clears it, a declared list replaces it whole, differing equally-near
  declarations are reported as ambiguous instead of one being picked, and an
  unmerged fork resolves to one labelled list per tip — never a union. The
  field is declared `on_change: log`, which is what makes a task *tick* a
  log event rather than a content change: it moves the semantic/history
  digest while leaving `content_hash`, seals, and baseline diffs untouched,
  so ticking a task never marks downstream items suspect. The two read
  commands (`refdes thread`, `refdes work`), the index projection, and the
  release-gate rules are later phases.

- `refdes ls --keys` adds a surrogate-key column (each item's key exactly as
  `refdes index` reports it, blank for an item whose key has not been
  minted), and `refdes thread <ref> --keys` prints the header's labels in
  composite `ID@key` form; under `refdes thread --json` every entry now
  carries its `key` (`null` when there is none). The key half of a composite
  `ID@key` pin — what a merge of items files needs — is no longer reachable
  only by scraping the index JSON. Plain `ls` bytes and the plain thread
  view are unchanged: the columns are opt-in.

- `refdes ls` shows a **workspace column** on a project that declares
  `workspaces:`, one level above the board column — so in a multi-workspace
  project the unfiltered listing says which workspace each item is in, and the
  existence of `--workspace` is discoverable from the listing that flag
  filters. Before, the only way to see an item's workspace was to filter for
  it, and a three-workspace project's plain `ls` gave no hint that three
  existed. The column reads the same resolved `item.workspace` the flag
  filters on; an item in no workspace (e.g. sitting directly in `items/`,
  outside every workspace folder) is shown as blank padding rather than a
  placeholder, because no `--workspace` value selects it either — and a
  filtered listing whose rows all lack a workspace drops the column, the same
  way a listing with no boards drops the board column. A project with no
  `workspaces:` registry has no workspace for any item, so it gets no column
  and byte-identical output, keeping the `workspaces:` feature opt-in end to
  end. `refdes index` is unchanged: it has exported a per-item `workspace`,
  and the registry itself, all along. (user-sim release gate run 3, finding N5)

- `refdes ls` takes `--workspace NAME`, the listing counterpart of the
  `--workspace` filter `check` already had: in a project with `workspaces:`
  declared, "what's in product-a?" is the first question a workspace invites and
  `ls` could narrow by board, type, source file and tag but not by workspace —
  leaving `index --compact` (which has exported a `workspace` per item, and the
  registry itself, all along) or a `--file items/product-a/…` path guess as the
  only ways to ask it. It filters exactly as `--board` does: an exact match on
  the item's resolved workspace, combined as a plain AND with every other `ls`
  filter, and an unknown name answered with "no items match" rather than
  `check`'s registry error. On a project with no `workspaces:` registry no item
  has a workspace, so the flag matches nothing there; every other `ls` output is
  unchanged. (user-sim release gate run 2, finding F1)

- Math docs: the offset-unit rule is now stated where the units are.
  `degC` is an offset unit, so a per-watt temperature written `42 K/W`
  cannot be multiplied by a power inside a `degC` expression (the
  message is the units library's own `Ambiguous operation with offset
  unit`); write the temperature rise in a `delta_` unit
  (`42 delta_degC/W`). Verified against `refdes check`.

- Document naming calc blocks (docs/design/named-calc-blocks.md Phase 5): the
  `id="..."` fence attribute in the math reference (opt-in, lowercase 1-40
  character name, a label on the rendering - not a scope, a key, or a value
  qualifier), the now-validated calc fence info string in the markdown
  reference, and the fence errors plus the `#calc:` fragment warning in
  troubleshooting.

- Document named calc blocks for authors:
  - `[[ID#calc:name]]` fragment links in links.md: point at a named calc
    block's table, link-only (never inlines), the required `calc:` prefix,
    and the warning-on-miss posture
  - The `{{calcblock item=... block=...}}` page directive in blocks.md:
    renders one named block's rows (never evaluates), local items only,
    strict failure modes, and the no-`all=` no-wildcard rule

- Calc blocks can be named: ```` ```calc id="losses" ````. A named block's
  rendered table gains an anchor (`id="calc-losses"`) and a caption carrying
  the name, so an item with two calculations can finally say which is which
  (docs/design/named-calc-blocks.md Phase 1). Naming is opt-in: an unnamed
  block renders byte-for-byte as before, `env` and value-name rules are
  unchanged (a name is a label on the rendering, not a scope), and block
  names are unique per item — a duplicate is a build error naming both lines
  and the rename fix. The fence info string is now validated: text after
    ```` ```calc ```` that is not `id="..."` (a bare word, an unquoted value,
  `name=`, a name outside `[a-z][a-z0-9_-]*`) is a build error at the fence
  line naming the fix, where before it was silently ignored. A dotted
  cross-item reference with a block half spliced in
  (`DEC-PWR-001.losses.P_diss`) is an error naming the working form
  `DEC-PWR-001.P_diss`.

The browser editor's refdes row gained a `Navi` button. With no
selection it inserts a keyless Navi marker `<!--navi: text-->` with
`text` selected, so typing replaces it; with a selection it wraps it
(`<!--navi: your text-->`) and leaves the text selected. A selection
containing `--` or a newline is left untouched: a Navi is a one-line
HTML comment and `--` inside one is not safe. The marker is keyless on
purpose -- the next writable command mints its key, as always.

- The browser editor's Navis panel gained **Archive** and **Restore**
  actions. Keyed active rows archive from the top list; archived keyed
  rows restore from Show-all. A 200 refreshes the panel in place and
  preserves any unsaved editor draft, while a failure re-enables the
  clicked button and shows the server's error. On a `--no-write` server,
  the first refusal locks every action for the session and keeps the
  refusal visible. Orphaned archived rows and keyless rows stay disabled
  or button-free, matching the published preview panel (slice N5d-2).

- The browser editor's Navis panel gained a **Mint keys (N)** button.
  When the panel has any unkeyed rows, the pill sits at the top; it
  writes a key into every unkeyed marker in your item files
  (`POST /api/navis/mint`), refreshes the panel in place (no reload), and
  reports what it minted and any marker it refused to key. The mint edits
  item files, so an open unsaved draft meets the conflict screen at Save
  rather than being overwritten. A keyless row names the reason in its
  key slot, and a `--no-write` server disables the mint along with the
  other actions. (slice M3)

- **The Navis panel in the browser editor.** The editor at `/edit/`
  gained a read-only Navis panel: a fixed `Navis (n)` toggle at the
  top-right opens the active Navis (6-character key, the source item's
  id as a link that navigates the editor to that item, the marker text)
  and a Show-all disclosure listing the archived ones, tagged
  `[archived]` by their snapshot text with the `marker text has changed
  since archived` note and the `marker not found` label, shaped like the
  published site's panel. It reads the served `GET /api/navis` rows —
  no client-side project facts — refetches when the editor's own
  rebuild signal fires and on every open, keeps the last good rows
  through a failed fetch, and Escape closes it. The panel offers no
  archive/restore actions; those stay `refdes navis` CLI commands.
  See `docs/browser-editor.md`.

- The Navis view in VS Code gained a Refresh command, a Mint keys row, a
  read-only indicator that survives refreshes, and Open in editor.

- On pages served by `refdes serve`, the Navis panel is now interactive:
  each active row gains an **Archive** button and each archived row's
  **Restore** button is enabled, acting through the editor API and
  reloading the page on success (slice N5c of the Navis panel design,
  `in-prog-logs/navis-design-20261025.md` §11). The published site's
  read-only panel is unchanged; the new `navis-preview.js` module loads
  only in the served preview, beside the existing reload probe. A
  `--no-write` server shows its refusal in the panel, an archived Navi
  whose marker was hand-deleted keeps its restore disabled with the
  hand-restore hint, and rows are mapped to the API positionally, so a
  stale page aborts silently and lets the existing poll reload it.

- On pages served by `refdes serve`, a Navis panel with N keyless rows now
  grows a **`Mint keys (N)`** button above the list: one click posts `{}`
  to `POST /api/navis/mint`, the server mints every keyless live marker it
  can (item files change only by the key splices), rebuilds, and the page
  reloads onto the keyed list; the reloaded page opens with a status line
  (`Minted K key(s).`, the refusal sentence for markers in bodies refdes
  will not mint into, or `Nothing to mint.`). Keyless rows keep no Archive
  button and carry the hint "No key yet -- use Mint keys"; a failed mint
  shows the server's message and re-arms the button; a `--no-write`
  refusal locks every panel action, Mint included. The published site's
  read-only panel is unchanged (slice M2 of the mint offer, following the
  M1 route, `changelog.d/serve-navis-mint.added.md`).

- **The Navis panel on the published site.** A project with Navis gets
  a fixed, read-only panel on every page of `refdes build` output: the
  active Navis (6-character key, link to the source item, text) behind
  a `Navis (n)` pill, and a Show-all disclosure that adds the archived
  ones marked `[archived]` — by their snapshot text, with a
  `marker text has changed since archived` note when the live marker
  text has moved on, and a `marker not found` label when the marker was
  hand-deleted. Restore is shown disabled with the
  `refdes navis restore <key>` command that does act (the published
  site is read-only). Like the task pane's pair, the panel's stylesheet
  and `<link>` ship only for projects that have Navis — a Navi-free
  project publishes byte-identical output — and the panel is a plain
  `<details>`: no JavaScript, no fetch, hidden in print.
  See `docs/output.md`.

# Navis slice 1: grammar, body scan, model, read-only CLI

A Navi is one flying note: a hand-authored single-line
`<!--navi: text-->` comment in an item body. Slice 1 of the design
(in-prog-logs/navis-design-20261025.md) lands the closed grammar, the body
scan into `Item.navis`, malformed-marker warning diagnostics, the top-level
`navis` key of the `index` payload (absent-key convention), and the
read-only `refdes navis ls|all|show` CLI. Keys are minted, archived, and
surfaced in site panels by the slices that land after this one, in this same
release; nothing here writes a key.

Markers are consumed from published item HTML (their bytes never appear in
the rendered page), and inert occurrences — inside fenced code, indented
code, inline code spans, and open HTML comments — are left exactly as
written. The scan mutates no `Item.body` and enters no hash, seal, or
history input: `refdes check`, `refdes index`, and `refdes build` are
byte-identical against the previous release on projects with no Navis, and
on a project with Navis the only deltas are the marker consumption, the
`navis` payload key, and the malformed-marker warnings.

# Navis slice 2: key minting on the writable load

A keyless `<!--navi: text-->` marker gets its 11-character key the same
way an item gets its surrogate key: on the next writable command, at the
marker's exact position in the author's own file, announced on stderr and
counted in the load's write notice. `--no-write` mints nothing, a project
with no markers is byte-identical to before (verified by differential
build), a second writable run writes no bytes, and duplicate marker texts
get distinct keys. A declared key is never rewritten and never repaired:
one that fails key validation is reported as corrupt input (the
`keys.malformed_key_message` posture for item keys, now also for marker
keys), and minting mints around it.
Minting is exact-provenance or nothing: a marker whose bytes cannot be
located losslessly in the item's own source file (a list file's `body:`
scalar; a file that changed under the parse) refuses the mint with a
warning carrying the `NAVI_MINT_REFUSED` diagnostic code — the same
machine-readable tag every other diagnostic exposes (on the diagnostic,
surfaced as the `code` field of the serve API's `diagnostics`, not
printed in the warning line) — and leaves every byte untouched. Keys are
a fresh namespace, minted unique against the project's declared marker
keys.

`refdes navis ls` now shows each key's 6-character prefix; `show` accepts
a 6-to-10-character key prefix as a selector (unique match; an ambiguous
one names its candidates, exit 2).

The cost is the design's disclosed one (§7.2): minting edits the body, so
an `invalidate` body's content hash changes with the minted key (an
`ignore` body's does not), and a sealed `append-only` entry answers the
writable build with the documented "modified since it was sealed — run
`refdes build --reseal`" error.

# Navis slice 3: the archive store, `refdes navis archive` / `restore`

Removing a Navi is archival. `refdes navis archive <selector>` writes the
Navi's record -- gzip YAML with the format version, the navi and item keys,
the source and text snapshot, and `archived_at` -- to
`.refdes/navis/<navi-key>.yaml.gz`, and the Navi leaves the active list;
`refdes navis restore <selector>` removes the record and the marker is
active again showing its **current** text. The two verbs write *only*
under `.refdes/navis/`: the marker stays in the body, and no item byte,
hash, seal, or history content changes (verified by differential build,
and by a test that freezes the item hashes and seals around an archive and
a restore). `--no-write` refuses both verbs, and both refuse while an
editor transaction is in flight; each store write takes the project's own
write lock and lands atomically, so concurrent archivers never corrupt the
store and an interrupted write leaves the previous state intact.

`ls` lists the active Navis; `all` is the Show-all -- active first, then
the archived rows labelled; `show` on an archived Navi prints the record's
snapshot beside the live text, with a `marker text has changed since
archived` note when the two differ (the snapshot is the archive; nothing
re-snapshots). The selector is shared by all verbs: the full key, a
6-to-10-character key prefix, or the Show-all ordinal. A record the tool
cannot read -- not gzip, not YAML, a foreign `archive_format`, a key that
is not its own file's name -- is a `navis.archive_corrupt` warning naming
the file: skipped, not deleted, the rest of the store loads. A record with
no live marker is `navis.archived_orphan`; restore refuses it (writing a
marker back would edit a body), exit 1.

The published site keeps its read-only posture: it carries the projection
(archived rows included) in the `index` payload; the site panel that lists
archived Navis with restore disabled is the next slice.

- **New docs page: the Navis guide.** `docs/navis.md` is the first
  user-facing page for Navis (flying notes): what a Navi is (a one-line
  `<!--navi: …-->` marker, keyless at first, its key minted by the next
  writable command, inert where the renderer treats text as literal), the
  `refdes navis ls|all|show|archive|restore` verbs and the three selector
  forms (full key, unique key prefix, `all` ordinal), the exit codes, and
  the archive states — the byte-identical item after archiving, the frozen
  snapshot and its "marker text has changed" note after an edit, and the
  orphan whose deleted marker makes `restore` refuse. It also covers the
  read-only top-right site panel and the `serve` API
  (`GET /api/navis`, `POST /api/navis/archive|restore`) with its
  status/`kind` table. Every command, response, and byte-identity hash was
  captured from real runs on a throwaway project. Nav, markdown, and
  CLI-reference cross-links added.

- The VS Code extension gained the pure decision logic for the Navis
  archive/restore/mint write actions (`navisActions.js`: the result mapping
  for every answer the write routes give, the rows' disabled states with the
  shipped panels' keyless/orphan wordings, and the session write-lock a
  `--no-write` refusal flips). The commands and menus that wire them ship in
  this same release.

- The VS Code Navis view can now archive, restore and mint keys from its
  context menu and view title: Archive shows on keyed active rows, Restore
  on archived rows that have a key, Mint on keyless rows and as a
  view-title button (and
  Mint keys stays in the command palette, asking one modal confirmation
  first — it writes marker bytes into item files). A server started with
  `--no-write` locks the write actions for the rest of the session, exactly
  as the browser panels do; a new server clears the lock.

- The VS Code extension's **Refdes Navis** view is complete: Archive and
  Restore on the row menu (no body bytes — an archive is one gzip record
  under `.refdes/navis/`), project-wide **Mint keys** behind one
  confirmation (clean editors of the keyed files reload; dirty buffers get
  the editor's own prompt), a **Refresh Navis** command, a `Mint keys (N)`
  row above the list, an inline **Open Navi in editor** deep link, and a
  read-only indicator that survives index refreshes.
- A `refdes --no-write serve` lists Navis and locks the write actions for
  the rest of the session, exactly as the browser panels do. The extension's
  version goes to 0.2.0 for this feature set.

- The VS Code extension's HTTP client can now send authenticated JSON POSTs
  to `refdes serve` (`ServeClient.post()` plus the Archive/Restore/Mint
  route wrappers), with the headers the server enforces. The Navis commands
  and menus that use them ship in this same release.

- The VS Code extension now lists the project's Navis as a read-only
  **Refdes Navis** tree in the Explorer: active rows labelled `key6 · text`
  (the full text in the tooltip), archived rows behind a "Show all" group,
  a keyless row labelled with the Mint hint, and the active count in the
  view badge. Clicking a row opens the marker's file at its line. The rows
  are read from `GET /api/navis` on the window's `refdes serve`, which the
  view boots lazily when you expand it; the list refreshes on save, on
  **Refdes: Refresh index**, and on every snapshot-serial move. The view is
  a list only for now — Archive, Restore and Mint commands come next.

- `navis` key minting (#390, slice 2b): a keyless `<!--navi: …-->` marker
  in a YAML list file's `body:` scalar now gets its key minted, where the
  marker's bytes are exact file bytes — literal block scalars (`body: |`,
  any chomping/indent indicator) and single-line quoted scalars
  (`body: "..."` / `body: '...'`, escapes preserved). The mint splices the
  key into the raw file at the marker's position, re-parses the result,
  and refuses the whole file if the re-parse moves anything. Shapes where
  a marker's bytes are not file bytes — folded (`>`), plain, multi-line
  quoted, flow style, a `body:` supplied by a merge key (`<<:`) or
  `defaults:`, an alias-shared body — keep the previous posture: warning,
  bytes untouched, marker lists keyless. A legacy body field a standard
  renamed into `body:` (`text:` on a requirement/bound, `method:` on a
  test) is the item's body and mints the same. The re-parse gate compares
  only entries carrying their own `body:` key, so a `defaults:`-bodied
  sibling never blocks a mint elsewhere in the file.

- Two new release-gate rules, both off by default (living-notes plan
  §H8): `open_tasks` blocks a release while any thread tip carries an
  open author task — it reads the same task fold `refdes thread`
  reads, so a forked thread counts every open tip, a fold that
  refused between differing equal-distance lists blocks too as a
  conflicting list, and derived worklist rows (an uncovered
  requirement, a failing check) are never counted as tasks because
  each is already its own rule. `captured_edits` blocks a release
  while any item's current content differs from its captured
  snapshot — the same fact the "edited after captured" warning
  prints, read from the history store, never recomputed. Both are
  declared like every other rule: entries in the `release_gate:`
  defaults of `{release: false, revision: false}`, enable-able per
  project through the existing overlay, with the same unknown-name
  rejection. A default project's stamped baseline gains exactly two
  `skipped` lines in its `gate:` block; nothing else about stamping
  changes. (docs/lifecycle.md)

- The editor's PDF source picker can now accept a confirmed value from a cited
  local PDF, saving its calc line and lockfile pin together. It records the
  confirmed row's full quote, page and numeric-token index; client-supplied
  numbers and quotes are ignored. `refdes fetch --update` re-locates the row
  across pages by exact, case-sensitive non-numeric text, reports value drift,
  and preserves the old pin if the row is missing, ambiguous or cannot be read
  completely. Changed PDF bytes still require terminal re-pinning. Kept remote
  PDFs remain browsable; `source()` still requires a repo-local file.

- The editor's source-value picker now browses cited PDFs as positioned text,
  lists every numeric candidate with a labelled column-header guess, and
  reviews the highlighted row and quote through the same confirmation panel
  as CSV values. Units start empty and unreadable pages report their reason.
  PDF picks can be reviewed and previewed; saving them awaits Slice P-C.

- The editor's source picker can now browse a cited PDF. A cited `.pdf`
  appears in the item's source list with `reader: "pdf"` and the page its own
  citation names — `page:`, or the page `refdes fetch` resolved for a `section:`
  and only while that page still belongs to the bytes the lockfile pins — and
  `GET /api/item/<ref>/sources/page?path=&page=` returns one page as positioned
  text: every extracted text run with its coordinates, the rows those runs group
  into, and every number in them as a candidate with the value `fetch` would pin
  for it, its index in the row, and its column-header *guess* (`MIN`/`TYP`/
  `MAX`) labelled as a guess and recorded nowhere. Every number in a row is
  offered and none is chosen, a min/typ/max row included; a page with no
  extractable text, one with no numbers, and one too dense to read all say so
  visibly and offer nothing. Candidates are the reader's own ASCII decimal
  grammar and no other, so the picker cannot offer a value `refdes fetch` would
  refuse. A remote datasheet browses only when the fetch kept its bytes, read
  and checked against its pinned sha256; a hash-only URL citation is refused
  with the fix, because the editor fetches nothing over the network. Reads are
  bounded by named caps (32 MiB per PDF, 200 candidates per page, 1000 text
  runs per page) enforced where the file is read, and no PDF byte and no
  absolute server path ever leaves the process. Read-only in this slice:
  picking and accepting a datasheet value ship in the same release. Uses the
  existing optional `refdes[pdf]` extra — no new dependency.

- Add a Performance page (docs/performance.md) with fresh measurements of
  `refdes check`, `build`, `ls`, and the `refdes serve` post-save rebuild at
  0/20/25/100/400/1500 items, and answer the browser-editor design's open
  question about the 1.06-second rebuild figure (that project now rebuilds in
  0.23 s; ~1500 items is where a full rebuild stops being acceptable).

- The picker's XLSX listing endpoint, `GET /api/item/<ref>/sources/entries`,
  is documented: docs/markdown.md ("Picking a source value in the browser
  editor") now names the four panel reads with their query parameters and
  shows a real response, fetched from a running `refdes serve`. The endpoint
  itself was already reported in its own landing fragment; an author
  following docs/output.md or docs/cli-reference.md had no page to find it on.

- CI now gates PR size: a PR adding more than 350 lines under `src/` fails
  the `pr-size` check; split it into slices or add the `size-exempt` label
  to waive. Tests, docs, and tooling don't count; PRs below 400 are
  grandfathered. See `tools/pr_size.py`.

- **`doc:` is a recognised definition key in the schema** — a type, a field, a
  field-set entry, or a link type may now carry its own prose definition next to
  its declaration, in the bundled standard or in a project's
  `refdes-schema.yaml`: `doc: A statement of the heat a board is allowed to
  produce.` The value must be a non-empty string; a number, a list, a mapping or
  a bare `doc:` is a configuration error naming the block path, and a misspelled
  `docs:` is the unknown-key error every other config key already gets. A
  declared definition reaches the editor through the exports that already exist
  — `.refdes/schema.json` carries it as the JSON Schema `description`, so
  vscode-yaml shows it on hover and in completion, and `items.json`'s `types`
  payload carries it as `doc` on the type and on each field. Nothing is required:
  a project that declares no `doc:` keys gets byte-identical `schema.json`,
  `items.json` and site output to the ones it got before the key existed. This
  is the first chunk of the generated vocabulary reference (design finding 38) —
  the key only; the definitions for every `hardware@3` term, the completeness
  lint, and the generated SVG diagram are the chunks after it.

- `refdes check` and `refdes build` now say when the project opted an
  append-only type back into build sealing. Three lines in
  `refdes-schema.yaml` — `types: { log: { sealing: build } }` — put the
  build-time hash lock back on the `hardware@3` `log`, which ships as
  `sealing: history` (`base.yaml:298`): with the overlay an edit to an entry is
  a build error again instead of the `edited after captured` warning. Nothing
  reported that the overlay resolved (run-5 F3, friction (low)) — "The only way
  to confirm it took effect is to edit an entry and see whether the build
  fails" — and a project whose author meant to add the overlay and forgot looks
  identical to one that chose history-backed sealing on purpose. Both commands
  now print one line:

  `note: refdes-schema.yaml opts the 'log' type back into build sealing -- an
  edit to a sealed entry is a build error again, not the history-backed 'edited
  after captured' warning`

  A note on stderr, not a diagnostic: it carries no severity, joins no
  `N errors, M warnings` count, and changes no exit code. It names the type and
  the file, because the two questions an author has are "did it take effect" and
  "is this here on purpose, or did someone forget it".

  It prints once, not on every run (run-6a F10): the first run after the opt-in
  appears, and again when the set of opted-in types changes (removing the
  overlay is recorded, so re-adding it prints again) — the same posture as the
  `.refdes/schema.json ... refreshed` note, with the announced set recorded in
  `.refdes/sealing-optin.json`, gitignored per-checkout state: `refdes init`
  adds it to a new project's `.gitignore` beside the `.refdes/schema.json`
  entry. A `--no-write` (or `build --dry-run`) run is silent — it cannot record
  the announcement, so it could only repeat it on every run — and consumes
  nothing, so the next writable run still prints it once; a read-only workflow
  that wants the confirmation passes `-v`, and a refused record write is
  likewise silent: the note just prints again next run.

  It is printed only for a type the standard had actually moved off `build`.
  `build` is the engine default, so a project declaring it for a type of its own
  — or for a subtype, which never inherits `sealing:` — has changed nothing and
  hears nothing, and neither does a project with no overlay at all, which is
  most of them. `docs/design-log.md` quotes the line where it documents the
  overlay; `tests/test_sealing_optin_note.py` pins the note, the two things it
  names, the silence without the overlay, and the unchanged summary and exit
  codes.

- `refdes serve` gained the editor's read side: `GET /api/items` answers a filtered item list from the *built* project — type, board, workspace, tag, source file, coverage stage, check state, blocked state, link relationships (`links_to`, `linked_from`, and the empty-required-verb query `missing_verb`), and free text over title and tags, all combinable, each facet value counted (cross-filtered), the whole filter held in the URL query — and `GET /api/item/<ref>` returns one item's fields, body, links in both directions, coverage, checks, diagnostics, and seal state. A bad filter value is a 400, never a silently-empty list. The `/edit/` shell is now the editor's front door: a filter sidebar, the item list, and a read-only item view with the rendered preview alongside. Editing lands in the next slice; these routes are read-only and, like every other `serve` read, leave `items/` and `.refdes/` byte-identical.

- `refdes serve` now answers `POST /api/navis/mint` with a JSON object body (`{}`; the mint is project-wide, extra keys are ignored): every keyless live marker gets a minted key, and the response reports each minted marker (`minted`: `key`, `key6`, `item`, `file`) and the markers this call refused (`still_keyless`). Refusals are JSON: 403 on a `--no-write` server, 400 on a body that is not a JSON object, 500 on a write failure. A successful mint rebuilds the preview before the response lands.

`refdes serve` answers `GET /api/navis` (HEAD too, behind the same launch
token as every other `/api/` call) with the project's Navis: `navis` rows
in `refdes navis all` order -- active first, then archived -- each row the
published-site panel's shape plus the full `key` (`""` for a keyless
marker), and `counts` with the active/archived tallies. The archive store
is merged at request time, so an archive made on disk is visible on the
next GET. The GET writes nothing and answers on a `--no-write` server; a
Navi-free project answers 200 with empty rows and zero counts; any other
method is a 405.

- `refdes serve` now answers `POST /api/navis/archive` and `POST /api/navis/restore` with a `{"navi": <selector>}` body (full key, unique key prefix, or `refdes navis all` ordinal). Success is `200 {"kind": "ok", "verb", "key", "changed"}`; re-archiving reports `changed: false`. Refusals are JSON: 403 on a `--no-write` server, 404 for a selector naming nothing, 409 `ambiguous` (naming the candidates) or `conflict` (keyless, not archived, orphaned record, pending journal), 500 on a store failure, 400 on a malformed body. A successful write rebuilds the preview before the response lands, so the Navis panel is current on the next page load.

- **`refdes serve` takes `--port PORT`.** It binds that exact `127.0.0.1` port
  instead of the ephemeral one the OS used to choose — still loopback only,
  still no host argument and no remote mode, and every `Host`/`Origin`/cookie
  check follows the port actually bound. A port something else holds is a
  refusal, not a crash: one line — `error: cannot listen on 127.0.0.1:8731:
  Address already in use -- something else holds it, or a launch that stopped a
  moment ago still has sockets closing on it; choose another --port, or drop
  --port to get an ephemeral one` — and exit `2`, never a traceback out of
  `socket.bind()` and never a silent fallback to a neighbouring port (a script
  that asked for 8731 and got 8732 is the quiet failure). `--port` outside
  1–65535 is a usage error and exit `2` at parse time, because Python raises
  `OverflowError`, not `OSError`, for a port over 65535. `allow_reuse_address`
  is on for POSIX, so the next launch reclaims a port its own previous launch
  gave up moments ago while the old sockets finish closing; it stays off on
  Windows, where the flag would mean bind-over-anyone, and there a just-released
  port can still report busy — which the message says rather than leaving you
  to guess.
- **`refdes serve` takes `--token-file PATH`.** It writes this launch's URL to
  `PATH` — the whole URL, newline-terminated, exactly the string the stdout line
  carries, not the bare token, so it names the port too and is what
  `editors/vscode/serveClient.js` `parseLaunchUrl()` already parses. A script
  reads the credential from the file and needs no stdout scrape: that retires
  the trap finding F8 names, where the token's urlsafe-base64 alphabet (43
  characters of `A-Za-z0-9-_`) is silently truncated by a `[0-9a-zA-Z-]+` regex
  and the resulting 403 reads like an auth bug rather than a scraping bug. The
  file is a bearer credential and is treated as one: the bytes go to a temp
  file in the same directory and are renamed onto `PATH` in one step, so a
  script polling for the file never catches it empty or half-written, and it
  lands `0600` from the temp's own mode, so a pre-existing world-readable file
  at that path is tightened rather than kept; a symlink there is refused with
  exit `2` and never written through (the bytes arrive by rename, so even a
  race can only replace the link itself); and a file at that path that is
  *not* already a refdes launch file — a project file, an empty file, a
  directory — is refused with exit `2` and left byte for byte, so a mistyped or
  tab-completed path costs a launch rather than data. That last rule is what
  keeps re-launching cheap: a hard kill leaves the file behind holding a token
  that authenticates nothing, and a stale launch file is exactly one of the
  files a later `--token-file` rewrites rather than refusing. The file is
  removed when `serve` stops on Ctrl+C, because the token dies with its launch.
  Putting it inside the project tree is your call and a bad one — `--no-write`
  does not gate this write, because it is not project state.
- Persisting the launch token is what `docs/design/browser-editor.md` (Security)
  says never to do and `docs/design/editor-vscode-adapter.md` §3.2 row 3 weighs
  and rejects; this is that rejected option, taken deliberately, per launch and
  only for whoever passes the flag. Two consequences of that are pinned by
  tests: `serve` now disables argparse abbreviation, because `--token` is a
  prefix of `--token-file` and `refdes serve --token=…` being accepted as
  `--token-file=…` would have quietly undone §3.2 row 4 ("no flag can carry a
  token") — `tests/test_vscode_adapter_contract.py` caught precisely that before
  it shipped — and `tests/test_serve_cli.py` drives the real process to pin the
  fixed port, the busy-port exit `2`, the file's `0600` mode, a token read from
  the file working against `/api/revision` where a tokenless request gets 403,
  the symlink refusal, a foreign file at that path refused with the project
  file left byte-identical, a stale launch file rewritten, and the file's
  removal on a clean stop; `tests/test_serve_security.py` pins the write itself
  — over a looser launch file, with no `os.fchmod` at all (it does not exist on
  Windows before 3.13, and calling it unguarded there raised `AttributeError`
  and killed the launch with a traceback, Windows CI run 36686276948),
  whole-or-not-at-all with no temp file left behind, and a short or stalled
  `os.write` refusing rather than publishing half a URL.

- `refdes serve` starts a loopback-only local server (`127.0.0.1`, ephemeral port, per-launch token on every read and write, Host/Origin checks, CSP) that serves the rendered site as a preview from an OS temp directory — never `_site/` — with an "Edit" toolbar injected into the HTTP response only, and picks up edits made outside the browser by content-hash polling. Loading is side-effect-free: nothing is minted, expanded, or sealed. The editor application itself lands in later releases.

- **Added:** `include:` now composes a whole slice of a type, not just its
  fields. A set carries `fields:`, `links:` and `body:` (docs/design/
  composition.md): including a set can grant a type its link verbs and its
  body policy as well as its fields. Sets merge in include-list order, the
  type's own declaration merges last and wins, and every merge is by-name
  with whole-spec replacement. Two included sets declaring the same link
  verb or body with different specs is a load error naming both sets —
  neither author wrote that conflict at the point of use. An include that
  contributes nothing that survives the merge warns in the build output
  instead of failing it: deliberate shadowing is legitimate, silent
  dead weight is not.

- Accepting a picked source value now writes it, as the second slice of the
  source-value picker (`docs/design/editor-source-picker.md`, §11 Slice B).
  `POST /api/item/<ref>/edit` with `op: "set_body"` gains a `pin` field — one
  `{path, key, unit, name}` or a list of them — and that one request writes
  both the item and `.refdes/citations.yaml`, inside the existing per-project
  write lock. There is no new op name and no second write endpoint: a body
  naming an unpinned key is an item that does not build, and a pinned key no
  body names is dead state in a tracked file, so the two halves commit
  together or neither does. The request carries paths and keys and **never a
  value** — a `value` in the request is ignored, because the number comes from
  the Python reader reading the live file, and a second parser in the browser
  would be a second authority on what a CSV says.
  Everything the picker validated when it offered the key is validated again
  under the lock, against the server's copy of the item: the path is still one
  this item cites, the key is still there and still selectable (a row that
  became a duplicate between the proposal and the accept is refused by the
  row), the name is still free, the unit still checks out. The lockfile is
  then written — atomically, whole-file, in byte-for-byte the format
  `refdes fetch` writes, so the next fetch looks at a file accept produced and
  finds nothing to do — and only then is the candidate project loaded and put
  through the diagnostic gate. A gate refusal, a failed body write, or any
  failure in between restores the previous lockfile bytes; a project that had
  no lockfile at all is left with no lockfile.
  Accepting follows `refdes fetch`'s non-`--update` policy, which means a file
  whose bytes no longer match its pin is **refused**, with the exact
  `refdes fetch --update --path …` that accepts the change. Re-accepting a
  changed source value stays a deliberate act in a terminal where the
  `old -> new` diff is printed. A file with no record yet is different and is
  allowed: the hash and the value are pinned in one write, as fetch does. A
  key already pinned for the same file keeps its value — accepting one key
  never rewrites the others — and an accept that pins nothing new leaves the
  lockfile's bytes and mtime alone. A body that does not actually contain a
  `source()` call for the pair it asks to pin is refused, so no pin can be
  made for a line that does not exist; the check is the evaluator's own parse
  of the body, not a text match. Sealed, imported and `--no-write` refusals
  are the ones the edit route already gave, unchanged and with their existing
  wording. A successful accept answers with what it pinned
  (`{path, key, reader, value}`), so the panel can repeat the number back.
  The picker panel that offers it ships in this same release.

The browser editor now offers a cited CSV source-value picker with a confirmation step, explicit unit choice, and one body-and-pin save.

- The editor's server can now list the keys of a cited source file, read-only,
  as the first slice of the source-value picker
  (`docs/design/editor-source-picker.md`, §11 Slice A). A new
  `sources.list_entries()` answers "what keys does this file hold?" through the
  same reader registry, the same header rules and the same numeric grammar as
  `extract()` — there is still exactly one parser of a source file, and a row
  the picker offers is a row `refdes fetch` will accept. Three GET endpoints
  serve it, all scoped to one item: `GET /api/item/<ref>/sources` lists that
  item's own cited files a reader can read, with each one's pin state and the
  values already pinned for it; `…/sources/entries?path=&q=` lists one file's
  rows with an optional server-side substring filter; and
  `…/sources/propose?path=&key=&unit=&name=` composes the exact
  `name = source("path", "key") | unit` line and checks it against the
  evaluator's own grammar before returning it, so the browser never assembles
  one. Each path is authorized by the same
  `citations.authorize_source_path()` that `refdes fetch` and the source
  resolver already use, so a file this item has not cited is refused with that
  function's own message, and no absolute server path leaves the process.
  Listings are bounded where the file is read: above 1 MiB a listing refuses
  and names the limit, and above 5000 rows the parse stops and says so rather
  than materialising the whole file. A blank key, a ragged row, a value that is
  not a plain decimal, and a duplicated key all mark *the row* unselectable and
  are shown on it rather than hidden — and a duplicated key marks **both** of
  its rows, because offering either copy would be the tool making the choice
  the reader exists to refuse. The live value from the file and the value the
  lockfile pins are returned side by side, with a `changed` flag, so drift is
  visible before anything is committed. Reads are allowed on sealed and
  imported items: seeing where a value came from is review, and the refusal
  that belongs there is Accept's, because Accept is a body write. Nothing here
  writes anything, and the unit field has no default — with no `unit` the
  proposal returns no line at all. Accept (which writes the lockfile) and the
  picker panel ship in this same release.

- **Every term in the bundled `hardware@3` standard now defines itself.** Each
  type, field, link type and field-set entry in `base.yaml` and the
  `design-debate` preset carries a `doc:` line next to the declaration it
  defines — 71 definitions in total. They flow into the generated JSON Schema
  as `description` text, so an editor with yaml-language-server shows them as
  tooltips while you author, and they appear on the schema export. A new
  completeness lint (`tests/test_standard_docs_complete.py`) fails when a v3
  declaration lacks a definition — the bundled standard only: a project's own
  `refdes-schema.yaml` overlay is never required to define its terms.

- `refdes standard upgrade` accepts `--dry-run`: it prints the whole plan
  per version step — the item files that would be rewritten, the
  `standard.version:` bump, and the baselines and seals whose hashes would
  be carried forward — and writes nothing, so a multi-file rewrite on a
  stamped tree no longer has to be previewed by copying the tree by hand.
  A refusal the real run would raise refuses the same way under
  `--dry-run`.

- **A build now warns when a link and a status disagree about the same
  fact.** `superseded` and `selected` are each stored twice: once as a status,
  once as the `supersedes:`/`selects:` link pointing at the item that carries
  it, and neither half changes the other — the verbs' own definitions have said
  so all along, because the state can disagree with itself. Nothing had ever
  checked. Both directions are reported, per pair: `DEC-003 supersedes DEC-002`
  while DEC-002 sits at `accepted` warns that the link does not move a status
  on its own and names both fixes (set the status, or drop the link);
  `CMP-001` at `status: selected` with no `selects:` anywhere warns that
  nothing selects it and names both fixes the other way. A warning, never an
  error, and never a rewrite: the build cannot know which half was the
  mistake. Computing the status from the link instead — dropping both from the
  enums — was the alternative, and it is not what shipped, because `selected`
  is component's `satisfying_statuses` value and coverage reads it, and an
  authored lifecycle field should not silently mean whatever the graph happens
  to say. Nothing is reported where the vocabulary does not carry both halves:
  a type whose `status` choices never offer the paired value, or a project that
  never declares the verb, hears nothing. Applies to every hardware standard
  version — the pairs exist in all three — and this repo's own project gained
  the `selects:` link it was missing on DEC-PWR-001.

- The preview task pane now carries, on each tip's panel, the tip key and the file revision that a save will compare (`data-refdes-tip-key` / `data-refdes-revision`, serve response only) — the save context a W5b.4 draft is built from. The task-pane save UI that
  uses it ships in this same release.

`refdes serve` previews now show task-pane tick checkboxes for open, done,
and dropped rows. The checkboxes are preview-only: a click changes the visible
state, records nothing, and reloading restores the file. `refdes build` output
remains read-only.

- **`site: theme:` and `site: tokens:` — theming step 2a (finding 34).** A
  project can select a built-in theme and layer its own design-token overrides
  over it (`site: {tokens: {--accent: "#b3541e", --sans: Georgia, serif}}`). A
  theme is a flat list of `--token: value` pairs and nothing else: unknown token
  names are build errors with a *Did you mean* hint (CSS's own answer to a
  mistyped custom property is silence and a half-themed site), a value must be
  one plain CSS value — `;`, `{`, `}`, `<`, `@import`, `url(`, a comment opener
  or an escape is refused — and the verdict colours `--good`/`--bad`/`--warn`/
  `--claim` cannot be reassigned yet. Overrides are merged **over** the default
  theme, so an omitted token keeps its default rather than going unset, and are
  emitted as a generated `assets/theme.css` linked after `assets/style.css` and
  tracked in `.refdes-manifest.json` (remove the theme, the file goes away).
  With no theme configured no file is written and no `<link>` is emitted: an
  un-themed build is byte-for-byte what it was before theming existed, pinned by
  hashes captured from `origin/main`. Contrast checking, extra built-in themes,
  the docs-site gallery and editor theming are step 2b.

- Theming step 2b: three built-in themes besides `default` — `high-contrast`, `paper`, `slate` — each passing WCAG AA contrast in both palettes, and a generated gallery page (`docs/themes.md`, `python docs-site/gen_themes.py`) showing every theme's effective token table.
- `site: tokens:` can now target one palette: nest overrides under `light:` and `dark:` headings. A bare `--token` pair keeps its meaning and applies to both palettes.
- The verdict colours `--good`, `--bad`, `--warn` and `--claim` can be overridden. Every semantic pair in the effective palettes is contrast-checked at load — 4.5:1 against `--bg`/`--panel`, plus a hue-separation rule keeping `--bad` distinguishable from `--good` — and a failing pair is a warning naming the pair and the measured ratio, never a blocked build. Values the checker cannot parse as hex are skipped.
- A light-mode token override no longer bleeds into dark mode: when the two palettes disagree, the generated `theme.css` re-asserts the effective dark palette inside the `prefers-color-scheme: dark` block, and emits `[data-theme="light"]` / `[data-theme="dark"]` blocks so a host page can pin a mode.

- **`refdes thread <ref>` (living notes H7b).** One thread's view as a
  command — header, capture line, tip(s), the authors' tasks with age, and
  the self-closing derived block — rendered from
  `refdes.threads.threads_projection()`, the same projection the `index`
  payload carries under `threads`, so the terminal and the index cannot
  disagree about the fold. Any entry on the thread names it (display id or
  surrogate key). The authored tasks and the derived rows print as two
  separate labelled blocks with separate numbering (derived rows carry no
  number and are never written back); every open task prints the entry that
  declared it and that entry's date, with a relative span only under an
  explicit `--as-of DATE` — without the flag the bytes never depend on the
  wall clock; a folded verdict prints together with its tip's open tasks;
  and a fork prints one labelled block per open tip with no single current
  status anywhere. `--json` prints the thread's projection entry. An unknown
  ref or an entry on no thread is an error with exit 2; the command itself
  writes nothing (its build never seals, like `index`/`ls`). See
  `docs/cli-reference.md`.

Thread workbench W1 ("pin", docs/design/thread-workbench.md): preview pages
reload themselves when the project rebuilds, and the editor's item view links
to the item's own preview page. `server._decorate` injects a reload probe --
a `refdes-serial` meta naming the snapshot being served, a `refdes-token`
meta (the same meta the editor shell carries; the page is already
cookie-gated on that token), and a module script tag -- into every preview
HTML response, inside the same response-only boundary as the edit toolbar:
the rendered generation on disk stays free of serve affordances. The new
`static/preview.js` follows app.js's established posture: poll
`/api/revision` every 2 s over the shared api.js transport and
`location.reload()` when the serial moves past the one the page was rendered
from -- no push channel, no new endpoint, no client-side semantics. From
`/edit/`'s item view, an "Open preview" link opens the item's own
`/preview/<page>.html` in a new tab (the shell's "Rendered site" convention),
built from the server-provided `page` field. No decorations (D1-D5 stay in
W2/W3); the pane stays read-only, `_site/` untouched, security inherited.

Preview decorations for the thread workbench (W2, "squiggles"). A served
preview page of an item now carries, response-only like the W1 probe and the
toolbar, the two author-time signals the build already computes: D3, the
item's own build diagnostics in a panel at the foot of the page (filtered by
item id or own source file, rendered in the index page's diagnostic markup),
and D2, image provenance — a resolved `<img>` gains hover-visible
`data-refdes-src`/`title` attributes naming its source path and, when the
build content-hashed it, the hash; one the build could not resolve (missing
or ambiguous) gains a visible inline marker instead of rendering as a silent
broken image. `build._process_images` records each per-item resolution result
(`{"src", "ok", "rel", "dest"}`) on the new `Project.image_results` as pure
bookkeeping over values it computes anyway — no second asset search, no new
evaluation. Nothing published changes: the rendered generation on disk, and
`_site/`, carry none of the decoration.

- Item pages of a threaded log now carry a read-only floating task pane
  (thread workbench W5a, `docs/design/thread-workbench.md` §7a), in the
  `refdes serve` preview and on the published site alike: one tab per open
  tip (a fork is never shown as one merged list), the tip's task list with
  the `viewing LOG-007 · tasks as of tip LOG-012` note on older entries,
  the verdict line, and a collapsed *Derived (auto clears when fixed)*
  section. Every task, verdict and derived line is `refdes thread`'s own
  wording from the same headless projection, rendered at build time; the
  `viewing …` note above is the pane's own text, which that command never
  prints. The pane computes and writes nothing.
  The toggle and pane start `hidden` — with JavaScript disabled they never
  appear — and a project with no `follows:` edge anywhere publishes exactly
  the pages it published before, byte for byte.

Thread workbench W3 ("values", docs/design/thread-workbench.md §7.1): served
preview pages now attribute inline calc values in prose, pane-only. The
published site already renders a `{{name}}` reference as its evaluated value
with the name destroyed; the workbench puts the name back beside the value —
a hover title (`name = value`, plus the owning block's name from
`CalcLine.block`) on the `<code>` span and a small visible label — from
`item.calc_values`, the strings the build already formatted. Nothing is
evaluated or re-evaluated: a `{{name | unit}}` reference keeps its plain
published form, because its converted text is stored nowhere and recomputing
it would be a second evaluator. Each calc table gains a response-only
**values** toggle (a `refdes-values-toggle` button in the caption, wired by
`preview.js` with a plain listener — CSP stays `script-src 'self'`) that
hides or shows the attributions page-wide. Identification is a parallel walk
of the body's `INLINE_VALUE_RE` references against the page's `<code>`
elements that advances only on an exact match of the build's formatted
value, so an author's own code spans are left untouched. Dotted `ITEM.NAME`
mentions in prose are deliberately *not* decorated — they are not prose
syntax, and showing a value there would imply meaning the site does not have
(recorded as an open question for Jared: whether prose dotted refs become
real site-side syntax first). Like every other workbench decoration the
change is response-only: the rendered generation on disk, and `_site/`, are
byte-identical with and without it.

- **A new link verb, `follows` (inverse `followed_by`)**, declared on the
  merged `log` type and restricted to `[log]` targets: an entry names the
  earlier entry it continues, and a thread is the connected chain walked
  from those edges — no container, and no head marker, because an entry
  with no `follows:` is a head. `trace: false`, like the `records:` verb
  it replaces: a thread is narrative continuity, not a traceability edge.
  A bare `follows:` target is chain-aware — a writable load freezes it to
  the current tip of the referenced entry's thread and captures that
  predecessor's snapshot into `.refdes/history/` (living-notes phase H2)
  — and a frozen edge then gets the ordinary `DISPLAY-ID@key` composite
  and stale-label refresh every structured link gets. The standard now
  declares the link; the thread conclusion and timeline pages remain
  later phases of the threads plan.

- `follows:` chains are now walked, not just resolved: an entry's current tip, the thread's current value of a field (`chains.resolve_current`), fork and cycle diagnostics (docs/design/threads.md §3, §6, Phase 2b). An entry with two or more entries following it gets an `info` naming both — an unmerged fork reads as unsettled, never as settled, until an entry declaring `follows:` on both tips closes it. A `follows:` cycle is a build error naming the whole cycle once, the same shape `blocked_by` cycles already take. `follows:` still isn't part of the bundled standard, so a project sees any of this only if its own schema declares a link literally named `follows:`.

- Thread-aware coverage and `{{index}}` now use a silent entry's current thread status; id-less linked entries remain resolvable through their surrogate keys.

- Freeze bare `follows:` references to the current thread tip on writable loads, preserving immutable surrogate-key identity while refreshing readable labels after renames.

- An item with no `id:` but a non-empty `follows:` link is no longer pending — it's a real project member from the moment it parses: hashed, sealed, coverage-eligible, and rendered to its own page at `<key>.html` (docs/design/threads.md §2, Phase 1). `follows:` is
declared by the bundled `hardware@3` standard (see the `follows` entry in
these notes), so a `hardware@2` project sees this only when its own schema
declares a link literally named `follows:`; nothing about a project's
existing schema changes.

- **The thread-view projection, and a `threads` key in `items.json` (living
  notes H7a).** `refdes.threads.threads_projection()` is the one per-thread
  worklist every surface reads instead of reconstructing the chain: one entry
  per `follows:` thread, and for an unmerged fork one branch per open tip —
  each branch carries its own `tasks:` list (the `chains.fold_tasks` fold
  verbatim, keeping `declared` / `cleared` / `undeclared` / `ambiguous`
  distinct) and its own branch-local folded `status` with the
  `satisfying_statuses:` question answered beside it, so nothing in the
  payload can read as a single current status a fork never has. Every open
  task carries `open_since`: the entry that declared it and *that* entry's
  authored date, absolute — the module reads no clock, so the same project
  produces the same bytes at any time on any machine. The thread's `derived`
  rows (uncovered/unverified coverage, failing checks, `blocked_by:` chains,
  unpinned or cache-missing citations) are computed from what already blocks
  a release, carry no task id, and self-close when the gap is fixed.
  `items_json()` gains the `threads` key only when the project has threads at
  all, so a project with no `follows:` anywhere keeps a byte-identical
  payload; nothing here writes. The `refdes thread` and `refdes work`
  commands are later chunks.

- An item that continues another with `follows:` now renders a **Thread**
  section on its page: a "currently concludes" panel — the thread's folded
  `status`, `rationale`, `options` and `checks`, plus its `satisfies`,
  `selects` and `constrained_by` links — with every value attributed to the
  entry it came from, and the whole thread as a timeline with the page's own
  entry marked. A forked thread concludes nothing: its panel says so and
  names the open tips. Items in no thread render exactly as before.

- The preview task pane now keeps unsaved ticks as a per-tab draft, with an
  unsaved-count indicator, a Discard button, and a leave-page prompt; nothing
  is saved to the project yet.

- The preview task pane gained the pure decision logic for its unsaved-tick UI (which rows can draft, what a click names, how a draft paints, what the header says). The pane UI that wires it ships in this same release.

- The preview task pane gained the pure request/response logic for saving
  ticks; the Save UI that drives it ships in this same release.

- The preview task pane can now save its unsaved ticks as a new continuation
  entry, with a conflict panel offering keep mine / keep theirs / copy it out.

- The project tree now treats a type that declares `extends: group` as a
  group: its `part_of` members expand under the subtype's own node -- inside
  board branches and when cycle promotion makes the subtype a forest root --
  exactly as they do under a plain `group` (docs/design/extends.md). A
  project without a subtype of `group` renders exactly as before.

- `{{tree}}` block with `board=`, `workspace=` and `depth=` parameters,
  rendering the containment forest in any page. `via=` is deliberately
  not a tree parameter -- nesting by an arbitrary relation is
  `{{cascade}}`'s job -- so it surfaces as an unknown-parameter check
  error.
- Scoped tree pages: `tree-<board>.html` and `tree-<workspace>.html` join
  the scoped report set and the sidebar. A board's tree shows every item
  it displays, including `includes:` members under a node marked
  "shared, via GRP-..."; a scope with nothing in it gets no page. The
  once-expanded invariant now holds per scope.
- On a scoped tree page the board node's count tallies only what the
  board owns, shared members counted apart ("1 own, 2 shared") -- a
  board's numbers count only what it owns (finding 33). Group nodes and
  the project-wide tree keep their counts as they are.

A generated `tree.html` page shows the whole project as one containment
tree — workspace, board, `part_of` group, item. Multi-parent items expand
once under a deterministic primary parent and link back from the others;
items with no board and no group land in a visible `Project-wide` bucket
rendered last with a count, so the tree is total: nothing is ever silently
dropped. Collapsed with plain `<details>` (no JavaScript), it prints fully
expanded, and the sidebar links it for every project with items.

- **An edit to an uncaptured history-backed entry is now warned about**
  (run-5 finding B3). A `sealing: history` type keeps no build-time lock, so
  an entry with no capture in `.refdes/history/` could be rewritten wholesale
  with `refdes check`, `refdes build` and `refdes release` all silent, and the
  next release stamped the rewritten text as the recorded truth -- the only
  trace of it was a `refdes audit` line, visible only once you already knew to
  look. Its legacy seal record still holds the hash it was sealed under, so
  the edit is detectable, and `check` and `build` now say so:
  `LOG-001: edited while uncaptured -- the current content no longer matches
  the hash <old> recorded in .refdes/log-seal.yaml, and nothing in
  .refdes/history/ holds a snapshot of this entry, so the edit leaves no trace.
  Run `refdes history capture LOG-001` to record the current text; an edit
  after that is reported as edited after captured.` It is a warning and
  nothing more: no gate, no changed exit code, no write to `.refdes/`, and no
  change to any type's `sealing` default. An entry that has a capture is left
  to `edited after captured` (never both), and an entry no record names at all
  stays silent -- nothing recorded its prior content, so there is no edit to
  report.

- **An unclosed fenced code block in a markdown item body is now a warning.**
  A `---` line inside an *open* fence is example text (#331), and an opener
  that is never closed protects nothing: the rest of the file renders as code
  and a front-matter example inside it mints a live phantom item — silently.
  One easy-to-hit spelling is a fenced example whose closing line mirrors the
  opener with its info string (```` ```yaml ```` … ```` ```yaml ````): a
  closing fence cannot carry an info string, so that fence is exactly such an
  unclosed opener (finding R11-F1 of the run-11 release-gate simulation).
  `refdes check` (and the `index` payload editors read) now warns once at the
  opener's line, naming the file, and — when the file ends with a line that
  looks like a closer carrying an info string — names that line as the likely
  cause. Fences inside front matter stay opaque (no warning; a ` ``` ` there
  is YAML string content), a closed fence stays silent, and a `~~~` fence
  legitimately containing ` ``` ` lines warns about neither. The split itself
  is byte-for-byte unchanged: what parses today keeps parsing.

- **`refdes --version` exists, and prints the version you actually have.**
  `-V` works too. It prints `refdes 0.5.0` — the version of the installed
  package, read from its own metadata, so it can never disagree with `pip show
  refdes` — and exits `0`. It needs no project, no config, and no subcommand,
  so it answers in an empty directory as readily as inside a project. Running
  from a raw checkout with nothing installed prints `refdes (version unknown
  -- not installed as a package)` instead of raising. Previously the flag did
  not exist at all: `refdes --version` fell through to the top-level usage
  dump and a non-zero exit, which left the docs telling you that a later
  `refdes` may write a higher `standard.version` than the one in your config
  with no way to ask which `refdes` you were holding. The stale hardcoded
  `refdes.__version__` (still `0.1.0`, three minor releases behind) is gone;
  `refdes.__version__` and `refdes.get_version()` now both read the installed
  metadata.

The vocabulary page draws the schema with one small diagram per item type,
beside its own heading, instead of one whole-schema graph above the index.
Each drawing is a fixed three-column layout — types that point at this one
on the left, the type in the centre, types this one points at on the right —
and an arrow reads *subject verb object*. A verb declared under its inverse
name (`documented_by:` on the documenting side) is drawn in its forward
direction; a verb with no declared target list points at a single *any type*
box; a self-referencing verb draws a second box of the same type rather than
a loop; verbs that share a pair and a direction share one arrow and stack
their labels. It is plain inline SVG with no graph library, no Mermaid and
no reader-side JavaScript, coloured with the site's own CSS custom
properties, and every node is an anchor into the entries below.

Above the index, the page now opens with the coverage spine: the three
verbs `refdes` actually counts toward coverage -- addresses, satisfies,
verifies -- as one set of arrows, each label carrying the status gate the
build enforces (`satisfies [accepted]`, `verifies [passing]`). A schema
that declares none of the three gets no drawing at all. `refdes
schema --graph` prints the spine first, then the per-type diagrams.

The whole-graph layout this replaces was rejected: at twenty-nine edges it
produced overlapping labels, arrows sharing one path, and text wider than
its box. `refdes schema --graph` now emits the per-type diagrams — all of
them with no argument, one of them given a type name, with unknown names
erroring against the list of known ones. The checked-in docs-site SVG asset
is gone; `docs/vocabulary.md` carries no diagram reference.

- **`differs_from:` — disambiguation written into the standard** (vocabulary-review P20). A type, a field or a link verb can carry a mapping of confusable term to the one sentence that tells them apart, next to its `doc:`, in the bundled standard and in a project's `refdes-schema.yaml` alike. The generated vocabulary page renders each pair as a **Differs from** fact line under the term's definition (a field's line appears in the type's fields table), linking the other term where it has an entry on the page. A wrong shape is a configuration error naming the block path, and a term that does not resolve in the resolved standard — a type, a link verb under its own or its inverse name, a set, or a field of the same type — is a load error naming both sides, the posture `include:`, `extends:`, link targets and `required_when:` already keep. `refdes schema` carries the block as an annotation where present; a project that declares none renders and exports byte-identically. `hardware@3` lands the review's `alternate`/`drop_in` and `bound`/`limit` pairs. (docs/schema-reference.md#differs_from)

- **Every built site gets a `vocabulary.html` page** — one entry per term
  the project's schema resolves to: item types, link verbs, field sets, and
  the engine-reserved keys (`id`, `type`, `key`, `body`, `history`, …). Each
  entry shows the definition written next to its declaration (the `doc:` key
  from `standard-definitions`), its scope, the fields it carries with their
  definitions, and for a type what points at it — computed from the schema,
  including a verb declared under its inverse name. It is generated from the
  *resolved* schema (base standard, presets, then the project's overlay), so
  a preset the build does not enable is not on the page and a type the
  project adds of its own is, with the project's own definition. Project
  terms are not required to define themselves: an undefined term renders
  plainly as "No definition" rather than being left off. The page is
  project-wide like the tree, static — no script of its own — and prints.
  The documentation site carries the same content as a `docs/vocabulary.md`
  page, generated from this repo's pin by `docs-site/gen_examples.py` and
  gated against staleness by the test suite.

- **The server facts the VS Code extension depends on are now pinned in CI.**
  `tests/test_vscode_adapter_contract.py` adds the ten contract tests
  `docs/design/editor-vscode-adapter.md` §7.1 names, so a server change that
  would break the extension fails in the test suite instead of in a window: the
  exact `refdes serve: http://127.0.0.1:<port>/?token=<t>` first stdout line and
  the credential it carries; the launch token's absence from the child's command
  line; the token gating reads as well as writes; an `Origin`-less and a
  mismatched-`Origin` mutation both refused; every field of `GET /api/item/<ref>`
  reporting its own editability, with a sealed log entry and an imported item
  read-only and explained; a 409 conflict carrying `current_text` and `diff`
  without touching the file; `--no-write` refusing every mutation route; the
  editor's `frame-ancestors 'none'`; and the deep link the preview toolbar
  injects matching the one the extension's "Open in editor" builds. Two of them
  spawn the real CLI as a subprocess; the rest drive a live `EditorApp` over real
  sockets. No server behaviour changes.

- The VS Code extension can now drive the docs-context viewer
  (`tools/docs_context/server.py`, DC-4a) to follow the editor cursor. The
  new setting `refdes.docsContext.url` (default `""` = off, no network call
  at all) names the viewer's url; with it set, cursor moves in a file inside
  the workspace are debounced (~300 ms) and posted to `/api/focus` on the
  url's origin (a path in the url is ignored) as `{path, line}` — the workspace-relative path and the 1-based cursor line,
  and nothing else (never file contents, never selection text). Loopback
  urls only (`127.0.0.1`, `localhost`, `::1`): any other host is ignored
  with one line in the Refdes output channel, so file paths never leave the
  machine. The posts are fire-and-forget — failures yield at most one
  throttled output-channel line and never a popup, an in-flight post is
  never stacked behind a slow viewer, and clearing the setting stops
  posting immediately.

- **The VS Code extension reads a live `refdes serve` snapshot now — read-only.**
  Hovering an item id gains the three facts only a snapshot carries: its coverage
  stage, its check state (`none` / `pass` / `unknown` / `fail`), and the
  diagnostics attributed to that item — each rendered from what
  `GET /api/item/<ref>` returns, not from anything the extension computes. A
  CodeLens on an item's own `id:` line, **Open in editor**, opens that item's form
  in the browser editor in your system browser. The extension starts
  `refdes serve` itself on first use — one per project per window, killed when the
  window closes — or attaches to one you started: **Refdes: Attach to running
  server** takes the launch URL your terminal prints. That per-launch token is held
  in memory only: never in a setting, never on disk, never in a command line, and
  never in the output channel. A second status bar item names which of the four
  states you are in — `no server`, `starting server`, `snapshot 7`, `server died` —
  with the server's own output one click away. Nothing is written: no field, no
  body, no link, no item file. The browser editor stays the only write path.
  (docs/design/editor-vscode-adapter.md §8, Slice V0.)

- **`refdes work` (living notes H7c).** The project-wide worklist as a
  command — every thread tip's open authored tasks, then one labelled
  `Derived (auto clears when fixed)` block whose rows are grouped under
  small per-kind headings. The authored tasks and the derived rows
  print as two separate labelled groups with separate numbering (derived rows
  carry no number and no checkbox and are never written back); every open task
  prints the entry that declared it and that entry's date, with a relative span
  only under an explicit `--as-of DATE` — without the flag the bytes never
  depend on the wall clock; a folded verdict prints together with its tip's
  open tasks; and a fork names every tip in its header, printing a
  `Tasks at <tip>:` block for each tip that still has open work, with no
  single current status anywhere. The derived block enumerates every gap that can be
  computed offline: uncovered/unverified active requirements, proposed/on-hold
  and conflicting (refused-fold) thread verdicts, blocked-by cascades and stale
  blockers, failing checks,
  unpinned citations and missing kept copies, and forked threads. Remote
  citation drift is deliberately absent — it is networked (`citations.refresh`,
  under `check --refresh` only) and `refdes work` never touches the network.
  The thread data comes from `refdes.threads.threads_projection()` (the same
  projection `refdes thread` renders and the `index` payload carries); the
  derived rows come from `refdes.threads.project_derived()`, which reuses the
  projection's own per-item row builder over the whole project. `--json` prints
  the projection as `{"threads": [...], "derived": [...]}`, with the load's
  key-minting notice on stderr so stdout is valid JSON even on a first run that
  mints keys. A read/list command, not a release gate, so a non-empty worklist
  exits 0; the command writes nothing (its build never seals, like
  `index`/`ls`/`thread`). See `docs/cli-reference.md`.

- The editor's source picker can now browse a cited XLSX. A cited `.xlsx`
  appears in the item's source list with `reader: "xlsx"`, and
  `GET /api/item/<ref>/sources/entries?path=` lists the workbook's defined
  names — workbook-scope names bare, sheet-scoped names qualified
  (`Sheet1!case_rise`, spelled exactly as `refdes fetch` must spell them),
  in scope order. The keys the listing offers are exactly the keys
  `extract()` accepts, through the same destination resolver and the same
  numeric grammar, so the picker cannot offer a value `fetch` would refuse;
  a name `fetch` would refuse (a range, an external reference, a blank,
  text, a formula with no cached value) is listed and marked with the
  reader's own words, never hidden. Hidden sheets are included and marked —
  `fetch` reads them. Merged ranges show what `fetch` sees: the top-left
  cell is the value, the cells inside the range are blank. Reads are
  bounded by the CSV listing's shared caps (5000 names, 1 MiB, the byte cap
  enforced before the workbook is opened) and never write the workbook; a
  corrupt, encrypted (password-protected) or oversized workbook is refused
  with a clear reason and no traceback. No absolute server path leaves the
  process. Uses the existing optional `refdes[xlsx]` extra — no new
  dependency; with it missing, the picker names the install command.
  `refdes fetch --update` accepts a picked key's composed line end to end
  (`docs/design/calc-sources.md` §11 Q2).

### Changed

- The AgentCoder driver (`tools/agentcoder/`, its tests, fixtures, design/progress
logs and the "AgentCoder supervised mode" docs page) has left this repository for its
own project, `agentcoder`. It never imported refdes and is not part of the refdes
tool or its docs; the only thing left behind is the `tests/fixtures/agentcoder347`
project, which `tests/test_inline_calc_agentcoder_trial.py` still uses as a refdes
fixture.

- The Paseo archive guard (`tools/archive-guard/`, a Claude Code hook that refuses to
archive a Paseo agent or workspace whose worktree has not landed) has left this
repository for its own project, `paseo-archive-guard`, with its history. It never
touched refdes and is not part of the refdes tool or its docs.

- `refdes build` and the `refdes serve` preview now skip the calc-anchor
  uniqueness pass on pages that contain no calc tables, which is the common
  case: the pass's whole-page id-inventory scan is the dominant render cost on
  a calc-free site, and the skip is guarded by the literal the rename regex
  itself must match. Measured on a 200-item generated site (load ~8, median of
  5): render 450 ms → 230 ms; the full CLI build 1310 ms → 850 ms. Output is
  byte-identical (repo site, docs-site, and the generated site, diffed tree
  against the pre-change build).

- A cross-item calc reference's resolved value (`V_in = DEC-PWR-001.V_in`) now
enters the referring item's content hash (`hash_format` 4): when the upstream
value or tolerance moves, the dependent shows as `changed` in the baseline diff
even though its own text is untouched, and `refdes audit` names the moved
reference with its old and new value (`referenced DEC-PWR-001.V_in: 12 V (…) ->
11.4 V (…)`). Baselines now record each item's referenced values (`calc_refs`)
for that line. Items with no reference hash exactly as before, an upstream
display-id rename or the on-disk bare → composite expansion does not churn, and
format-3 baselines carry forward as usual. See docs/math.md.

- The captured-history semantic digest no longer covers a ```calc fence's
  `id="..."` label (finding R9-F2 of the run-9 release-gate simulation):
  naming a calc block — a label on the rendering, as `docs/math.md` calls
  it — of an entry already captured by a `follows:` edge no longer trips the
  `edited after captured` warning, and renaming one no longer trips it
  twice. The block's rows remain content: editing a row of a captured
  entry's named fence warns exactly as before. Items with no labelled calc
  fence digest byte-for-byte what they digested before, so no existing
  capture is invalidated by this change. An item captured *with* a labelled
  fence under the old digest reads as unchanged on the first build after
  upgrading: the comparison also recognises the old digest of the live
  entry, and a label-only edit made after the upgrade, because a stored
  snapshot re-digested under the current formula is compared too. Real
  edits of such an entry — prose and calc rows alike — warn as they always
  did.

- An item with a `source()` calc line now hashes the locked `(path, key,
  value)` it used (part of `hash_format` 4, no new format): an accepted
  `refdes fetch --update` that moves a value marks the item changed, while
  drift alone, timestamps, or other keys in the same file do not. Items with
  no `source()` line hash exactly as before.

- Saving a continuation from the preview now also records the predecessor's
  captured state in the same operation, announced once.

- A thread tip needs an `id:` to be continued. The preview's task pane names
  no save context (no `data-refdes-tip-key`/`data-refdes-revision`) for a tip
  that carries an artifact key but no `id:` — the endpoint can write no
  `follows:` composite without both halves — so its ticks stay preview-only
  and the pane says so. `POST /api/item/<ref>/continue`'s refusal for such a
  tip now names it by its key (the old text rendered an empty subject:
  `refused:  carries no artifact key`). A tip with an `id:` is unchanged:
  same save context, same applied save.

- Docs: three run-16 gaps closed, each verified by running the current build
  first. `docs/upgrading.md` now quotes the item-level `history:` →
  `on_change:` hard error a 0.5.0 project with a `history: log` entry hits
  on its first current load (step 2's error list, with the rename that clears
  it and why `calc-rewrite` refuses until then), and the `decision`-retired
  table row names the two extra renames the "declare the four types
  yourself" remedy needs inside the copied overlay. The `refdes serve`
  section of `docs/cli-reference.md` describes the task pane as it now
  behaves: preview tick checkboxes, a per-tab unsaved draft with a count,
  Discard and a leave prompt, and — since the Save seam merged — a Save
  button that posts the draft as one new continuation entry (refusal keeps
  the draft, a changed file opens the keep-mine/keep-theirs/copy-it-out
  conflict panel, a tip with no `id:` offers no Save); built pages and a
  `--no-write` server keep the read-only pane with no tick controls at all.
  `docs/navis.md` says plainly that a marker in the body of an item with no
  `id:` is listed by no navis verb, no `refdes index`, and neither panel
  until `refdes id` mints the item an id, and `docs/getting-started.md`
  points at that fact where its own write-bodies-first flow walks into it.

- Docs: `docs/upgrading.md` step 1 (and its breaking-change table row) now
  say the retired-`refdes.yaml` "exit 2" is conditioned on the walk up from
  the current directory finding no `refdes-project.yaml` — a probe nested
  inside another refdes project loads the ancestor's project and exits 0
  with the old file unread — and give the one-line isolation test
  (`refdes -c refdes.yaml check`), all verified against the current build.

- Editor saves do one full project build instead of two. The before-edit snapshot was loaded with `loader.load_readonly` (parse + build), but nothing read its build output unless the delta diagnostic gate had an error to compare — so the build is now deferred to the gate and skipped entirely on a save whose candidate is clean. A save on a synthetic 1600-item project drops from ~530 ms to ~390 ms (~27%); a save the gate blocks costs what it cost before, and refuses with the same diagnostics. The overlay build that validates a candidate edit before any byte is written, the content-revision conflict check, the sealed and imported refusals, and the accept's two-file transaction are unchanged, and an accept still takes its eager build. A project that loads but will not build — a half-written `.refdes/citations.yaml`, say — is still refused as the project rather than as the edit, and the save that fixes it can now land.

- Entry summaries read as the heading of their entry. `.tl-summary` was 15px —
  the base body size — sitting 1px above the 14px entry body, so an entry opened
  as a wall of near-identical text. It is now 17.5px semibold with 1.3 leading,
  which puts it under the 18px `h2` it lives beneath and clearly above the body
  and the 12.5px date/id/author line. Body text is unchanged at 14px. The rule
  sets no colour, so it keeps inheriting `--fg` and needs no dark-mode
  counterpart, and no `@media print` or narrow-width rule touches it — the same
  hierarchy on paper, on a phone and in the dark palette. Applies to the design
  log, an item page's own timeline and a thread panel alike.

- An overlay's `links: { verb: null }` on a type that `extends:` another now
  suppresses a link the type only inherits from its parent. It had been popped
  as a silent no-op and then made a load error; the null is now interpreted
  after inheritance, the same as a null in the type's own declaration. A null
  for a verb the parent never declares is still an error. The resolved
  hardware@3 schema is unchanged (`docs/design/extends.md` §12).

- **The key-pinning wording for links is renamed from `freeze`/`frozen` to
  `anchor`/`anchored` (vocabulary P4).** A bare `follows:` reference now
  "anchors" to the thread's current tip on the first writable load — the link
  stops floating on a display id and names the target's permanent key; nothing
  about it is immutable, which is what the old word wrongly suggested. Renamed:
  the `refdes keys adopt` report lines (`would freeze`/`froze N follows
  reference(s)` are now `would anchor`/`anchored N follows reference(s)`), its
  refusal ("could not anchor N local follows reference(s)"), the sealed-entry
  warning ("... because anchoring would change its hash"), and the code names
  behind them (`plan_follows_anchor`, `anchor_follows`, `FollowsAnchorPlan`,
  `chains.build_graph(anchored_only=...)`, `AdoptionResult.anchored_follows`).
  Nothing on disk changes: `.refdes/keys-adopted.yaml` never carried the
  count, item files and baselines/seals keep the same `DISPLAY-ID@key`
  composites, and the renamed field was an in-memory result plus printed text
  that nothing in this repo (editor sources included) consumes. The unrelated
  `frozen`s keep the old word: released standards and baselined ids are
  frozen (immutability), and image search still freezes a resolved path.

- **Changed:** hardware@3's `base.yaml` now practices the composition it
  ships (docs/design/composition.md Q3): the duplicated `part_of`,
  `satisfies`/`constrained_by` and `body: { on_change: invalidate }`
  declarations moved into the new `grouped`, `claims` and `invalidate_body`
  sets, and the shared `title` fields into `statement_title`
  (requirement/bound) and `named_title` (decision/test/component), with each
  type keeping its own wording through a doc-only patch. The resolved
  schema is byte-identical — the `test_hardware3_base_resolves_unchanged`
  oracle holds with the fixtures untouched — so nothing that hashes, seals
  or baselines an item can tell. Visible effects: the generated vocabulary
  page gains entries for the five new sets, and the vocabulary's "Included
  by" inference now matches a set's links and body and a field's semantic
  spec (doc may differ), instead of bare field-name supersets, so a set
  sharing a common field name no longer claims every type that has it.

- **`HASH_FORMAT` is 5: referenced image bytes are content.** Every local
  image an item's body references now contributes its resolved
  project-relative path and content digest to that item's content hash — the
  same digest already spliced into the published asset filename. Replacing an
  image's bytes therefore marks every item that references it changed, breaks
  the seal of a sealed entry that references it (`modified since it was
  sealed`), and shows up in `refdes audit`, instead of silently changing what
  a sealed or baselined record displays while its hash still verified. Items
  that reference no image have byte-identical hash payloads and are untouched
  by the bump, and baselines/seals recorded under earlier hash formats
  migrate by the usual carry-forward rule (an entry moves only when its
  content is provably unchanged under its own recorded definition); an image
  swap that predates an entry's first format-5 stamp or seal is undetectable
  and grandfathered, because the old record never stored an image digest.
  History snapshots are unchanged and still do not cover image bytes. URL
  images contribute nothing. Decides `docs/design/editor-image-upload.md`
  §15.6; details in `docs/change-tracking.md` and `docs/markdown.md`.

- **`refdes index` says what it prints** (docs/design/vocabulary-review.md
  P13, landed as P14 prescribes for a vague name: help text, not a new name).
  `--help` and the first line of its CLI-reference section no longer describe
  the command as "print items.json to stdout without rendering the site" --
  an artifact and a negation -- but as the machine-readable payload editor
  tooling reads: `title`, `version`, `coverage`, `types`, `items` (with their
  fields, links, backlinks, calcs, checks and `file:line`), `next_ids` and
  `diagnostics`, plus `boards`/`workspaces` for a project that declares those
  registries, `threads` for one that has any, and the
  `captured`/`edited_after_captured` pair for items in the captured-history
  store. No behaviour changed: same payload, same exit codes.

- **`HASH_FORMAT` is 6: inline calc spans are dependencies and arithmetic.**
  A cross-item reference inside an inline calc span (`V_in := DEC-001.V_in`,
  the whole right-hand side) is now a real dependency: `refdes build`
  evaluates the referenced item first (closing the slice-1 scheduler gap that
  ran spans ahead of their targets), its resolved key and resolved value
  enter the referencing item's content hash, and `refdes fetch` pins the
  `source()` keys a span names — so editing a referenced value marks the
  span's item stale, and editing a `source()` input moves its hash, exactly
  as a fenced calc line already did. The arithmetic of a span — its name, its
  right-hand side, and its unit assertion, never the author's written-out
  result — now feeds the baseline's narrow arithmetic probe (`calc_hash`), so
  an inline-only item finally gets a `calc_hash`, and an edit to a stored
  result can never masquerade as an arithmetic change. The two slice-1
  diagnostics that told span authors to move to the fence form are gone,
  because the fence is no longer required. An item with no triggered inline
  span has a byte-identical hash payload and is untouched by the bump; a span
  with only literal arithmetic keeps its old content hash (it gains only a
  probe, which content hashing never reads). Baselines and seals recorded
  under hash format 5 migrate by the usual carry-forward rule (an entry moves
  only when its content is provably unchanged under its own recorded
  definition), and a span's arithmetic change that predates its item's first
  format-6 stamp is undetectable and grandfathered, because the old record
  never stored a span probe. Rollout caveat for shared projects: the
  lockfile is rewritten whole by `refdes fetch`, and pre-slice-2 code does
  not discover a span's `source()` calls, so one `fetch` by a collaborator
  on the old code drops the `values:` pins a span names (recoverable -- a
  `fetch` on the new code re-pins them; until then the span does not
  evaluate: `refdes check` fails it with
  `source(...) has no locked value -- run 'refdes fetch --path ...'`, an
  error, not a stale-value warning). Everyone working in a project that
  pins span sources must be on this version before relying on those pins.
  Decides `docs/design/inline-calc.md` §3; details
  in `docs/math.md`, `docs/change-tracking.md`, and `docs/lifecycle.md`.

- Improved CLI start-up by building the pint unit registry lazily (on first calc) instead of at import. Commands that never evaluate units — `ls`, `schema`, `keys`, `id`, `init`, `new`, `revision`, `history`, `navis`, `index` — no longer pay for it: measured on this repo's own project, `refdes --version` 738 ms → 244 ms and `refdes schema` 789 ms → 272 ms (median of 7 runs); the first calc in a process pays the registry build (~220 ms: pint import + registry construction) once, and calc-heavy builds measured no net regression (docs-site build 3027 ms → 2539 ms). Rendered sites, item output, and unit diagnostics are byte-identical.

- Improved YAML parsing performance with libyaml while preserving existing parse results and error diagnostics.

- `refdes ls` free text now matches an item's **id** as well as its title and
  `tags:`, so `refdes ls REQ-SYS-001` finds that item instead of answering
  "no items match" — the query most people type right after `refdes id`
  prints one. Substring and case rules are the same as for title and tag
  matching, so a partial or lowercased id (`refdes ls req-sys-0`) works too;
  there is no exact-id-only mode. `ls --help` and the `ls` entry in
  `docs/cli-reference.md` now say the query matches the item's id, its title,
  `tags:` and `former_ids:`. The
  browser editor's free-text filter is unchanged.

- Improved build performance by reusing one markdown-it parser per thread instead of constructing a fresh one for every item, while preserving existing render results, image hashing, and error diagnostics. Model build for a 1600-item project drops from ~320 ms to ~132 ms; `refdes check` from ~372 ms to ~189 ms.

- The `navis.archive_corrupt` warning from any command that loads the
  Navis archive store now leads with the code:
  `navis.archive_corrupt: navis archive record is unreadable (...) -- it
  is skipped, not deleted; the rest of the store loads`. The code was
  already on the diagnostic and documented in `docs/cli-reference.md`,
  and the sibling `navis.archived_orphan` warning has always printed its
  code inline; the rendered line was the one place it went missing. The
  rest of the sentence is unchanged.

- The Navis guide (`docs/navis.md`) now covers the two browser surfaces
  that landed after it: a **served preview panel** section (the
  Archive/Restore buttons `refdes serve` adds over the API, the keyless
  row's absent button, the orphan's disabled Restore hint, the `--no-write`
  refusal, and the reload-on-click) and an **In the editor** section pointing
  at the editor's Navis panel. Both verified against a live `refdes serve`.

- `refdes navis ls` and `refdes navis all` now note on stderr when items
  with no `id:` yet were skipped by the scan
  (`note: N item(s) have no id yet and were not scanned -- run 'refdes
  id' to allocate them`), so a project whose only markers sit in
  not-yet-allocated items no longer reads as having no Navis at all.
  The listing on stdout and the exit codes are unchanged.

- A `fields:` entry in an item's `on_change:` mapping that names a field
  the item's type does not declare used to load clean and do nothing. It
  is now an error naming the field and the type's declared fields, and
  the entry is dropped — the same posture as the existing
  `on_change: unknown key` diagnostic.

- CI runs the test suite in parallel with pytest-xdist; install it with the `dev` extra to use the same parallel test command locally.

- A cited `.pdf` is no longer reported as "no source reader for '.pdf'
  files": it has a reader now, registered only when the optional `refdes[pdf]`
  extra is installed, and without it the refusal names the install
  (`pip install refdes[pdf]`) in the same words a `section:` citation already
  got. A `source()` line naming a PDF therefore fails with a different, more
  specific error — the pdf reader does not extract values, because a PDF value
  is picked by a human from a page's candidates and re-extracted from the quoted
  row — instead of the registry's "no reader for this file type". Nothing is
  pinned either way, and no number is invented.
- The optional `refdes[pdf]` extra now asks for `pypdf>=6.19` rather than
  `pypdf>=4.0`. Before 6.19, pypdf reported a zeroed text position for most of
  a page's text runs, so a datasheet table could not be laid out at all. An
  existing install is unaffected — `section:` resolution works on every version —
  and a page read on an older pypdf is refused with the version and the fix
  rather than drawn with its rows in the wrong place.

- Change an item ID whose prefix does not match its declared/type prefix from a build-blocking error to a visible warning. Surrogate keys now carry internal identity; the warning remains useful for human-readable IDs and external citations.

- A refused write is now announced with one sentence in both of the shapes it
  arrives in. Commands that print diagnostics said
  `could not write this file (read-only tree?); run with --no-write to silence
  this`, one line per refused file; commands that print only their own output
  (`ls`, `index`, `audit`, the `history` commands) had a separate summary line
  that named the same files in a near-copy of that wording — so a CI log filter
  written against the first silently missed every command in the second group.
  The summary line is now built from the same
  `refdes.model.read_only_refusal()` the per-file diagnostics use, and both
  shapes carry that sentence byte for byte. The split between them is
  unchanged: a command that reports still prints one line per file and no
  summary, and a command that does not still prints one summary and no
  per-file lines, so neither shape is ever printed twice in a run.

  If you filter refdes output for read-only refusals, match on
  `(read-only tree?)`. It is the one string every read-only refusal carries,
  including the ones that name a destination you asked for
  (`revision`/`release` baseline stamps, `history capture`, and a
  `revise`/`calc-rewrite` carry-forward), which put the path before it and so
  do not contain the longer `could not write this file (read-only tree?)`.
  That longer string still works and is the more precise filter if you only
  care about load-time writes. `build`'s refusal for the site output directory
  is deliberately outside both: it reports the operating system's own reason,
  because that write can be refused for reasons that have nothing to do with a
  read-only tree.

  Exit codes, the per-file/summary split, and every other word of these
  messages are unchanged. `docs/cli-reference.md` documents both shapes
  verbatim, under "Matching a read-only refusal in a log".

- **`refdes revise` is now `refdes rename`** (docs/design/vocabulary-review.md
  P12). `revise` and `revision` are two letters apart and do unrelated things,
  and what the command applies has always been an explicit old->new vocabulary
  mapping (type names, scoped field names, link verb names, id prefixes) to
  every item file -- a rename. `refdes revise …` keeps working until the next
  minor release with identical behaviour and exit codes, printing one line to
  stderr naming the new name; stdout is untouched, so a script reading the
  command's report sees the same bytes either way. A `--dry-run` plan is the
  same either way too, except for the surrogate keys it mints to show the plan
  with, which are drawn per run and so differ between any two runs. The old
  name is gone from `refdes --help`, usage line included. Error and help text
  that named the command now says `rename` -- the retired name survives only
  in the alias's own note and in argparse's unknown-subcommand choice list,
  which reflects what still parses; the engine module is still
  `src/refdes/revise.py`.

- **Prefix renames no longer rewrite bare references, and no longer touch the id ledger** (docs/design/keys.md §4). `refdes revise`/`standard upgrade` now run the same key maintenance every writable command performs (mint keys, expand `links:`/`checks: against:` to `DISPLAY@key` composites, freeze `follows:`) inside the rename's own transaction, and refuse with file:line if a structured reference to an affected id is still bare afterwards -- rewriting bare text is what surrogate keys made unnecessary. A `--dry-run` simulates the whole run -- key pipeline, rename, and post-rename display-half refresh -- on a throwaway copy of the tree, and its changed-file list and per-line report match what the real run writes, file for file. `.refdes/ids.yaml` is left alone: burned/allocated history is a fact about the past, not current vocabulary. Baseline and seal records keep their stamp-time record keys across a rename (only the hash moves). `former-ids propose` on a baseline that carries surrogate keys now returns exact key-proven matches ("exact match (surrogate key)") instead of similarity scores; similarity scoring remains for legacy keyless baselines.

- `refdes serve` preview rebuilds and repeat `refdes build` runs no longer
  pay the Jinja template compiles on every render: one Environment is now
  reused per process (keyed to the template directory and its compile
  options, with auto-reload kept, so an edited template recompiles on the
  next render exactly as before). Measured on a 200-item generated site with
  the preview manager (load ~8, median of 5): rebuild 450 ms -> 100 ms
  (12 template compiles -> 0 after the first render). Output is
  byte-identical (repo site, docs-site, and the generated site, diffed tree
  against the pre-change build).

- `refdes serve` now treats project images as build inputs. Every file under a
  directory your `site.assets:` list declares joins the watched set and the
  content revision alongside the config files, item and page sources,
  `.refdes/` state, and imported artifacts — the whole directory, not the
  subset some document currently references, because a bare `<img src>` is a
  query over those directories: adding a file can retire a does-not-exist or
  ambiguous-name build error and deleting one can raise it. Adding, replacing,
  or deleting such a file therefore moves the revision and rebuilds the
  preview, where before it did neither and an author would save and see
  nothing. Files outside every declared asset directory are still not inputs,
  a touch that changes no bytes is still not a change, and the per-tick cost
  stays a `(mtime, size)` stat — content is hashed only once that differs.
  Declared directories that do not exist are skipped, as the build skips them.
  Decided by Jared 2026-09-25 (`docs/design/editor-image-upload.md` 15.1).

- `refdes standard upgrade --no-write` now reports the plan and exits 0,
  like every other command with a `--dry-run`, instead of refusing the
  command with exit 2. The refusal justified itself by the command having
  no `--dry-run` to point at; it has one now, so `--no-write` selects it.
  `refdes standard upgrade --dry-run` has the same effect explicitly.
  Commands that fundamentally write (`fetch`, `init`, `standard
  add-preset`, `history capture`, and the rest) still refuse under
  `--no-write` exactly as before.

- No visible change. The generated site's stylesheet gained a design-token
  layer: the repeated literals finding 34 counted — font stacks, font sizes,
  font weights, spacing values and border radii — are now `var()` references
  to a single `:root` token block (`--sans`, `--text-*`, `--leading-body`,
  `--weight-*`, `--space-N` (exactly N px), `--radius-*`). Every existing
  colour token is untouched. This is the token-layer step of the theming
  plan, shipped as a provable no-op: `tests/test_style_tokens.py` resolves
  every `var()` back to its literal and asserts the resolved declarations
  match the pre-refactor stylesheet byte-for-value, so every page renders
  exactly as before. No themes, no `site:` keys, no new files in the output.

- **`refdes thread`'s derived block is grouped and re-ordered (living
  notes H7c, owner decisions 2026-10-11).** The rows of the
  `Derived (auto clears when fixed)` block now print under one small
  heading per kind that has rows (`Coverage:`, `Blocked:`,
  `Failing checks:`, `Citations:` — verdict/fork kinds cannot appear in a
  per-thread block), and a row's kind column is gone: the heading names
  the kind, the row is just `ref  detail`. The kind order is the one
  order `refdes work` uses — coverage, verdict, blocked, check, citation,
  fork, kept in a single shared constant — which for this command visibly
  means `Blocked:` now prints **before** `Failing checks:`. A kind with
  no rows prints no heading; a wholly empty block still prints `(none)`.
  `--json` and the `index` payload keep their exact **shape** — grouping
  and the ref-only rendering are presentation, not structure — but their
  derived arrays follow the one shared **order**: e.g. `blocked` rows now
  precede `check` rows where the pre-H7c listing had them the other way
  round (`refdes thread --json` and `index`'s `threads[].derived` both
  carry it; pinned by a test).

- The VS Code extension now carries the Marketplace Preview badge
  (`"preview": true` in `editors/vscode/package.json`) and its README opens
  with a Beta note: the Navis view is verified by automated tests against
  `refdes serve` but not yet by hand in a VS Code window.

### Fixed

- In the browser editor, saving a keyed item failed: `POST
  /api/item/<handle>/edit` answered `refused: no item '<key>' in this file`
  for exactly the handle `GET /api/items` hands the browser (the surrogate
  key), so opening a keyed item worked and saving it did not. The read side
  resolves an item by every spelling the model carries; the write side
  handed the raw request spelling to the patcher, which matches the file's
  own `id:`-first refs. The patcher now matches any plain-scalar identity
  spelling the file holds for the item -- `id:` and `key:` alike -- at both
  the apply and the conflict-draft plan, so the key the list shows is the
  key the save accepts, for YAML-list items and Markdown front matter
  alike. A spelling that names two items (a hand-authored `key:` equal to a
  sibling `id:`) is refused, never guessed, and keyless items keep their
  provisional `~file:line` handle refused at the patch, as before.
- An image whose filename carries an `&` (`![board](a&b.png)` beside a real
  `a&b.png`) resolved two ways at once: the content-hash pass read the
  markdown-it token src -- the authored spelling the file is named in --
  while the render pass resolved the *HTML-escaped* src from the rendered
  page (`a&amp;b.png`), named no file, and reported a build error for an
  image its own hash had already recorded, publishing no copy. The render
  pass now decodes exactly the attribute entities markdown-it's escaper
  emits (`build.image_src_from_html`, the exact inverse of its `escapeHtml`,
  re-escaping on the rewrite), so both passes -- and the editor's preview
  provenance and upload-capture checks, which compare the same recorded src
  -- resolve one canonical spelling. Percent-escapes are not decoded:
  `figures/thermal%20curve.png` misses the filesystem exactly as documented,
  and the image picker now offers `&` names because the build can now honor
  them. Content hashes are unchanged (the hash pass always read the
  canonical spelling).
- `calc` build diagnostics (errors and warnings) always pointed at the
  item's front-matter line, never at the assignment that actually caused
  them -- unhelpful the moment an item had more than one `calc` block or
  more than one line in a block. `CalcLine`/`items.json` now carry each
  assignment's absolute source line (`Item.body_line`, computed from the
  closing front-matter fence for a markdown item; `None` for a list file's
  `body:` key, which has no cheap per-line position without deeper
  YAML-loader surgery, so its calc diagnostics still fall back to the
  item's own line). The VS Code extension's inline decorations had the same
  problem one level up: they matched a calc result to a line by name alone
  (`Array.find`), so two lines assigning the same name always decorated
  both with the *first* one's result. They now match by source line
  instead.
- The generated `.refdes/schema.json` had no branch for `section:` marker
  entries, so a YAML list file using them -- valid, and accepted by `refdes
  check` -- failed to validate against its own schema in any editor
  (`missing property "text"`, `matches multiple schemas`). Added a
  `section_marker` branch to the list file's `items:` `oneOf`, mirroring
  `_only_key()`'s own rule that a marker's one real key is `section`.
  Scoped to list files: a markdown section marker is a bare fenced block,
  not front matter, so there was never a bare-item schema to fix.
- A file's `defaults:` merged onto every item unconditionally, including one
  that overrode `type:` -- so a value only valid for the file's typical type
  (e.g. `status: active`, a `requirement`/`bound` vocabulary) could fail
  validation against a different type's own vocabulary on an item that never
  wrote that value itself, with the error reported identically to one the
  item actually typed. Items now carry which of their field values came from
  `defaults:` rather than their own keys; a failure on one of them now says
  so explicitly and points at the `defaults:` block's own line instead of
  the item's.
- The calc lexer rejected a prefixed non-ASCII unit: its unit pattern only
  admitted `Ω`, `µ`/`μ`, and `°` in the leading character class, so `kΩ`
  and `MΩ` -- with the prefix in front -- failed to parse while a bare `Ω`
  worked, and `%` was reachable only through the tolerance pre-parse, so a
  bare percent (`85 %`) failed as a raw syntax error with no hint. The
  non-ASCII unit characters are now legal anywhere in a unit segment, and
  `%` reads as its own percent-quantity alternative. A declaration that
  fails to parse now also names the expression that failed, not just the
  parser's message.
- A citation's recorded `page:` went nowhere: it was stored and printed in
  the table cell but never reached the link. A citation carrying a page
  number now appends `#page=N` (the standard PDF fragment) to both the
  remote citation's href and the vendored "local copy" href.
- Jinja autoescaping was silently disabled project-wide and is now actually
  on. It was enabled via `select_autoescape(["html"])`, which matches a
  template's name by suffix -- and every template here is named
  `*.html.j2`, ending in `.j2`, so the callback returned `False` for all
  of them and no output was ever escaped; author-controlled YAML reached
  HTML attributes raw. The templates already marked every intentional
  raw-markup site `| safe`, which is what enabling escaping gives back.
- The preview-data JSON embedded in each rendered page could be broken out
  of its `<script id="preview-data">` element: `json.dumps` doesn't escape
  `<` or `>`, so an item title containing `</script>` closed the element
  at parse time and turned the rest of the title into live markup. `<`
  and `>` are now escaped (`\u003c`/`\u003e`) at dump time -- valid JSON
  escapes that `JSON.parse` decodes back to the original characters, so
  the payload value is unchanged.
- **Calc-table DOM anchors could repeat on one page.** Block names are
  unique per item, not per project, so on `document.html` and its
  board/workspace copies two items both naming their block `losses` put
  `id="calc-losses"` in one DOM twice, and so did two `{{calcblock}}`
  directives naming the same block of two different items on a page. At the
  one seam every page is written through, each later repeat of a generated
  calc-table anchor now moves to a `-2`, `-3`… suffix chosen to avoid every
  id the page already carries (a third item may genuinely own a block
  `losses-2`). Item pages are byte-identical: the owner's own page keeps the
  bare `#calc-<name>`, `#calc:` hrefs carry the owner's page name, and every
  published cross-reference and deep link resolves exactly where it did
  before.

- `serve` accept (#182): the source-value picker's accept used to write
  `.refdes/citations.yaml` *before* the candidate gate and restore the
  previous bytes on every refusal. That window runs both ways: a
  cooperating accept of the same key landing inside it makes this
  operation's write a byte-identical no-op, and the loser's rollback
  restores the pre-accept file -- erasing the winner's adopted pin from
  under the body that names it; and a cooperating accept can gate over a
  pin this one then rolls back, deleting it from under a landed body.
  Both leave a tree naming an unpinned pair, which is not §4's inert
  residue: `refdes check` fails the project. No predicate on the
  restore side can tell the erasing case from the one that requires the
  restore -- at refusal time the disk is byte-identical in both worlds.
  The fix is structural: the lockfile bytes are staged in memory, the
  gate judges the candidate through the loader's new `lockfile_overlay`
  (read-only window), and the pair -- lockfile then body -- lands in the
  save's final section, behind the revision check, in one section of the
  project's cross-process write lock. A cooperating writer that moved the
  lockfile during the gate is re-staged from, under fetch's own policy,
  not restored over; if the moved file already pins this accept's pair
  at the values this accept read it stands untouched -- writing bytes
  staged before the writer landed would erase the writer's own pins --
  and only the body lands; a pair pinned at a *different* value, or a
  key the landing's re-extraction reads at one, is a refusal -- the gate
  judged the body against the values this accept read, and landing over
  others lands a tree the gate never judged. The restore that
  remains runs inside the same section as the write it undoes. Proven with
  deterministic interleavings in `tests/test_serve_sources_accept.py` and
  the rewritten topology proof in
  `tests/test_citations_lockfile_locking.py`.

- Docs: `AGENTS.md` said `refdes-schema.yaml` holds the project's own
  `types:`/`link_types:`/`field_sets:` overlay. That key was renamed to
  `sets:` when sets widened beyond fields, and leaving `field_sets:` behind is
  now a hard error that names the replacement; the same paragraph already
  carries a note of that kind for a `types:` left in `refdes-project.yaml`, so
  it now reads `sets:` and says the same about the old name.

- `AGENTS.md` no longer claims the surrogate-key corruption lint,
  `refdes keys adopt`, the display-half refresh-on-rename, and the
  `revise.py`/`former_ids.py` cleanup are "still design only" -- all four
  shipped (the lint in `keys.malformed_key_message()`/`keys.validate()` and
  `build.resolve_links`, adopt in `cli.cmd_keys_adopt` over `adopt.py`, the
  refresh in `links._planned_target`, and the cleanup leaving no
  `_rewrite_reference_ids`/`_relabel_ledger`/`_restore_ledger` or
  burned-prefix check behind, with `_rename_prefix` kept on purpose as the
  id/prefix-line helper). The paragraph now says the keys design is fully
  landed and points at `docs/design/keys.md`'s implementation-status
  paragraph as the record; the `Item.links` vs `Item.resolved_links`
  warning it carries is unchanged.

- History: a command that records a history event (a thread capture, a
  revision, a legacy-seal write) onto an edge whose event file already
  exists but is corrupt — one stray non-UTF-8 byte, or YAML that does
  not parse — now fails with the store's usual loud `HistoryError`
  naming the file, instead of crashing with a raw `UnicodeDecodeError`
  or YAML parser traceback. The event *reader* took this path for a
  malformed record; this was the same open-and-parse in the append path
  with no wrap at all, so one corrupt file crashed the command over one
  stray byte.

- The append-only violation error names the command to run: it now reads
  `or run with refdes build --reseal ...` rather than a bare `--reseal`. The
  same error is printed by `refdes check`, which has no `--reseal` flag, so
  following the advice on the command that printed it produced a usage dump
  and exit 2. The deletion half of the same error had the identical defect and
  is fixed with it; a board-scoped violation still names
  `refdes build --reseal <board>`.

- `serve`: an edit save no longer has a window in which a file that
  moved after the revision check is written over. The check of the
  edited file and of the citations lockfile is now consumed by the
  write itself: the replace compares the destination against the
  expected revision at the instant it reads the bytes it is replacing,
  so a file that moved between the last check and that read lands
  nowhere: the save returns a 409 conflict naming the file, the
  entry pins are restored, and the file keeps the bytes that moved it
  into place (a refused lockfile landing answers 422, as every refusal
  does). The guarantee is against writers that take the project's
  write lock (every `refdes` command and every serve save); a writer
  that bypasses the lock can still land in the last instant between
  the replace's read and its `os.replace` -- no check-and-replace on
  a plain file closes that, and this does not claim to.

- Atomic writes: a file created *new* by the shared atomic-write helper
  (`textio.atomic_write_text`) now lands at the umask default a plain write
  gives it — 0644 under umask 022, 0664 under 002 — instead of the private
  0600 its temp file was created with. A rewrite has always carried the
  existing file's mode over, but with no earlier file there was nothing to
  carry: `refdes id` in a fresh project wrote `.refdes/ids.yaml` at 0600
  beside a 0644 `.refdes/schema.json`, and a group-shared tree (umask 002)
  got an id ledger the group could not read. Same fix as the seal file
  (PERM-OWNER-001) on the helper every id/preset/rename write shares; the
  temp is now created `O_CREAT | O_EXCL` at 0666 so the kernel applies the
  umask, and no caller of the helper creates a file it intends to be
  private (the serve token file, which does, writes through its own path
  and keeps its 0600).

- `refdes audit` no longer calls a deleted kept copy `kept`. Reproduced by
  fetching a remote citation declared `keep_copy: true`, deleting
  `.refdes/copies/<sha256>.pdf`, and running `refdes audit`: the citation line
  read `cache_missing  kept  cited by CMP-PWR-001`. `cache_missing` was right —
  it is what `citations._resolve` sets precisely because the blob is not a file
  (`src/refdes/citations.py:995-1001`) — but `kept` is this project's word for
  *pinned with the bytes kept at `.refdes/copies/<sha256><ext>`*, and there
  were no bytes. The two columns contradicted each other, which
  `docs/cli-reference.md`'s audit section explicitly promises they never do.
  Such a row now reads `no copy`. The new pin word exists only for
  `state == "cache_missing"`; `unpinned`, `ok  hash-only`, `ok  kept` and
  `hash_mismatch  kept` (the blob *is* there; the state column is what says its
  bytes are wrong) are unchanged. The state column is untouched, so the
  release gate's `missing_kept_copies` rule — which filters on
  `state == "cache_missing"` (`src/refdes/lifecycle.py:577-585`) — still blocks
  a release and still names the item; that is now pinned by a test in
  `tests/test_lifecycle.py` alongside the new assertion in
  `tests/test_citations.py`. `docs/cli-reference.md` documents the fourth pin
  word and the `fetch --path` remedy.

- The docs no longer claim a hash-only remote citation's sha256 was checked.
  `docs/output.md`'s `state` table defined `"ok"` as "Resolved — hash on file",
  and `docs/cli-reference.md`'s audit section glossed `state` as "what
  verification found" — so an `audit` row reading `ok  hash-only  cited by
  CMP-PWR-001` said, in two places at once, that a comparison had happened. For
  a remote citation pinned with `keep_copy: false` nothing is on file to compare
  against: `check`, `build` and `build --require-citations` all exit 0 on a
  lockfile whose pinned digest is wrong, and only `refdes check --refresh`,
  which re-downloads, reports the drift and exits 1. That silence is by design
  and is unchanged. The `ok` row now says what was actually done — a local or
  kept citation's sha256 was compared against the bytes on disk, a hash-only
  one has no bytes here to compare and its sha256 is recorded, not verified,
  until `refdes check --refresh` — and the sentence under the table no longer
  says `ok` alone claims the sha256 is right. Pinned by
  `tests/test_audit_hash_only_wording.py`.

- `refdes audit`'s `pages unchecked` row now covers every record that has no
  page count, not only the records with a *recorded* count failure. The run-6a
  fix for F1 made a row honest when the lockfile carried a `page_count_error:`
  or a count not tied to the pinned bytes; a record with no count at all — the
  shape a plain `refdes fetch` leaves for a plain-text datasheet cited with
  `page:`, and the shape a PDF has before any count — still printed the
  byte-identical `ok  hash-only  cited by CMP-PWR-001` row (run-7 finding
  F13). Such a row now reads `pages unchecked` with the reason the record
  supports: a document that is not a PDF has no page count for any command to
  record; a PDF with no count on record yet is counted by a plain
  `refdes fetch --path <path>`. The finding's heading names both commands, so
  `check` gains the matching half: a document that is not a PDF and a remote
  pin kept hash-only — the two states no plain fetch can fill — are warned
  about by name, and the one silence `check` keeps is the state its own next
  fetch repairs (a PDF whose bytes are on the machine with no count recorded
  yet). A trusted `page_count: 0` is a count, not an absence: a cited page
  past it is `check`'s out-of-range warning to give. Pinned in
  `tests/test_run7_f13_f14_f16.py`.

- `refdes audit` no longer prints `ok` for a citation whose pages could not be
  counted. A `hash-only` row's state column is a statement about the pin, and
  the lockfile knows one more thing than the pin does: whether the document's
  pages could be counted at all, which is what every cited `page:` is compared
  against. Three different outcomes printed the identical
  `ok  hash-only  cited by CMP-001` row — a document whose 8 pages were
  counted, a download too large to open, and a file that is not a PDF at all —
  while `refdes check` warned about the last two. `audit` never mentioned the
  `page_count_error:` the lockfile already held, so the command a release
  reviewer runs claimed a check that had not happened (run-5 gate finding F1).
  Such a row now reads `pages unchecked`, with the recorded reason on the line
  below it:

  ```
  Citations:
    http://127.0.0.1:8899/bad.pdf
      pages unchecked hash-only  cited by CMP-001
        the pages could not be counted, so no cited page number was checked:
        counting a document's pages failed: pypdf could not read the PDF:
        Stream has ended unexpectedly (EOF marker not found)
  ```

  Nothing else moves. The `state` field each citation carries in the built
  `items.json`, and the `state` table in `docs/output.md`, are untouched, because
  the release gate's `missing_kept_copies` rule filters on
  `state == "cache_missing"` (`src/refdes/lifecycle.py`) and this is a report, not
  a gate. A pin whose count *is* on record keeps its `ok` even when a cited page
  is out of range: that page is a separate warning `check` already gives, and the
  pin itself is genuinely fine.

  Only a citation that actually cites a `page:` is reported this way, which is
  what makes `audit` agree with `check` rather than overtake it: `check`
  reports an uncountable document once per cited `page:` and never reaches the
  count for a citation without one. Rows are grouped by path, so one row can
  cover both — and on that row the `cited by` column now names only the citers
  whose page number went unchecked. A citation sharing the path without citing a
  page is named on the line below, with the fact it alone has, rather than being
  named under a sentence about page numbers it never claimed:

  ```
  Citations:
    http://127.0.0.1:8899/bad.pdf
      pages unchecked hash-only  cited by CMP-001
        the pages could not be counted, so no cited page number was checked:
        counting a document's pages failed: pypdf could not read the PDF:
        Stream has ended unexpectedly (EOF marker not found)
        CMP-003 cites this path without a page number, so nothing of its own
        went unchecked
  ```

  The lockfile cannot decide any of that by itself — `fetch` writes the failed
  count against the *path*, so it outlives the `page:` that caused it, and an
  author who deletes the `page:` from the item has a record left over that no
  citation refers to any more. The state column is one character wider, because
  `pages unchecked` is longer than every state it replaces and a second column
  that starts one space along on one row of a report reads as a different column.

- **`refdes audit`'s accepted-reseal rows no longer leak the `[unboarded]`
  placeholder.** In a project with no `boards:` registry the row read
  `LOG-001 [unboarded] 2026-10-01T06:31:53+00:00 edit`; every other section of
  the report shows an absent board by leaving it out, so this one now does
  too (`LOG-001 2026-10-01T06:31:53+00:00 edit`). A declared board still shows,
  bracketed as before. Nothing is recorded differently: the seal file is
  unchanged.
- **The surrogate key in that section is now labelled.** The bare `key
  5770ky4fphv` line reads as a named field (`item key …`) and the section
  says what the key is for, because a row's id is the label as it stood when
  the event happened: a renumbering splits one entry's history across two ids,
  and the key is the only thing that ties them back together (it is also the
  half of `refdes keys restore ID@KEY` that proves which item you mean).

- Baseline comparisons no longer report un-migratable older-format entries as
  `changed`. An entry whose stored hash doesn't match the item under its own
  recorded hash format proves only that refdes *can't tell* whether the content
  moved or just the hash definition — `refdes audit` now lists those ids on an
  `uncomparable N` line instead of folding them into `changed` (and never
  counts them as unchanged), and `refdes revision`/`refdes release` name them
  in the conflict output when re-stamping an existing name. Projects with no
  such entries see byte-identical output. What to do with one: review the
  item's content, then stamp a new baseline.

- `refdes audit` no longer calls an unpinned citation `hash-only`. A citation
  line reads `<state>  <pin>  cited by <items>`, and for a never-fetched path
  the two columns contradicted each other: `unpinned  hash-only  cited by
  CMP-001` — reproduced by running `refdes audit` against a project citing an
  unfetched URL. "hash-only" is this project's established word for *pinned by
  sha256 with no kept copy* (`docs/markdown.md`, "Pinning vs. keeping a copy"),
  and an unpinned citation has no hash at all: `record is None` returns before
  `kept_copy` is ever read (`src/refdes/citations.py:841-851`), so the old line
  was not merely opaque, it was wrong. Unpinned rows now read `no pin`; pinned
  rows keep their existing words exactly (`hash-only`, `kept`), so anything
  parsing the pinned case is unaffected. Nothing outside the new tests reads
  that column: `git grep -n "hash-only" -- tests editors docs-site` finds only
  docstrings and the new assertions, and the site's own Copy column
  (`src/refdes/templates/references.html.j2:42`) renders a separately labelled
  table rather than this line, so it is left alone here — noted as follow-up
  in `in-prog-logs/run2-lower-severity-polish.txt`.
  `docs/cli-reference.md`'s audit sample was updated to match and now spells out
  both columns and all five states, since nothing in the docs explained the
  pair before (`docs/cli-reference.md`, "Citations").

- Nine `Status:` lines in `docs/design/backlog.md` said work that has since
  shipped had not started, and the file's header pinned itself to a commit
  220 merges back. Corrected against the tree, each with its evidence: the
  browser editor (`src/refdes/serve/` ships, and `refdes serve` is
  registered); the thread model (`threads.md` is at "Phase 3a implemented",
  with `chains.py` landed); CSV source values (`sources.py` is a reader, and
  the `calc-sources.md` design is Reviewed — xlsx remains outstanding);
  board `includes:` (`boards.py` resolves it, with display and count kept
  deliberately separate); the CLI enumeration (which was short `serve`,
  `keys`, `calc-rewrite` and `history`); theming (`theme.py` and
  `contrast.py` shipped, in the three steps the finding ordered); the
  hand-drawn link diagram, which was deleted rather than fixed, leaving the
  generated vocabulary page; and GitHub Pages, which is live and green —
  `has_pages: true`, `"status": "built"`. Two further errors corrected while
  verifying: the theming entry's stylesheet survey described the
  pre-theming `style.css` in the present tense, and a `docs/links.md` line
  pointer had drifted.
- `docs/design/calc-sources.md` wrote its headline example in the retired
  `eff : 1 = source(...)` spelling, which the colon-unit retirement makes a
  build error — the design doc's own example would have failed its own build.
  Rewritten to the current pipe-unit form, matching what the rest of the
  document and `docs/math.md` already use.

- `[[ID#calc]]` — the calc anchor with the name left off — is now hinted
  where it is reported (finding R9-F4 of the run-9 release-gate
  simulation). It was read as a field reference and warned "names field
  'calc', which type ... does not declare", which is true and does not say
  what to type: the anchor spelling is `[[ID#calc:<name>]]`. The warning
  now ends with "did you mean #calc:<name>?" — naming the blocks the target
  has when it has them, and pointing at `id="..."` on the fence when its
  blocks have none. An item that computes nothing gets no hint (there is no
  anchor for it to name), and every other field miss keeps its plain
  sentence. Level and posture are untouched: a fragment miss stays a warning
  that renders the reference's own text, never an error.

- In a project that has run `refdes keys adopt`, re-stamping an existing
  revision/release name with byte-identical content is now recognized as an
  unchanged no-op instead of falsely reporting "different content" and writing
  nothing.

- A `blocked_by:` diamond is no longer reported as a `blocked_by cycle:`
  error. Two paths reaching the same blocker (e.g. X blocked by both A and
  B, with A also blocked by B) is a reconvergence, not a cycle; only an
  edge closing back on a node already on the walk's own path is one. Real
  cycles (self-loops included) still stop the build with the full path.

- Key board and workspace membership drift by immutable surrogate after `refdes keys adopt`, so renamed items retain their membership history, rename-plus-move changes still warn, deleted memberships are pruned on writable builds, and legacy manifests remain compatible.

- Speed up board and workspace membership drift checks on built projects. The
  verifier now indexes orphaned surrogate-keyed entries once per section while
  preserving their first-match order and the legacy display-id lookup. On a
  3,624-item synthetic project with a scalar membership manifest, `check` fell
  from 6.28s to 0.72s; coverage and membership diagnostics stayed unchanged.

- `refdes build` crashed with an unhandled `TypeError` on a calc line that left
  the reals, instead of reporting a calc error. `v = sqrt(-1)` in a ```calc fence
  is the reported case: pint answers a negative argument with a *complex*
  Quantity rather than raising, so evaluation succeeded, the value was recorded,
  and the build then died inside the formatter with `float() argument must be a
  string or a real number, not 'complex'` — a traceback naming no file, no line,
  and no square root. Every other route out of the reals is now a diagnostic on
  the line that asked for it, in the same shape as any other calc error, and the
  build reports and exits 1 as usual: `sqrt()` of a negative value, `ln()` or
  `log10()` of zero or a negative value, an `exp()` that overflows a float, and a
  fractional power of a negative (which used to raise a bare
  `TypeError: '<' not supported between instances of 'complex' and 'complex'` from
  the interval comparison). The domain is checked on every corner of a tolerance
  range, not just the nominal value: `5 ± 6` is `[-1, 11]`, so `sqrt(v)` is now
  rejected on its low bound instead of crashing in `format_bounds`. Formatting a
  value the evaluator already accepted is now guarded at the same place, so a
  failure there is reported on its line rather than aborting the command.

- `refdes calc-rewrite` refused the one line its own build error points it at.
  `check` reports `a tolerance belongs on the right-hand side ... write
  'P = V * I ± 10% | W'; run 'refdes calc-rewrite'`, and running
  `calc-rewrite` on that project failed with `was '' in unit 'W ± 10%', now
  evaluates to '14.4 W' in unit 'W' -- a rewrite must not change what a calc
  computes`. The transactional guard is supposed to skip a line that never
  computed (there is no before-picture to protect), but that skip read
  `result is None` while `CalcLine.result` is a `str` that build.py only
  assigns when a value exists — so an unevaluated line holds the default `""`
  and fell through to the comparison. Both halves of the reported difference
  were artefacts of the line never having computed. The tolerance line is now
  rewritten to exactly the form the build error names, and the post-rewrite
  validation still refuses the whole operation if the rewritten line does not
  compute. A line that *did* compute before is still guarded: a rewrite that
  would change its value still rolls everything back.

- Docs: `docs/design/candidate-parts.md` §7.3's fence now shows a loadable
  item file. Relabelled `markdown` by the #188 follow-ups, it still opened
  straight on `id:` with no leading delimiter, so the whole-file example it
  presents -- front matter, `---`, body prose -- is one the loader refuses:
  pasted into a project as authored, `refdes check` reported
  `items/power/decision.md:1 — no YAML front-matter (file must start with
  '---')` (reproduced in a scratch project built from the §7 fences). With
  the opening `---` restored, the whole worked example -- §7.1's bounds
  (wrapped into the mapping form a list file on disk must have), §7.2's
  candidates as-authored, and this decision as-authored -- checks with exit
  0 after `refdes fetch`, and the decision's `selects:` silences exactly the
  "nothing selects it" warning §7.4 says it silences. `tests/
  test_candidate_parts_doc.py` now extracts that fence too and runs it
  through `parse.parse_markdown_file`.
- Docs: §6.1's second yaml block -- one component entry after the winner's
  `status:` edit -- is now named for what it is: a fragment of the file's
  `items:` list, not a whole file (it is a bare top-level sequence, which no
  list file on disk may be). Same paragraph's `parse.py:601-627` citation had
  drifted off the code it named (that range is now `_resolve_section_marker`);
  it names `parse_list_file` and what it does instead. §6.4's skeleton is now
  labelled as the abridged sketch it is: everything through `- id:` is what
  `refdes new component --list` prints (verified by running it), while below
  that the real output lists every field the type declares with its `#`
  hints and comments the optionals out -- `part_number:` bare in the sketch,
  `# part_number:  # text` in the output.

- Docs: `docs/design/candidate-parts.md` §7.2's fixture now checks clean.
  Each `source("datasheets/<part>.csv", ...)` line named a CSV no `citations:`
  entry cited, and a `source()` may only name a path the *same item* cites
  (`citations.authorize_source_path`, docs/design/calc-sources.md §1), so
  `refdes check` on a project built from the fences reported one error per
  source line (6, reproduced) plus its cascades. The three items now each
  cite their own CSV, and `keep_copy: true` is off the local datasheet PDF --
  on a local path it is itself reported as "meaningless -- a local file is
  already local". A scratch project built verbatim from the §7 fences now
  checks with exit 0 and zero errors after `refdes fetch` (the §7.2 prose
  names that step). Two smaller honesty fixes in the same file: §7.3's fence
  is labelled `markdown`, not `yaml` (it contains a bare `---` separator and
  body prose -- `yaml.safe_load` on it raises ComposerError), and the §6.4
  skeleton doc-test -- whose docstring claimed it pinned "the same shape
  `scaffold.new_list_text` actually emits" without ever calling the
  generator -- now makes that comparison at the level it is true (both parse
  as the `defaults:` + `items:` mapping form, the `defaults:` blocks are
  equal, and the generated text itself loads), with the docstring saying what
  is deliberately not compared (the sketch drops the generator's per-field
  hint comments and shows one optional field bare).

- Docs: the list-file examples in `docs/design/candidate-parts.md` — the
  layout §6.1 recommends, the `refdes new --list` skeleton §6.4 prints, and
  the §7.2 worked-example `items/power/candidates.yaml` — were written as
  `defaults:` plus a bare top-level sequence. A list file is a mapping with
  a `defaults:` and an `items:` key (`parse_list_file`; that is also the
  shape `docs/authoring.md` shows and `scaffold.new_list_text` emits), and
  the sketched shape is not even valid YAML: each example failed
  `refdes check` with `invalid YAML … expected <block end>, but found '-'`
  at exit 1, so the recommended layout and the skeleton the flag generates
  were files no project could load. The three examples now use the mapping
  form, and §7.2's per-entry `---`-then-fenced-`calc` spelling became the
  list-file body it describes — a `body: |` block scalar carrying the calc
  block (docs/authoring.md §Bodies in list files). Pinned by
  `tests/test_candidate_parts_doc.py`.

- `{{cascade}}`'s `from=` now accepts a `DISPLAY-ID@key` composite and
  resolves it by its key half, the way `{{calcblock}}`'s `item=` already
  did. A composite whose label had gone stale reported "does not exist"
  and failed the build; it now walks from the item the key names.

- `refdes check --board NAME` showed a diagnostic of an id-less item — an
  item file with no `id:`, reported with the display id `[?]`, such as an
  `unknown field` warning — under *every* board: the display id matches no
  item, so the board filter skipped the diagnostic entirely, and board B's
  report was padded with board A's warnings. Those diagnostics are now
  attributed by the item's own file path, so `--board` shows only the
  id-less items on that board. An id-less item under a path that names no
  registered board — a stray `items/<unregistered>/` directory — is not
  attributable to any scope, and its diagnostics stay visible under every
  `--board`, like the project-level "item has no id" error (which carries
  no item id at all). `refdes check` without `--board` is unchanged.

- `refdes check --help` no longer claims that an entry which has never been
  built "has no append-only protection at all". That was written when every
  append-only type was `sealing: build`, and it is false of the bundled
  `hardware@3` `log`: it is `sealing: history` (`base.yaml:298`), so it is
  never sealed, which makes "has never been built" true of every one of its
  entries and the sentence read as "your log has no protection". The help now
  splits the two sealings and names the thing that does protect a
  history-backed entry -- the snapshot `refdes history capture` writes into
  `.refdes/history/` -- with the honest corollary that an entry that has never
  been captured has no protection of its own. `build --help`'s `--reseal`
  description was updated for this in the same delta; this was the sentence
  that was missed. No behaviour change.

- `refdes check --help` now says what its own "verify (but never create or
  update) append-only seals" costs: a seal exists only once `refdes build` has
  run over the entry, so an entry that has never been built has no append-only
  protection at all, however many clean `check` runs it has behind it. The
  underlying behavior is unchanged and was always correct — the fact was
  documented, the consequence was not, and a `check`-first workflow reads as
  protected when it is not. Verified against a one-entry project: two edits to
  a never-built `LOG-001` between two `refdes check` runs, both exit 0 with no
  seal file on disk; after one `refdes build`, the next edit is an append-only
  ERROR. The same consequence is now spelled out in `docs/design-log.md`'s
  `## Append-only` section, where "so it is safe in CI" was the sentence doing
  the reassuring.

- The status-mapped form of `check_severity` is now documented for readers, and
  the two places that claimed it did not exist are corrected. `docs/checks.md`
  §Candidates vs. decisions covered only the scalar (`check_severity: info`)
  form; the mapping — `default:` plus per-status overrides — was written down
  only in `docs/design/candidate-parts.md` §4 and one sentence in
  `docs/lifecycle.md`, neither of which a newcomer reaches from
  `docs/index.md`'s nav. Added a "Severity per status" subsection there with
  the mapping's shape, the rule that `default:` is mandatory (or every declared
  status listed outright), the exact load-time refusal a reader hits without it
  (`types.decision.check_severity does not cover status 'proposed'. Add it, or
  add default: <level>.`), the fall-through behaviour that leaves an unmapped
  status at `default:`, the three other load-time refusals, and the
  `component` mapping hardware@3 ships as the worked example. Separately,
  `docs/schema-reference.md` said `check_severity` "must be `error`, `warning`,
  or `info`", which is only true of the scalar form and has been actively wrong
  for any type whose `check_severity` is a mapping — including every
  `component` under the bundled standard. It now names both forms and links to
  the new subsection instead of restating it.

- Checks: a `checks:` `against:` written as a bare surrogate key now gets the
  same diagnostic a structured link target gets, instead of the display-id
  one. `build.run_checks` gated its key checks on the composite separator
  alone, so `against: k7f3m2q9x4a` -- a key the author wrote (or kept) without
  its display half -- reported "which does not exist -- a typo, ... write the
  item's new id here", the remedy for a misspelled id, while the very same key
  a few lines away in `constrained_by:` reported "which no item declares ...
  `refdes keys restore`", the remedy for a lost key; a key corrupted by one
  upper-case character read as a typo there too. `against:` names a target
  exactly as a link does, and `docs/design/keys.md`'s Layer 3 promises one
  diagnostic for all three shapes, so the gate now recognises a key-shaped
  token the way `resolve_links` and the calc resolver already did. A bare
  display id that resolves to nothing keeps the old message: it never had a
  key, so `keys restore` has nothing to restore.

- `checks: [{value, against}]` is now rename-safe: `against:` expands to a `DISPLAY-ID@key` composite the same way a structured link target does, with the same stale-label refresh, crossed-reference warning, and malformed/unknown-key diagnostics. `refdes keys adopt` expands existing `against:` references too, reported on their own line.
- A `checks:` inherited from a file's `defaults:` block is expanded and refreshed the same way: its single shared spelling in the defaults block becomes `DISPLAY-ID@key` once, every inheriting item resolves through it, and renaming the checked-against item refreshes that one spelling while leaving every inheriting item's content hash alone. `--no-write` still leaves it bare, an item that declares `checks:` itself keeps its own span, and `refdes revise` prefix renames no longer refuse over a defaults-inherited reference.
- Content hashing moves to `hash_format: 3`: a `checks:` entry's `against:` is reduced to the target's resolved key for hashing, so renaming a checked-against item no longer churns the checking item's hash. Existing `hash_format: 1`/`2` baselines and seals migrate to 3 automatically wherever the recorded hash still matches the item's current content under the old definition; anything else is left untouched and reported as uncomparable rather than guessed at.

- An unknown key inside a `checks:` entry is a diagnostic now, not silence.
  `checks: [{rule: ..., value: P_dens, against: BND-PWR-001, exrta: ...}]`
  checked green (`2 items, 0 errors, 1 warnings`, exit 0) with neither key
  mentioned, while the schema this tool writes for the editor declares that
  sub-mapping `additionalProperties: false` with `required: [value, against]`
  -- so the editor squiggled the key the moment it was typed and the CLI, the
  thing CI runs, said nothing. The two tiers are the ones an unknown key in an
  item's own front matter already gets (`parse.py`, `docs/authoring.md`'s
  "An unknown field whose spelling is close to one the type declares is a
  build **error**" / "An unknown field with nothing close to it stays a
  **warning**, and the value is kept"): a confident near-miss is an error
  naming the key it means (`unknown key 'values' in a checks: entry -- did you
  mean the key 'value'?`), anything else is a warning naming the legal pair.
  An entry that *lost* `value:` or `against:` outright is still refused by the
  existing shape error alone, so one keystroke is never reported twice, and an
  entry with only the two legal keys is still silent.

- A citation that names a directory gets one sentence from `refdes check`
  and `refdes fetch`: `cited local file 'sources/adir' is a directory, not
  a file` (fetch adds its `(cited by ...)` list as usual). It used to be
  two. `check` reported `does not exist` — its `isfile` gate in
  `citations._resolve_local` never looked at what the path *was* — and
  `fetch` reported the OS's phrasing of its `open()` failure, `cannot be
  read: Is a directory`. Both half-false: the directory is there, and
  nothing about it is unreadable. One condition, one true wording
  (DIAG-WORD-002); the `state` stays `"missing"`, whose row in
  `docs/output.md` now names the directory case. A path that is genuinely
  absent keeps `does not exist` on both commands, an existing file that
  cannot be read keeps `cannot be read: Permission denied`, and the
  accept/outline family's `is not on disk` messages are untouched. All
  pinned by `tests/test_citation_path_hygiene.py`.

- **No citation diagnostic prints an absolute path any more.** Two of them
  did, and one of the two reached the browser. A cited local file that is not
  there was reported by `refdes fetch` as the raw
  `[Errno 2] No such file or directory: '/home/you/your/project/datasheets/nope.pdf'`
  — the server's own directory, and no citing item id, while `check` reported
  the same condition correctly. `fetch` now uses `check`'s sentence and names
  its citers: `cited local file 'datasheets/nope.pdf' does not exist (cited by
  CMP-PWR-001)`. Any other `OSError` on the same read gets the same treatment
  (`cited local file '…' cannot be read: Permission denied`), built from the
  OS's own reason rather than the error's text, which is the one string that
  carries the path back in.

  The `source()` re-location message was the other, in three places rather than
  one: the `SOURCE FILE CHANGED` warning, the calc line the build stores and
  renders next to the number (`build.py`'s `calc-source-drift`), and two
  `refdes fetch` `FAILED` lines. All four named the file by the path the reader
  was handed instead of the path the project declared. That last one matters
  beyond style: `refdes serve` renders the same site into `/preview/`, so the
  sentence was served to anyone holding the launch URL, and a plain
  `refdes build` wrote it into `_site/`, where a published static host carries
  no token at all. Every reader call now names the file by its canonical
  project-relative path, and the CSV reader's own open failure stopped
  composing `str(exc)` — the one string that undoes the label it was given.
  Messages are otherwise unchanged: same conditions, same remedies, same
  exit codes.

- Citations: a negative recorded `page_count:` is a lockfile refusal, so
  every command reading `.refdes/citations.yaml` now says the same thing
  about it (CITE-LOCK-012). The split was loud in opposite directions: a
  record with `page_count: -3` made `refdes fetch` print `page 99 is not in
  this document -- it has -3 page(s)` straight off the record, while
  `_apply_page` read any count below 1 as *no count* and `refdes check` and
  `refdes build` published the citation quietly (exit 0, `0 warnings`) —
  the silence on the command a release gate runs. It is refused at load
  instead: `page_count(data)` is `len(reader.pages)`, never negative, so —
  unlike `page_count: 0`, a real count of a document pypdf opens and finds
  no pages in, which stays sound — a negative count is a line the tool
  never wrote, and one refusal at the reader is what makes `check`,
  `build`, `audit`, `index`, the editor's accept-pins operation, and
  `fetch` (which refuses and leaves the file byte-identical) report one
  diagnostic at one line.

- **A malformed `page:` now says what to write instead.** `page: '2-4' is not a
  page number -- page: must be a positive integer, counted from 1` was the only
  new diagnostic in the `page:`-check delta that stopped at naming the rule, and
  it is the delta's only *breaking* change — a project whose `page: "14-15"`
  passed yesterday now fails, and it is the first thing an upgrading user meets
  from that delta. It was the only message in the delta that ended without the
  remedy-plus-published-URL shape the rest of it uses, so a user had nowhere to
  go: *I cited pages 2 to 4, what do I write instead?* The answer was
  documented nowhere at all. Now:

  ```
  ERROR   items/decisions/dec-pwr-001-regulator.md:2 [DEC-PWR-001] — citations[0]:
  page: '2-4' is not a page number -- page: must be a positive integer, counted
  from 1. One entry names one page, so a range is one entry per page for the
  same path. See https://squishiba.github.io/refdes/troubleshooting.html#citations.
  ```

  The remedy sentence is chosen by the *shape* of the refused value, because the
  rule is not a remedy on its own for the two shapes where the author believes
  they have cited something. A **range** gets one entry per page for the same
  `path:` — verified to build clean and to render one row and one `#page=`
  fragment per page — and not `section:`, which resolves a heading to the single
  page it starts on and is the citation for a heading that moves between
  revisions rather than for a span. A **printed page number** (`xiv`, `iv`,
  `eight` — a book's front matter is numbered in roman numerals, which is where
  `xiv` usually comes from) is told that `page:` counts the PDF's own sheets from
  1, the number the rendered `#page=` fragment opens. Every message now ends
  `See <url>`, and the shapes the rule already answers on its own (`0`, `-1`,
  `1.5`, `9 9`, empty) get no extra sentence: this fires once per bad `page:`,
  and restating the rule back at the user is noise there. The rule sentence, the
  severity, the load-time refusal, the exit codes and every other citation
  diagnostic are unchanged. The pointer is a new `docs_url.CITATION_PAGE_DOCS`
  (`troubleshooting.html#citations`, the anchor checked against `pages._slugify`
  and against the built `troubleshooting.html`, not guessed), and
  `docs/markdown.md` and `docs/troubleshooting.md` now carry the two shapes.

- Citations: a `.refdes/citations.yaml` that cannot be read is a diagnostic
  instead of a traceback, and `refdes fetch` refuses it rather than overwriting
  it. Finding F5 of `in-prog-logs/remote-fetch-exercise.md`: the file is
  committed and hand-mergeable, so a bad merge of two branches that both ran
  `refdes fetch` is the ordinary way to get one, and
  `load_lockfile` handed whatever it parsed straight to `dict()` — a
  `citations:` holding a list produced
  `ValueError: dictionary update sequence element #0 has length 21` out of both
  `fetch` and `check`. Twenty shapes now each say what is wrong, name the file
  and the line, and say how to get the pins back (the file is committed, so
  `git checkout` restores them exactly; re-pinning re-downloads, since refdes
  sends no conditional request): merge markers, invalid YAML, a document or
  `citations:` that is not a mapping, a key that appears twice, a record that is
  not a pin record, a `sha256` that is not a 64-character hex digest, a missing
  or mistyped `fetched`/`kept_copy`/`bytes`/`sections`/`values`, or a
  `page_count:`/`page_count_error:` pair (added by #137) that is mistyped or
  carries both at once — a count and the reason there is none are opposites.
  Every field `refdes fetch` writes is accepted, including `page_count: 0`,
  which is what a document pypdf opens and finds no pages in is recorded as: a
  validator that reported its own writer's output as malformed would be the one
  failure this could not be allowed to cause.
  `fetch` leaves the corrupt file **byte-identical** — it writes this file whole,
  from the records it just fetched, so a lockfile it could not read is one it
  must not overwrite: every pin it cannot see would be replaced with nothing
  left in the tree to say so. Readers (`check`, `build`, `audit`, `revision`,
  `release`, the source picker) report the error and treat no citation as
  unpinned, which is what an unreadable lockfile does not tell them; `audit`
  exits `1` rather than silently omitting the "Citations:" section it cannot
  produce, and `index` keeps its documented exit `0` and carries the message in
  its JSON `diagnostics`. A repeated key is the shape that used to lose a pin
  with no word at all, since loading is where the repeat disappears.

- Every writer of the citation lockfile now holds the project's cross-process
  write lock for its own read-modify-write. `serve/edit.py`'s rollback of a
  refused accept used to read `.refdes/citations.yaml`, compare it with the
  bytes its own accept had written, and restore the bytes it had read *before*,
  with no lock around the three steps; its comment said so and named the cure it
  did not apply — "a cooperating writer landing between the read and the
  restore is overwritten ... the window is microseconds ... so it is accepted,
  not closed; closing it properly means a real lock, which is a separate
  decision." The owner decided: add the real lock. `serve/edit.py` is the only
  code that was missing it: `_accept_pins`'s read of the lockfile, its
  extraction, and its whole-file replace are now one section of
  `write_lock.project_write_lock(root)`, and so are `_LockfileWrite.rollback`'s
  read, compare and restore. `project_write_lock` is re-entrant per thread, so
  the rollback that `_apply_locked` calls from inside the item's own
  check-and-replace section simply nests. `refdes fetch` was already covered —
  it runs inside `cli.main`'s whole-command
  `with project_write_lock(...)` hold (src/refdes/cli.py:2961), which is why
  `serve` is on that call's exclusion list and why the editor has
  to take the lock itself — and its read and write are one hold, so it cannot
  lose an update; that lock stays as wide as it was, because the record `fetch`
  writes at the end is derived from bytes it fetched between the read and the
  write, so narrowing it to the write alone would need a per-path merge this
  whole-file writer does not do. The compare inside the rollback stays, and is
  not redundant: it is there for a save that landed during the *candidate gate*
  — which runs without the project lock, on purpose, because it can take
  seconds and a lock held across it would keep every other lock-taking writer
  out of the project that long — not for the gap between its own read and
  restore, which is now closed. What is still
  not promised, and the rewritten comment says so: a process killed inside the
  one `os.replace` that lands the restore (the crash window
  `docs/design/editor-source-picker.md` §4 already states), a read error or a
  lock that cannot be acquired — on which the rollback declines rather than
  writes blind, and the accept comes back as its ordinary refusal — and a
  writer that ignores the lock. `write_lock_for`'s docstring now carries the
  order the two editor locks must be taken in: in-process lock first, project
  lock inside it, never the reverse. `tests/test_citations_lockfile_locking.py`
  proves the window closed with a second writer built on a thread and an event
  rather than on sleeps — it lands after the restore, never inside it — and
  that `refdes fetch` writes while holding the lock and waits outside it while
  someone else holds it; removing the lock from either writer makes the
  corresponding test fail.

- `refdes index` on a project with an items file that fails to parse now
  prints the load errors to stderr instead of staying silent about them. It
  deliberately still exits 0 and still prints the full `items.json` for
  whatever did load: the VS Code extension discards the whole index whenever
  `refdes index` exits non-zero, so a half-typed YAML file mid-edit would
  otherwise blank the editor on every save.
- `refdes ls` now prints load errors to stderr and exits 1. The listing
  itself is unchanged — items from files that did load are listed exactly as
  before — it just no longer passes for a complete answer.
- `refdes id` now prints load errors and exits 1 when nothing is pending,
  instead of saying "no items are missing an id" about a project whose files
  it never read; the message now says ids could not be checked in the files
  that failed to load. Allocation and its exit code are unchanged otherwise.
- `refdes audit` now prints load errors to stderr and exits 1. The audit
  report itself is unchanged.
- `refdes former-ids propose` now prints load errors on both of its quiet
  paths: "no candidate former-id mappings found" becomes that plus a note
  that files which failed to load were not searched, and exits 1; the
  `--confirm` path's exit rule is unchanged but the errors behind it are now
  actually printed.

- CLI reference: `refdes audit` prints an `Older baseline keys no current item declares:` section on every run, including `(none)` on a project with no baselines at all; the sample output and the opening summary list omitted it entirely. The `Baselines:` section's `most recent release: (none stamped yet)` line (revision stamped, no release) and the `unpinned` form of an `Imported projects (read-only):` line are now documented too.
- CLI reference: `refdes new` has an undocumented `--list` flag that prints a list-file skeleton (`defaults:` plus an `items:` list with one empty entry) instead of a single item, e.g. `refdes new component --list > items/power/candidates.yaml`. Its output is also front matter *plus* a body stub, not front matter alone.
- CLI reference: `refdes schema --graph` without a `TYPE` prints one SVG document per type plus the coverage spine, all concatenated — eight documents for a `hardware@3` project — so the documented `refdes schema --graph > graph.svg` does not produce a valid SVG file. The `TYPE` positional, which draws a single type's diagram, was undocumented; so was the unknown-type exit-1 error. The per-drawing byte-for-byte claim against the built vocabulary page was verified and kept, narrowed to the matching page.
- CLI reference: `refdes schema` does not write `.refdes/schema.json`, contrary to "and this command itself" in the list of commands that refresh it. That list was also incomplete: `ls`, `revision`, `release`, `stub-tests`, and `former-ids` refresh it too, while `new` and `schema` do not. `--json` is the default, so a bare `refdes schema` prints the same document.
- CLI reference: `refdes standard add-preset`/`remove-preset` exit 2 without writing when asked to add a preset that is already selected or remove one that isn't; the exit-1 removal path's `N error(s) above -- fix these, or add the preset back` guidance is now documented.
- CLI reference: `refdes standard upgrade --to N` is forward-only and refuses up front (exit 2, nothing written) when the project is already at or past `N` or `--to` is not an integer; a `--to` past the newest bundled version is instead caught by post-rewrite validation (exit 1, config unchanged). Both behaviours are now stated.
- CLI reference: `refdes init`'s name checks — an unknown `--standard`, an unknown `--preset`, a preset combined with `--standard none`, an existing `refdes-project.yaml` — are all exit-2 configuration errors that write nothing, and `init` writes to the current directory regardless of the global `-c`.

- CLI reference: `refdes revise` cannot perform a **type** or **required-field** rename on a hand-rolled schema, in either order. The old text said to "pair the rename with your own edit to `refdes-schema.yaml` (in whichever order makes both sides agree once both are done)", but `revise` validates the project both before and after the rewrite, and neither state is valid on its own: data-renamed-only gives `unknown type 'spec2'. Did you mean 'spec'?`, schema-renamed-only gives `unknown type 'spec'. Did you mean 'spec2'?`. `revise` refuses on a project that already has build errors and refuses one the rewrite would break, so both orders are refused and both leave the project untouched. The section now says a type or required-field rename is a hand edit to both files made together, and names the renames `revise` *can* do alone there (prefix, id, and optional-field). The code path that moves schema and data together in one operation (`revise.apply(..., mutate_config=...)`) is reachable only from `refdes standard upgrade`, not from the CLI.
- CLI reference: `refdes calc-rewrite` does **not** rewrite a line whose old annotation carried a tolerance, contrary to the documented `P : W ± 10% = V * I` → `P = V * I ± 10% | W` example. That is the right transformation and the build error quotes it verbatim, but the command refuses the file: `a rewritten calc changes meaning: … P: was '' in unit 'W ± 10%', now evaluates to '14.4 W' in unit 'W'`. Known source inconsistency, reproduced in three projects; documented as "apply that one line by hand, then re-run" rather than presented as a workflow.
- CLI reference: the global `--no-write` table listed only `id`, `revise` and `stub-tests` as dry-run commands that report and write nothing; `calc-rewrite` behaves the same way and was missing.
- CLI reference: the "Files the tool writes" table omitted `.refdes/keys-adopted.yaml`, which the `refdes keys adopt` section tells you to commit, and listed only `refdes revise` and `refdes standard upgrade` as commands that rewrite a baseline — `refdes calc-rewrite` carries content and calc hashes forward across baselines too.
- CLI reference: verified-correct claims now carry their evidence. `calc-rewrite`'s preserved alignment is shown as a real before/after pair, and its sealed-entry listing is shown, including that it prints on its own when nothing else changed. `revise` gained an option table, the `would change N file(s)` / mint-plan dry-run output, the `nothing to do -- mapping doesn't apply to this project` no-op exit 0, the `baselines carried forward: rev-a` line, and the up-front refusal on a project that already has build errors. `keys adopt` gained a note that its four count lines print at zero and that the rebase sections appear only for storage files that exist.
- CLI reference: the global `--no-write` row now covers every write command in exactly one of its two lists. A merge with the concurrent chunk-3b audit had put `calc-rewrite` in the dry-run list and the three `history` subcommands in the refusal list on the same line; both are kept, so the row reads `id`/`revise`/`calc-rewrite`/`stub-tests` for "reports and writes nothing" and `fetch`/`init`/`standard upgrade`/`standard add-preset`/`standard remove-preset`/`former-ids propose --confirm`/`history capture`/`history redact`/`history migrate-seals` for "refuses to run, exit 2".

- CLI reference: `refdes former-ids propose` only ever documented the `confidence 94%` candidate line, which is the legacy keyless-baseline path. Against a baseline stamped today the pairing comes from surrogate-key identity and the line instead ends in `exact match (surrogate key)` — the form a current user normally sees, since keys are minted automatically. Both forms are now shown.
- CLI reference: `refdes former-ids propose` exits 1 before proposing anything when no baseline has been stamped yet or when `--baseline NAME` names nothing. Both messages are now documented, as is the fact that a `--confirm` naming a non-candidate still prints the candidate list first.
- CLI reference: `refdes history` subcommands were missing from the global `--no-write` table's list of commands that refuse to run, even though the `history` section states it and `refdes --help` lists them.
- CLI reference: `refdes history capture` on an unknown item and `refdes history redact` on a target that is neither an item nor a 64-hex digest both refuse with exit 2; `history redact` on a target that resolves but has nothing captured exits 0 with `no history objects or events matched ...; nothing was redacted` and does not print the Git warning. All three are now documented.
- CLI reference: `refdes history migrate-seals` documents only the `differs` outcome of `--capture-current`, and not the `unresolved` one, the `already migrated` line a repeat run prints, or the `no legacy seal files found; nothing to migrate` a project with no seals yet gets (exit 0).
- CLI reference: the `refdes stub-tests` sample output listed its ids unsorted and mixed another board's id into a single board's file. Ids are sorted within each file, and each file only ever holds stubs from its own (workspace, board) scope.

- CLI reference: the top-level usage line now matches `refdes --help` — all twenty subcommands in help order (`serve`, `keys`, `calc-rewrite`, and `history` were missing, `serve` was misordered) and the global `--no-write` was absent from the synopsis.
- CLI reference: `refdes build`'s option table was missing `-v, --verbose`.
- CLI reference: the `refdes check` section claimed "nothing of the project's own is written", but a normal run mints missing surrogate `key:` fields and expands resolvable link/`check` targets to composite form; only `refdes --no-write check` writes none of that. The claim now matches observed behavior and points at the global flag.
- CLI reference: `refdes id --dry-run` was documented as writing nothing, but it still mints missing `key:` fields and refreshes `.refdes/schema.json`; the table row now says so and shows `refdes --no-write id --dry-run` as the write-free form.
- CLI reference: `refdes ls`'s free-text argument is `query ...` in help — zero or more words, joined into one query — not a single `QUERY`; the option table now matches.
- CLI reference: expanding a quoted bare-number `id:` hint leaves the quoted line in place next to the inserted full id, so the quoted value wins on the next load, `check` then reports `id: 007 has no prefix yet`, and a second `refdes id` rejects the item as a burned-number collision. Documented as a known, verified source bug so the documented flow is not trusted.

- Docs: `docs/cli-reference.md` scoped the fetch `no copy` word to `skipped`
  rows. `cmd_fetch` decides it per row from the bytes on disk for every row
  it prints, `skipped` or freshly `fetched` (`src/refdes/cli.py:910-916` --
  the comment above the check: "the word has to be true of the bytes on disk
  now, not only of what the lockfile claims"). The paragraph now says the
  same: any row whose record keeps a copy reads `no copy` instead of `kept`
  when those bytes are not on disk, and a `skipped` row is the usual way to
  see it -- a skip downloads nothing and puts nothing back, while a real
  fetch rewrites the copy it lands.

- **The "Which grouping?" lead-in in the concepts page counted the table
  correctly.** It said five of the six groupings file an item somewhere and
  the sixth is a view, but its own table marks `section` as "Neither:
  file-local authoring syntax" -- it files nothing. The sentence now counts
  four (board and workspace as a path, group and tag as data on the item) and
  says outright that `section` files nothing and `{{tree}}` is the view; the
  "instead of five paragraphs" aside became six, which is how many rows the
  table replacing them has.

- The unknown-key error for a `boards:` or `workspaces:` entry now names the page
  that documents the block, so a reader told which key is wrong is also told
  where the keys are explained: `boards.<name>.<key> is not valid -- a boards:
  entry takes ... See docs/multi-board.md.` Each block points at its own page
  (`workspaces:` at `docs/workspaces.md`, which documents its keys; the boards
  page only links onward to it). No other config block's message changes, and
  the error is still a plain configuration error on every command, read-only
  ones included.

- **Every nested block of `refdes-project.yaml` and `refdes-schema.yaml` is
  validated.** A key the block does not recognise is now a configuration error
  naming the file, the block path, the key, the keys that block does take, and
  a did-you-mean when one is close — the shape the top-level settings and
  `release_gate:` already used:

  ```
  configuration error: refdes-project.yaml: site.titel is not valid -- site: takes assets, nav, out, pages, title, version. Did you mean 'title'?
  ```

  Validated: `site:`, `id:`, `history:`, `units:`, `standard:`, `boards.<name>`,
  `workspaces.<name>`, `imports:` entries, `equations.<name>`, `types.<name>`,
  `types.<name>.fields.<name>`, `types.<name>.body`, `types.<name>.links`,
  `link_types.<name>`, `field_sets.<name>`, and `include:`. Wrong types are
  reported the same way instead of crashing or quietly coercing: `site:`,
  `boards.<name>`, `types.<name>` and friends must be mappings, `imports:` and
  `site.nav:` must be lists, `id.width:` must be a whole number,
  `workspaces.<name>.shared:` and `link_types.<name>.trace:` must be true or
  false. A bare string where a list belongs is no longer split per character
  (`nav: index` used to mean `i, n, d, e, x`), a quoted `"no"` is no longer
  true, and `id.width: 4.5` is no longer 4.

  **A project carrying a typo that used to be ignored will now fail to load.**
  That is the point — the typo was a setting that silently was not applying —
  but it does mean `refdes check` can start failing on a config nobody touched.
  The message names the key to fix and, in most cases, what to fix it to.
  Projects whose config was already correct are unaffected, including
  `types.<name>: null` deletions, empty `boards:`/`workspaces:` entries, and
  projects with no `refdes-schema.yaml` at all. The bundled standard and its
  presets are not checked, so a standard shipped by a newer refdes still loads
  on an older one.

Config and schema validation errors now name their valid values in prose
instead of a Python repr. A bad `item_layout:` reads `item_layout must be one
of flat, workspace, got 'grid'` rather than a bracketed list repr, and the
same comma-joining now applies to `baseline_identity:`,
`cross_workspace_severity:`, unknown `release_gate:` rules, dangling
`required_when:` values, both forms of `check_severity:`, `on_change:` on a
field or a body, item-level `history:`, and `standard.base:`. A bad field
`type:` now lists the declared field types in the project's declared order
(`text, person, limit, ... enum`) instead of an alphabetized repr. A message
a human reads should not carry a Python repr.

- `serve`: a create that appends to an existing destination no longer
  silently replaces bytes another writer landed while the create was
  being planned. The final check of the destination now consumes the
  very bytes the replace reads to protect them, so a destination that
  moved between this create's plan and that read writes nothing and
  reserves nothing: the creation re-plans from a fresh load, and a
  destination that keeps moving ends as a 422 naming the file and
  asking for a retry, not a 200 over the top of what someone else
  wrote. The guarantee is against writers that take the project's
  write lock (every `refdes` command and every serve save); a writer
  that bypasses the lock can still land in the last instant between
  the replace's read and its `os.replace` -- no check-and-replace on
  a plain file closes that, and this does not claim to.

- `GET /api/create/preview` no longer ignores an unregistered `board`
  (finding R11-F4 of the run-11 release-gate simulation, the parameter next
  to the one #326 fixed). `?workspace=` has been gated against the list
  route's facet rule since #326, and `board` kept its lenient reading:
  `?board=nosuchboard` answered 200 with a suggested destination nothing in
  the project pointed at (a new file at the workspace root the layout does
  not use), while `/api/items?board=nosuchboard` refused the same value
  400. The preview checks `board` with the same `validate_facet` call and
  the list route's exact message, alone and paired with a workspace. A
  registered board, an absent scope, an empty scope, and the
  board+workspace pair preview exactly as before.

- A `checks: against:` target that resolves to nothing now names the same remedy
  a structured link does. `against:` is the `checks:` counterpart of a
  structured link target — the same `DISPLAY-ID@key` expansion on a writable
  load, the same refresh-on-rename rule, the same `resolve_link_target` — so
  the same dead end existed one branch away: with the bound renamed by hand
  while this `against:` was still bare, the entry carries no key to follow the
  rename, and none of `keys restore` (no key was lost), `former-ids` (prose
  references only) or `revise` (no single-item rename) reach it. `check against
  'BND-PWR-404', which does not exist` now leads with the three ordinary
  explanations and spends one clause on the remedy — write the item's new id
  here — then points at Troubleshooting's `## Links` by its published URL. The
  two texts now come from one helper, worded about whatever carries the bare
  text, so they cannot drift. The structured-link message is unchanged
  character for character; this one stays one or two sentences, because it fires
  on every typo. Message and docs only: same error, same severity, same
  file/line, same counts, same exit code.

- A structured reference that resolves to nothing now names a remedy when the
  reason is a hand rename. `satisfies points at 'REQ-PWR-009', which does not
  exist` was a dead end in that case: the reference is still bare, so it
  carries no key to follow the rename, and none of the recovery commands
  apply — `keys restore` has no lost key to restore, and `former_ids:`
  resolves prose references only, never a structured link (verified: recording
  `former_ids: [REQ-PWR-001]` onto the renamed item leaves the error exactly
  as it was). The message now leads with the three ordinary explanations — a
  typo, a deleted item, or a hand rename — and spends one clause on the
  remedy: write the item's new id into the reference. It stays one or two
  sentences, because it fires for every typo; the long form (which commands
  do *not* apply, and why a hand rename is safe once a writable load has run)
  is in Troubleshooting's `## Links` section, which the message links by its
  published URL rather than a repo-relative path. That section also corrects a
  self-contradiction: hand-editing an item's `id:` is not what breaks
  references. What breaks them is hand-editing an `id:` while a reference to
  it is still bare, so run any `refdes check` *without* `--no-write` before
  renaming and the references follow on their own.

- **Design-log dates are validated and sorted chronologically rather than as raw
  strings.** A project may set `date_format:` in `refdes-project.yaml` using
  `YYYY`, `MM`, and `DD` once each; strict `YYYY-MM-DD` is the default. The
  configured separator is canonical in diagnostics, while `-`, `/`, and `.`
  are accepted interchangeably in item values. A date in the wrong order or an
  impossible calendar date is now a hard build error instead of being silently
  accepted and potentially misordered.

- `refdes check` now refuses a `decision.options:` entry that is not a
  mapping. `options:` written as a list of plain strings passed `check` with
  `1 items, 0 errors, 0 warnings` and exit 0, and then `refdes build` died
  inside the render with `jinja2.exceptions.UndefinedError: 'str object' has
  no attribute 'get'` at exit 1: the options-considered panel reads
  `opt.get('name')`, `opt.get('verdict')` and `opt.get('because')` off each
  entry, which is the shape `refdes schema` declares for the field -- an array
  of objects with `name`, `verdict` and `because`, `additionalProperties:
  false`, no required key. Each non-mapping entry is now one error on the
  item, naming the field and showing a valid option
  (`build.validate_items`), in the same posture as a non-mapping `checks:`
  entry (`run_checks`) and a scalar `options:` (`parse._reject_scalar_collection`),
  both of which already refused their own mistake and are unchanged. A
  mapping with only a `name:` stays valid, since the panel defaults the other
  two. Both panels also skip a non-mapping entry, so a build that has
  diagnosed the problem prints the diagnostic and exits 1 rather than a
  Jinja2 traceback.

- A hand-deleted `key:` line is reported once. `refdes check` and `refdes build`
  printed the same `key deleted since baseline 'r1': was '…', now no key is
  declared.` twice for one item — once as an ERROR, from `keys._validate_deleted_keys`
  during the build, and once as a byte-identical WARNING, from `keys.report_deleted_keys`
  during the load's minting step, both from the same `deleted_key_records()` and the same
  `deleted_key_message()`. The run's own tally (`3 errors, 2 warnings`) counted one broken
  key as two findings. The ERROR is the one the standard's Layer-4 table in
  `docs/design/keys.md` calls this — "no item declares `K`; an item with display id `D` has
  no key | **key deleted — error**" — so the load-time warning is gone and the error stays
  exactly as it was, with the old key, the record it came from, and both remedies. Nothing
  else was reporting it: `refdes audit` and `refdes ls` print neither level of it today,
  because they print only the load errors captured before `build()` runs. Minting still
  leaves the item keyless — that protection lives in `missing_assignments()`, not in the
  removed warning.

- A hand-deleted `key:` line is now reported as `key deleted` instead of
  being silently re-minted during load and reported as the misleading
  `key changed`. Loading warns about the item, the build errors, and both
  messages name the old key, the record it came from (the latest baseline,
  a key-keyed seal file, or the membership manifest), and the two remedies:
  add `key: <old key>` back, or give the item a new display id if it really
  is a different item — after which a fresh key is minted for it. Nothing is
  written into the item in the meantime, so the evidence survives.
  `refdes keys adopt` refuses the same item rather than minting over it.
  The record holding the old key survives the build that reports the loss: a
  key-keyed membership entry for the item is never pruned or rewritten, and the
  seal verifier no longer adds its own `key changed since it was sealed`
  for the same item — the deleted-key report owns it — and the sealed entry is
  still never re-sealed over. Items with no key and no record anywhere are
  still minted silently.

- Four Status lines in `docs/design/` still described shipped work as
  not started, as recorded in section 3 of the 2026-10-26 backlog audit.
  Corrected against the tree, each with its evidence: `living-notes.md`
  moves decided -> implemented (the plan landed H1 `d84e123` .. H8 #193,
  `refdes thread` #191 / `refdes work` #194 in `cli.py`, `tasks:` in
  `v3/base.yaml`; optional H9 not landed); `vocabulary-review.md` §1.7's
  "(not implemented)" heading and "both documents are unshipped" premise
  are marked stale, with the shipped-name note that the plan's
  `recorded_edits` rule shipped as `captured_edits` (`model.py:123`);
  `item-search-hover.md` keeps the search proposed but stops claiming
  "no code written" about the VS Code adapter it builds on (Slice V−1
  `da2e44b`/#58 and Slice V0 `0f38619`/#66 landed, as its own §3.5
  already said); `seal-marker-identity.md` keeps the proposal unlanded
  (`history.py` has no `deleted:` namespace) but drops "history.py and
  its tests are untouched" — the file has commits #212/#271/#272/#323/#330
  since drafting and the display-id fallback §1 names is live code.
  Design content untouched; docs-site builds with 0 warnings.

- Stale `Status:` lines on shipped design docs now say what landed, each
  verified against git history (`git show -s --format=%s`, `gh pr view`):
  `editor-image-upload.md` (all of §17, #50/#52/#53/#60/#63/#69) and
  `editor-source-picker.md` (slices #49/#59/#62, PDF read #57, user guide
  #349) move proposed -> implemented; `editor-vscode-adapter.md`
  (V−1 #58, V0 #66, contract tests #108) to partially implemented, V1/V2 and
  every webview still design only; `inline-calc.md` names slice 1 #333, the
  message fixes #341, the grammar fixes #351 and the release gate #345, with
  the hash-format-6 slice #347 still in review; `living-notes-plan.md`
  (H1 `d84e123` .. H8 #193, optional H9 not landed) proposed -> implemented.
  `item-search-hover.md` is left alone — no code has landed, so its
  "no slices scoped, no code written" is already true.

- Design-doc status lines corrected to match what has shipped:
  `docs/design/candidate-parts.md` records all five phases as landed
  (`{{compare}}`, status-keyed `check_severity`, the `rejected` component
  status, and `refdes new --list` plus the dead-`defaults:` warning);
  `docs/design/named-calc-blocks.md` records all five phases as landed;
  `docs/design/thread-workbench.md` records W1 and W2 as landed with W3 in
  progress; and `docs/design/browser-editor.md` no longer claims the
  repository has no test CI -- `.github/workflows/tests.yml` runs pytest and
  the E9,F ruff gate on ubuntu and windows.

- `docs/design/living-notes.md`: the Status paragraph said H9 had not landed;
  it now records H9 as implemented (#384, baseline snapshot events and the
  item-page history disclosure).
- `docs/design/threads.md`: the Status line listed H9 with the later work;
  it now records H9 as landed (#384) and keeps only the Phase 4b thread panel
  as later work.
- `docs/design/inline-calc.md`: the Status paragraph said the slice-2 hash,
  dependency-scan and `source()` discovery work would "land with this PR"; it
  now records that work as landed in #347.
- `docs/design/vocabulary-review.md`: §1.7's quotation of the living-notes
  plan header now matches the plan's `Implemented (H1–H9)` (H9 in #384)
  instead of the superseded "optional H9 not landed" text.

- Three `Status:` lines in `docs/design/` no longer describe shipped work as
  unstarted. `thread-workbench-w5b-plan.md` moves proposed/unblocked ->
  implemented, naming each phase's PR (W5b.1 #448, W5b.2 #453, W5b.3 #456,
  W5b.4 #460/#461/#462/#463 and its Save seam #468/#474 with #477/#481/#485,
  W5b.5 #470) and the id-less-tip refusal #473 (the pane offers no Save for a
  key-only tip; a key-addressed hand POST names the tip by its key); Q10's
  ratified "no CLI" still holds, so there is no `refdes continue`. `navis-vscode-panel-plan.md` moves
  plan/questions-ratified -> implemented at extension 0.2.0, naming S6.1 #457,
  S6.2 #458/#459/#464, S6.3 #469/#482, and S6.4 #472. `thread-workbench.md`
  records W5b as landed in its Status paragraph and §8. Design content is
  otherwise untouched.

- A full disk is no longer reported as a read-only tree. `refdes id`'s
  write refusals are built from a bare `except OSError`, so ENOSPC, EIO
  and friends all landed in the sentence meant for permissions and
  answered "disk full" on a fully writable tree with
  `cannot write items/reqs.yaml (read-only tree?)` plus "make the tree
  writable" — a claim refdes cannot make and a pointer to a permission
  that was never the problem (the same reasoning `docs/cli-reference.md`
  already gives for `build`'s site refusal and `keys adopt`). A refusal
  that carries the failing `OSError` now keeps the `(read-only tree?)`
  marker only while the failure could be one (EACCES/EPERM/EROFS, or the
  `PermissionError` the atomic writer's own guards raise without an
  errno), and otherwise prints the operating system's own reason —
  `(No space left on device)` — with a remedy that says fix the reported
  failure. Read-only refusals are byte-identical, so CI filters written
  against the marker still catch every failure a read-only tree could
  produce (the errno outranks the exception class, so a
  `PermissionError(ENOSPC, ...)` is reported as the full disk its number
  names, and an OSError built from a message alone reports its own text,
  not `OS error None`). Pinned by injection tests in
  `tests/test_readonly_explicit_writes.py`.

- **The remaining user-facing doc pointers now name the published docs site, not a
  repo-relative path.** `refdes init`'s candidate-parts pointer was fixed earlier;
  six other messages a user can actually reach still printed a `docs/<page>.md`
  path, which resolves only inside a git checkout — and the wheel ships no `.md`
  files at all, so those diagnostics pointed at a file that does not exist for
  anyone who installed from PyPI. They now print the published URL:
  - the imported lost-key error ends `… not typed by hand — see
    https://squishiba.github.io/refdes/multi-board.html.`
  - the unknown-key error for a `boards:` entry ends `See
    https://squishiba.github.io/refdes/multi-board.html.`, and the one for a
    `workspaces:` entry ends `See https://squishiba.github.io/refdes/workspaces.html.`
  - the four "run without `--no-write`" info lines (no key yet, and the link,
    `checks: against:`, and cross-item calc references not yet expanded) end
    `… or see https://squishiba.github.io/refdes/troubleshooting.html#surrogate-keys.`
    The design-doc path they used to cite is published as `design-keys.html`, but
    it is aimed at contributors; the user docs for surrogate keys,
    `keys restore`, and a composite nobody typed are the Troubleshooting page's
    own `## Surrogate keys` section, which is what those four are answering.
  - `refdes check --help`'s description of what a writable load writes now ends
    `(https://squishiba.github.io/refdes/troubleshooting.html#surrogate-keys)`
    instead of `(docs/design/keys.md §2)`.

  Every other word of every message is unchanged, and no behaviour changes: same
  diagnostics, same levels, same exit codes, same remedies. `DOCS_URL` moved to a
  new `refdes/docs_url.py` (imported by `build`/`keys`/`links`/`configcheck`,
  which cannot import `cli` back without a cycle) and `refdes.cli` re-exports it,
  so `from refdes.cli import DOCS_URL` is unchanged. Comments and docstrings that
  cite `docs/...` are left verbatim: those are for people reading the source, who
  are in a checkout.

- Three user-facing messages no longer leak a Python `repr`. An out-of-range
  enum now reads `status: 'picked' is not one of candidate, selected,
  rejected, obsolete.` instead of a bracketed list repr, and a link pointed at
  the wrong type reads `constrained_by may point at bound, but REQ-002 is a
  requirement` — comma-joined, and naming the target's bare display id rather
  than the `DISPLAY-ID@key` composite the file actually stores. The surrogate
  key is an implementation detail of the file, not something to read in a
  sentence meant for a human.

- Fixed all 16 broken in-page/cross-page anchor links in the published
  docs (e.g. `links.md#blocked_by-and-the-cascade-report`, whose real id
  slugifies the code-span heading to `blocked-by-and-the-cascade-report` —
  the site's slug rules drop underscores, GitHub's do not). The
  documentation site build never checked anchors, so these shipped
  silently; a new test (`tests/test_docs_anchors.py`) now walks every
  `[text](target)` link in `docs/*.md` and `README.md` against the heading
  ids produced by the very same code the site build uses
  (`pages.add_heading_anchors`), so a drifted anchor fails CI instead of
  404-ing for readers.

- Docs: `markdown.md`'s closing example named "a requirement's `text`", the `hardware@2` field name. At `hardware@3` the field is `body`.
- Docs: the local-path citation example in `markdown.md` was a `bound`, and `hardware@3` declares `citations` on `decision` and `component` only, so it built with `unknown field 'citations' on bound`. It is now a `component`.
- Docs: `math.md`'s display-units table listed results that do not follow from its expressions (`volt * ampere` evaluates to `1 W`, not `3.96 W`; `millivolt / ampere` to `1 mΩ`, not `41.67 mΩ`; `1 / microsecond` to `1 MHz`, not `454.5 kHz`). Corrected to the values that actually render.
- Docs: `math.md` said `min` and `max` "take two or more". Both are fully variadic — `min(1)` evaluates — so the sentence now says any number of arguments.
- Docs: `math.md` told a reader with a torque value to "pin it with `tq = ... | N*m`". A unit assertion pins a scale (`0.2366 W/in^2 | mW/in^2` renders `236.6 mW/in²`) but does not stop the compound-to-named collapse: `2 N·m | N·m` and `2 N·m | N*m` both still render `2 J`. The sentence promising a pin was removed.
- Docs: `math.md`'s "Errors you will see" block said "cannot divide by a value whose tolerance range includes zero". The real message is `division by a value whose tolerance range includes zero`; the stray word is gone.
- Docs: two `[below](#…)` pointers in `links.md` were dead — GitHub keeps the underscore in a heading's slug, so the anchors are `#governed_by-vs-refines-vs-constrained_by` and `#blocked_by-and-the-cascade-report` (the second is the anchor the previous audit corrected `coverage.md` to use).
- Docs: `links.md` said the standard library declares the vocabulary "for the six standard types". `hardware@3` ships seven, `group` included.
- Docs: `links.md` said writing `follows:` today "is an unknown-link error". No bundled standard declares the verb, so the loader reports `unknown field 'follows' on <type>` as a *warning* and the build still exits 0. The paragraph now says so, and names what a reader would actually see.
- Docs: `blocks.md` called the `blocked_by:` cascade report "a separate, not-yet-implemented feature" on the same page that later describes its three surfaces as existing. It ships: `refdes audit` prints a "Blocked chains:" section, the blocked item's page carries a chain panel, and the stale-blocker check is an `info`.
- Docs: `pages.md` and `output.md` said a narrative page's on-page contents list "highlights the section currently in view as you scroll". The scroll-spy (`app.js`, `IntersectionObserver`) is wired to `document.html`'s own `.toc`/`.doc-item`, never to a page's `.page-toc`; the page list is sticky and always a plain list of working anchors.
- Docs: `pages.md` closed its pages-only example with "A schema block is still required by the config format, even when nothing uses it." `refdes-schema.yaml` is optional — a pages-only project with no schema file at all builds clean. The sentence was removed.
- Docs: the `site.tokens:` example in `output.md` and in `themes.md` mixed a bare `--token: value` pair with `light:`/`dark:` headings. That combination is refused at load: "A tokens: block that uses the light and dark headings may contain only them." Both examples were split, and the rule is now stated.

- Docs: `getting-started.md` showed `items/` in the tree `refdes init` produces. `init` writes only `refdes-project.yaml` and `.vscode/settings.json`; the folder is yours to create.
- Docs: the `refdes id` sample output in `getting-started.md` and `ids.md` was off. `REQ-PWR-002` is allocated at `power.yaml:13`, not `:12` (allocating the first item inserts both `id:` and `key:`, shifting the second down), and the line carries one space after the closing parenthesis, not two.
- Docs: `getting-started.md` said a `bound` "was called `constraint` up to `hardware@2`". The rename happened *at* `hardware@2` — `constraint` is the `hardware@1` name.
- Docs: `authoring.md` listed the display-title precedence as `title` → `text` → `body` → `summary` → `name` → `id`. The engine tries `title`, `text`, `summary` and `name` first and only then falls back to `body`, so a log entry with both a `summary` and a body is titled by its `summary`, not its body.
- Docs: the list-file example in `authoring.md` set `status: accepted` on a `requirement`, whose status choices are `draft`/`active`/`retired` — the example failed the build. It now uses `active`.
- Docs: the reserved-keys table in `authoring.md` omitted `workspace`, `key` and `former_ids`, all of which the parser reserves. Its closing note about the starter `log` type keeping a hand-typed `board` field was removed: no bundled standard version has ever declared one.
- Docs: `authoring.md` counted the standard's types as "the other five"; `hardware@3` ships seven, including `group`. `concepts.md`'s opening list of item types likewise omitted `group`.
- Docs: eleven examples across `ids.md` and `checks.md` used `text:`, the `hardware@2` field name. At `hardware@3` that is a build error (`'requirement.text' is now 'requirement.body'`) and the item does not load. All are now `body:`.
- Docs: a bound example in `checks.md` said "`%` is not a unit" and wrote `<= 0.01` by hand. `%` is understood: `<= 1 %` parses and reads as `0.01`.
- Docs: two links in `coverage.md` pointed at `links.md#blocked-by-and-the-cascade-report`; GitHub keeps the underscore in that heading's slug, so the anchor is `links.md#blocked_by-and-the-cascade-report`. Both resolve now.

- Docs: the baseline-file example in `lifecycle.md` showed only `{hash, type, title}` per item and no `standard:` block. A real stamped baseline records the standard pinned at stamp time, and each entry also carries `hash_format`, `key`, and — where they apply — `verdict`, `calc_hash` and `calc_refs`. The "assembly, not new machinery" sentence listed only the first three values.
- Docs: the `removed` line in `lifecycle.md`'s `refdes audit` transcript was double-quoted. The printer uses Python `repr`, so a title with no embedded quote renders in single quotes.
- Docs: the quoted "`conforms_to` must be a list of group ids" configuration error in `multi-board.md` ended with `write conforms_to: [GRP-DBG]`, echoing the value just rejected. The message is fixed text ending `[GRP-001]`.
- Docs: `schema-reference.md` opened by claiming to cover every key in `refdes-project.yaml` but omitted `equations:` from its top-level block — the one block key of the ten it left out. It is a real, separately-validated key, and `math.md` and `troubleshooting.md` already document it.
- Docs: the `boards` and `types` key tables in `schema-reference.md` omitted `includes` and `plural` respectively, both of which are validated keys with their own documented behaviour elsewhere on `multi-board.md` and in the page's own `extends` section.
- Docs: the `extends:` example in `schema-reference.md` (`thermal_bound` extending `bound`) does not load under the pinned **hardware@3**, where `bound` is itself `extends: requirement` and inheritance is single-level. The example is kept and the trap is now called out.
- Docs: the `site.tokens` example in `schema-reference.md` mixed a bare `--accent` pair with `light:`/`dark:` headings in one block, which the loader refuses — and which the page's own prose two paragraphs below correctly forbids. It is now shown as the two separate legal forms.
- Docs: `troubleshooting.md` still documented `missing required field 'text'` as the bundled standard's requirement/bound diagnostic. At **hardware@3** those types have no required field; their content is the markdown `body:`, enforced as a warning. The entry now describes the current messages and keeps the old one documented as the `hardware@2` form.

- Docs: the prose in `docs/coverage.md` reads better, and nothing about what
  it says changed. All 9 fenced blocks, all 164 inline code spans, all 16
  links and their anchors, and all 14 headings are byte-identical, and no
  factual or feature-status claim was added, removed or strengthened. What
  changed is the writing: the 139-word paragraph in "Which links feed
  coverage", which welded a colon-introduced aside and a purpose clause onto
  the mechanism they explain, is now two, and the two 84- and 94-word
  paragraphs around it are broken up too; no sentence on the page now runs
  past 38 words, where seven ran 40 or more; and six semicolon splices, each
  carrying two independent claims in one breath, became separate sentences.
  Nothing to do.

- Docs: `docs/getting-started.md`'s Install section no longer leads with a
  Windows-only command. It gave `./.venv/Scripts/python.exe -m pip install -e .`
  in the first code block — the first command anyone following the guide runs —
  and told a macOS/Linux reader their interpreter is `.venv/bin/python` only in
  the sentence after it, with the same Windows path repeated in the fallback
  line below. Both are now shown as two labelled blocks (Linux and macOS,
  Windows PowerShell) under a line saying the venv interpreter path differs by
  platform, and the fallback names both: `./.venv/bin/python -m refdes.cli` and
  `.\.venv\Scripts\python.exe -m refdes.cli`. Nothing else on the page changed;
  the other fenced blocks, the documented `refdes init` output and the build
  output are untouched.

- Docs: the prose in `docs/getting-started.md` reads better, and nothing about
  what it says changed. All 14 fenced blocks, all 46 inline code spans, all 9
  links and both anchors, and all 10 headings are byte-identical, and no
  factual or feature-status claim was added, removed or strengthened. What
  changed is the writing: one 162-word paragraph in "Create the project" that
  carried six unrelated facts is now four short paragraphs, "which is what
  makes the next step possible" is said once instead of twice, and two
  self-referential asides are gone. Nothing to do.

- `docs/troubleshooting.md`'s hand-rename sample now shows every line `refdes
  check` prints for it. Run literally, in the two-item project the block's own
  YAML trace describes — a `REQ-001` that a `REQ-002` `refines:`, a writable
  `refdes check` to expand the reference, then the hand edit of the target's
  `id:` — the second check prints

  ```
  (rewrote 1 reference(s) while loading)
  WARNING <project> — 2 item(s) with no coverage — see coverage.html
  2 items, 0 errors, 1 warnings
  ```

  and the page's block had the first and last of those three lines and not the
  middle one. The count line already matched character for character, and it
  still does; the missing line is the two-item project's own coverage warning,
  which has nothing to do with the rename and is now called out as such, so the
  next reader does not go looking for a third cause. Finding F5 of
  `in-prog-logs/user-sim-release-gate-run4.md`, reproduced here rather than
  taken on trust.

- `docs/getting-started.md` no longer counts `init`'s `.gitignore` two ways in
  one sentence. It listed the four patterns `init` writes and then told a
  newcomer with a pre-existing project to "add those three lines" — and the
  antecedent of "those three" was the list of four, so a newcomer could not tell
  whether `.vscode/settings.json` was in scope. The passage now says four, the
  number `refdes init` actually writes, and names the one exception: a pattern
  the file already covers, which `init` does not add a second line for either.
  Finding F4 of `in-prog-logs/user-sim-release-gate-run4.md`.
  `docs/cli-reference.md`'s own "add the three lines by hand" is left as it is:
  its antecedent is the table of the three `.refdes/` paths directly above it, and
  it names all three, so it is not ambiguous the way this one was.

- Docs: the prose in `docs/lifecycle.md` reads better, and nothing about
  what it says changed. All 6 fenced blocks, all 135 inline code spans, all 3
  links and its anchor, and all 9 headings are byte-identical, and no factual
  or feature-status claim was added, removed or strengthened. What changed is
  the writing: the 226-word paragraph in "Hash format versioning", which hid a
  five-format enumeration inside a parenthetical and was the worst readability
  defect this pass has found, is now four short paragraphs and no sentence
  runs past 38 words; a 51-word sentence in "The baseline file" and a 40-word
  one in the diff section are broken up; and the two "simply"s six lines apart
  are gone. Nothing to do.

- The docs site's vocabulary page showed the `citations` field's
  `[[cite:]]` syntax as a broken citation link (the docs renderer parsed it
  as a live reference to an empty citation id and warned). It is now emitted
  as a code span, so the page shows the syntax literally and `refdes build`
  on `docs-site/` is warning-free.
- `docs-site/refdes-project.yaml` no longer declares a `site.assets:`
  `images` directory that does not exist. It was added for a checked-in
  vocabulary diagram that a later change replaced with inline SVG, leaving
  the setting (and a build warning) behind.

- Docs: the `## Surrogate keys` section of `docs/troubleshooting.md` reads
  better, and nothing about what it says changed. Every quoted `refdes` error
  message, every code span, every link and every heading is byte-identical, and
  no factual or feature-status claim was added, removed or strengthened — the
  disputed status of `refdes keys adopt` is not mentioned in this section and
  stays exactly as disputed elsewhere. What changed is the prose around the
  messages: a single ~470-character sentence carrying four separate facts is
  now four short sentences, a quoted tool message that had been spliced
  mid-clause now stands on its own, and "never edited by hand" is said once
  instead of twice five lines apart. Nothing to do.

- The troubleshooting page's required-field entry claimed `bound` has no required
  field under `hardware@3`; it requires `limit:`, and `group` requires `title:`.
  The entry now lists the types as the schema declares them.
- The hand-rename walkthrough's sample console block prints a coverage warning;
  it now says why (the example's requirements are `active` — a draft requirement
  is excluded from coverage, so a project of drafts prints no warning there).
- The calc section told you to pin a torque display with `tq = ... | N*m`; the
  pin is accepted but the display is canonicalised, so it still reads `J`. The
  entry now says so and points to naming the unit in prose.
- The empty-`body:` warning block now quotes the full message, ending with its
  own "A warning, not an error" sentence.

- `docs/cli-reference.md`'s `refdes release` sample now lists all eleven
  `release_gate:` rules in the order the command prints them (it was missing
  `unaccepted_workspace_moves`, `open_tasks`, `captured_edits` and
  `inline_calc_results`); the text no longer implies `release_gate:` trims
  the printed list -- it always prints all eleven and the config decides
  which run -- and the success text no longer calls the design-log reminder
  a "one-line nudge" (it prints a starter entry).
- The same page's `--no-write` summary now names `navis archive` and
  `navis restore` among the commands that refuse to run, and the
  "files the tool writes" table has the `.refdes/navis/` archive store,
  naming both its CLI and `serve` API writers.
- `refdes check --refresh` is described as re-fetching pinned **remote**
  citations only; a local citation is re-hashed against its pin on every run.
- `refdes fetch` is no longer called the only writer of lockfile records
  (`refdes serve`'s editor accept writes them too), and `.refdes/copies/`
  is no longer said to be written only by `fetch --path` -- a plain
  `refdes fetch` writes kept copies as well.
- `refdes keys restore` refuses a **current** key recorded in history, not a
  replacement key, matching the command's own help.
- `refdes new` no longer promises a did-you-mean for every unknown type (it
  appears only when a real type is close), and `refdes former-ids propose`
  notes that a project with no candidates exits 0 rather than reporting a
  `--confirm` name as a refusal.

- `docs/getting-started.md` now says `.refdes/schema.json` is regenerated by
  every command that loads the items tree, not every command that loads the
  project: `refdes new` and `refdes schema` read the config without writing
  `.refdes/`.
- `docs/getting-started.md` no longer says `check_severity`'s `default:` is
  always required. It is required only when the mapping leaves a declared
  status unlisted; a mapping that names every status loads without one (the
  bundled `component` mapping already does).
- `docs/concepts.md` and `README.md` no longer say `timeline` and `ignore` are
  indistinguishable in every observable way. A captured history-backed log
  entry digests every field, so a `timeline` change on one surfaces as the
  "edited after captured" warning.
- `docs/concepts.md` no longer says "No server". `refdes serve` is an optional
  local preview and browser editor; the built site is still static HTML.
- `docs/authoring.md` now lists the field types the build actually enforces
  (`enum`, `date`, `limit`, and the collection types `list`, `options`,
  `checks`, `citations`, `tasks`, plus `required:`/`required_when:`), not just
  `enum`, `limit`, and `citations`.
- `docs/authoring.md` no longer says folders under `items/` carry no meaning
  unconditionally: once `boards:` is registered, the first path segment is the
  board.
- `docs/ids.md` no longer shows a `need` type in its `refdes ls` retired-id
  sample (`need` is not a bundled type); the sample now uses `requirement`.
- `docs/links.md` now names every command whose writable load mints keys and
  expands bare references, including `thread`, `work`, `navis`, and
  `history capture`/`redact`/`migrate-seals`, and notes that `serve`'s load is
  side-effect-free. It also says the thread chain behaviour shipped, not that
  it will ship.
- `docs/markdown.md` no longer lists `body` among the plain-text field values;
  an item's body is markdown and renders as such.
- `README.md` adds `refdes serve` to the everyday command list and points at
  the browser editor guide.

- Docs: `checks.md` said a `checks:` `value` had to come from a `calc` block.
  An inline calc span defines a value in the same item-wide scope, so a check
  may name one too.
- Docs: `coverage.md` said the standard sets `coverable_statuses:` on
  `requirement`/`bound`; `bound` inherits it (`extends: requirement`) rather
  than declaring it.
- Docs: `output.md`'s per-board and per-workspace report lists omitted
  `tree-<scope>.html`, said "six pages" though the set varies, and implied
  every registered board gets a full set. A scope with nothing to show gets
  none, and `log`/`references`/`parts` appear only when there is content.
- Docs: `output.md` described the threaded log's task pane as read-only without
  saying that `refdes serve`'s preview makes it writable (ticks, Save, the
  conflict panel). It now points at the browser-editor walkthrough.
- Docs: `output.md`'s `items.json` key list omitted the conditional top-level
  `navis` key, contradicting "Everything else is always present". The payload
  is now documented with its real field shape.
- Docs: `troubleshooting.md` said a `text:` under hardware@3 "gets the rename
  diagnostic below" without documenting it; the
  `'requirement.text' is now 'requirement.body'` (and `bound`/`test` spellings)
  message is now quoted.
- Docs: `upgrading.md` named the deprecated `refdes revise` alias where the
  current command is `refdes rename`.

- The schema reference now documents the `equations:` block, `units.aliases:`,
  and the eight process settings (`sigfigs:`, `item_layout:`,
  `baseline_identity:`, `require_rejection_rationale:`, `publish_datasheets:`,
  `lint_own_tags:`, `release_gate:`, `cross_workspace_severity:`), which its
  "every key" claim previously omitted.
- The schema reference now says a `citations:` entry names a `path` **or**
  another item's `item:` id, and that `date` and the collection types (`list`,
  `options`, `checks`, `citations`, `tasks`) are enforced — matching
  `docs/authoring.md` — leaving only `text`, `person`, and `quantity`
  declarative.
- The schema reference's list-field error example now carries the real
  diagnostic text, and its `check_severity:` mapping rule matches the loader
  (cover every status, or declare `default:`).
- The generated-blocks page no longer lists a stale set of `log` fields in its
  `{{index by=...}}` failure example.
- The standard-library page's upgrade-refusal sample matches the command's real
  output, and its `refdes init` description notes that an all-covered
  `.gitignore` is not rewritten.
- The parts page describes the cross-workspace lint as walking authored links,
  which is what it reads today.

- Docs: `workspaces.md` called the project-wide parts index a *future*
  aggregate view. `parts.html` ships today, so the cross-workspace lint's note
  about derived relationships now names it as an existing report.
- Docs: `multi-board.md` said cross-project suspect links work "once the
  history layer lands". That now reads like the shipped `sealing: history`
  store; it means the still-unbuilt git-history layer, and says so.
- Docs: `performance.md` presented its measurements as current. They were
  taken on 2026-10-19 and have not been re-measured, so the page now labels
  them a historical baseline (the method and corpora are still recorded).

- `refdes id --dry-run` and `refdes stub-tests --dry-run` reported that they
  would write nothing while the *load* on the way in still wrote: loading mints
  every missing surrogate `key:` and expands bare link references into
  `DISPLAY-ID@key` composites, so a dry run answered "would allocate 1 id(s)"
  over an item file it had already edited. A dry run is `--no-write` for the
  whole run, not just for the work the command reports on, so `_load` now folds
  `--dry-run` into the same `write=False` `--no-write` uses — the exact path
  `--no-write` was already tested through, since both commands force `dry_run`
  from it. Every source file is now left byte-identical by a dry run.

- When a duplicate `id:` key makes a composite reference in another file
  follow the surviving item, the run now names the file it repointed. An
  entry whose `id:` is written twice keeps the last id, and a
  `DISPLAY-ID@key` reference to the lost id resolves through the key at the
  surviving item, so the plain `check` load refreshed its stale label on
  disk — in a *different, clean* file, named nowhere in the output; the
  only trace was the count-only `(rewrote 1 reference(s) while loading)`
  line. Such a load now also warns, once per affected file, naming it, the
  old and new target text, the file whose duplicate `id:` caused it, and
  the undo (fix the duplicate line, then restore the reference text), and
  says plainly that the rewrite already happened. Under `--no-write`
  nothing is rewritten, so the warning says nothing. Whether the repoint
  itself should happen at all is unchanged and open.

- A repeated top-level key in an item list file is no longer blamed on the
  file's `defaults:` when that block is written in flow style. With
  `defaults: { type: requirement }` on a file's first line, the defaults
  mapping and the document's own top-level mapping both *start* on that
  line, and the duplicate-key diagnostic decided which mapping a repeat
  belonged to by comparing start lines -- so a second `items:` printed
  `(in this file's defaults:, so every item here inherited it)`, pointing
  the author at a line with no such repeat. The attribution is now
  structural: each duplicate record carries which mapping it was collected
  from (the document's root, the mapping a top-level `defaults:` names),
  so a repeat inside an inline-flow `defaults:` keeps the clause it has
  always had, and a repeat of a top-level key never gains it. Block-style
  `defaults:` files, item-local repeats, line numbers, and the
  survivor-chaining for lost `id:`s are unchanged.

- The duplicate-key diagnostic now says which of the two items is the
  original. `key 'k7f3m2q9x4a' on REQ-PWR-004 ... is already used by
  REQ-PWR-007 ...` used to end "Delete the key from one of them and rebuild —
  it will be re-minted", which is a coin flip: the two items are
  indistinguishable to the loader, and taking it on the original is not a build
  failure. A composite reference resolves on the key, which the last item in
  load order owns, so deleting the original's key moves every inbound reference
  to the copy and leaves `0 errors`, exit 0 — verified, along with a release
  then stamping a baseline over the mis-pointed references. The message now
  names the original's definition (the item that was there first, which is what
  existing references and recorded history mean), a copy-pasteable way to find
  it with the real key interpolated —
  `git log -S'key: k7f3m2q9x4a' --oneline --reverse` — and the second signal,
  that a baseline, seal or membership manifest records the key under the
  original's id. `docs/troubleshooting.md`'s remedy for the same diagnostic was
  changed the same way, and `docs/design/keys.md` §6 Layer 2 now quotes the
  shipped message, explains why the message cannot pick a side, and records the
  `refdes audit` evidence the trimmed message no longer spells out. Message and
  docs only: no detection logic added, and the check, its severity, its
  file/line and its exit code are unchanged.

- The `edited after captured` warning's `amends:` remedy is now scoped to
  where the project's own schema makes it legal. The warning names the remedy
  for every captured item, but `amends` is a verb a type declares for
  correcting entries of the types its link targets list -- under
  `hardware@3` only `log` may be pointed at -- and `refdes history capture`
  takes any keyed item. So a captured `requirement`, `bound`, `test` or
  `component` edited after capture was told to append an entry with
  `amends: [REQ-001]`, and doing exactly that failed the build: `amends may
  point at log, but REQ-001 is a requirement`. Gating on `append_only` alone
  left the same class of over-reach one notch narrower: an append-only type
  whose own declaration carries no `amends` verb (a project overlay replaces
  a type's links wholesale, so even an overlay's `log` can be in this shape)
  still got the sentence, where following it is a silently-dropped
  `unknown field 'amends'` warning. The sentence is now emitted only when
  some declared type's `amends` link may point at the entry's type.
  Everywhere else the warning records the mismatch and says a deliberate edit
  needs nothing done about it -- an editable type, or an append-only one
  without the verb -- and an entry whose type the schema does not declare is
  not called editable either, just unknown. Trigger logic, level and exit
  code are untouched. `docs/troubleshooting.md`'s `## The design log` entry
  and the README's sample warning were updated to match.

- The `edited after captured` warning now says what to do about it. It used to
  name the entry and the capture event and stop there, while the
  `sealing: build` error it replaced for the same edit ended with the advice
  that actually applies -- `Append a new entry with `amends: [LOG-001]`
  instead`. A reader told their append-only log was edited, in the one tool
  that can tell them, was not told how an append-only log is edited. The
  warning now carries that sentence (the `amends:` half only: `--reseal` is
  not an escape for a history-backed type, where `build --reseal` says it has
  nothing to do) and a link to the page that already documents it,
  `docs/troubleshooting.md`'s `## The design log`. Trigger logic, level, and
  exit code are untouched -- it is still a warning that never fails a build.

- **The editor's New Item form now numbers from the destination file's own
  `defaults.prefix`** — creating a requirement into a file whose
  `defaults:` says `prefix: REQ-SYS` produced `REQ-001`, from the bare
  `requirement` type prefix, while `refdes id` gave `REQ-SYS-001` for the
  same file. The two paths disagreed, and only `refdes check` noticed, as a
  *warning*, after the wrong id was already written to the file and burned
  in `.refdes/ids.yaml`. An item about to be created inherits the
  destination's `defaults:` exactly as every item already in that file
  does, and that now includes the series it is numbered under — in a list
  file's `defaults:` block, and in a multi-item markdown file's leading
  `defaults:` block, which is where the markdown spelling of the same
  override lives. A brand-new file has no `defaults:` block yet, so its
  first item still numbers from the type. The id the form *previews*
  carries the same prefix: `GET /api/create/preview` and
  `POST /api/items/create` resolve the destination identically, which is
  what makes "the ID shown before saving is the ID the item gets" true for
  a prefixed file too. An explicit id override is now checked against the
  prefix the item will actually be numbered under, and the refusal names
  the `defaults:` it came from.
- **A field the destination file's `defaults:` already supplies is no longer
  written onto the item created into it** — the same bug in its second
  dress. A file whose `defaults:` said `status: active` collected items
  stamped `status: draft`, one explicit `status:` line per item, each one
  silently overriding the file's own setting; the created item now inherits
  `active` and carries no line to contradict it with. A value you supply in
  the form is still written, since overriding the file is what supplying
  one means. Affects both destination shapes that have a file to inherit
  from; a brand-new file has no `defaults:` and is unchanged.

- Creating an item in a selected, empty workspace now suggests a new Markdown
  file inside that workspace instead of appending to another workspace's file
  and inheriting its id prefix. An explicit destination still takes priority.

- The New Item form's "(file default)" placeholder option is inert. An
  `<option>` with no `value` attribute reports its text, so an untouched
  Board select sent `board: "(file default)"` in the create body -- a truthy
  value the form's own `if (select.value)` guard let through -- and the
  registry gate refused every creation on any project that declares boards
  (422 `board: '(file default)' is not declared`). The placeholder's value is
  now `''` and the registry options carry their keys explicitly, so "ask the
  file" means exactly that on Board and on the new Workspace select alike.

- The New Item form's "would be" id can no longer show a superseded answer
  (EDITOR-API-011): `refreshPreview` fires one preview request per id/
  destination keystroke and per type/board/workspace change, and network
  completions arrive in any order, so a late response for input the user has
  already replaced used to land last and write the id badge, the suggested
  destination, and (on failure) a "preview failed" banner over the newest
  request's answer. Each refresh now takes a sequence number and its
  continuation -- success and failure alike -- writes only while it is still
  the newest, so a stale response mutates nothing. Nothing is reserved by a
  preview, so the visible id is the form's only promise before Create; it is
  now always the newest plan. Pinned by a node harness that drives the real
  `create.js` over deferred fetch stubs and lands responses out of order.

- `serve`: a creation whose id reservation failed no longer destroys the
  destination file. The create appends read the destination as text, and
  the rollback that runs when `ids.reserve_id` fails afterwards handed
  that decoded text to a binary write: the old in-place restore opened
  the file `"wb"` -- which truncates it to zero bytes *before* the write
  -- so the write raised `TypeError` past the restore's `except OSError`,
  out of `create_item` where the contract says it returns a result, and
  the items file was left empty. The rollback payload is the raw bytes
  now, and the restore stages them in a temp file and swaps them in
  atomically, so a restore that itself fails -- a full disk hits the
  reservation and the restore alike -- leaves the destination exactly as
  the restore found it instead of truncating it (what is on it is what
  the last writer put there; a writer that bypasses the write lock may
  have changed it in the interim), and the refusal says the bytes
  `could not be restored` rather than claiming a rollback that did
  not happen. A failed creation burns nothing; it now also destroys
  nothing. The check-vs-replace window tracked by EDITOR-API-007 is
  untouched here (it remains held in PR #241).

- Serve: `refdes -c custom-project.yaml serve` now lets the editor write.
  Reads loaded the configured file, but `POST /api/item/<ref>/edit` and
  `POST /api/items/create` rebuilt `refdes-project.yaml` beside the project
  root from the root alone, so on a project whose settings file has any other
  name every save refused 422 with `the project did not load:
  FileNotFoundError`. The launch's own config path now travels with it: the
  write handlers take it as a parameter, the API passes the path the state
  loaded from, and the watcher's input set names the configured file (the
  `refdes-schema.yaml` overlay keeps its fixed name, as the loader resolves
  it), so revision checks, post-save revalidation, and the poller's reload
  all cover the bytes the model is built from. A project on the default
  marker behaves exactly as before.

- The browser editor no longer silently discards an unreadable draft
  mirror. The sessionStorage mirror of unsaved work that survives a tab
  reload can be truncated, mangled, or shaped like something that is not
  a draft (an object with the draft's keys missing, a list, a bare
  value). The editor used to catch that in the same clause as a
  private-mode storage failure and open a clean form: status "saved",
  no close prompt, no message -- unsaved work indistinguishable from no
  work, and a tab close quietly destroyed the evidence. Now the
  unreadable bytes are preserved in sessionStorage under
  `refdes.draft.corrupt.v1.<handle>` (copy them out of DevTools to
  recover what you can), the parse reason is named in the console and
  kept across reloads, a visible banner on the page names the recovery
  key, and the close prompt stays armed while the mirror is preserved.
  Recovery stays discoverable on every reload -- even after new edits
  have replaced the mirror slot -- until you press Discard on the
  banner, which clears it durably and never deletes a newer draft.
  Editing always proceeds from the live item; blocked storage (private
  mode, quota) keeps its documented silent behavior: there is nothing
  there to read *or* preserve.

- The browser editor's draft mirror can no longer survive an applied save
  op as still-pending. A multi-op save posts one op at a time; each 200
  response dropped that op from the in-memory draft, but the draft was
  persisted one step *earlier* (while recording the new revision), so the
  sessionStorage mirror kept holding the already-applied op and was never
  re-written after the drop. A tab reload restored the mirror as the
  pending draft: a field edit that had already landed on disk came back as
  an unsaved change (status "unsaved", re-postable by Save). Partial saves
  -- a later op refused (422) or colliding (409) -- were the reachable
  path; the full mirror and memory only agreed again after a complete
  save cleared the draft. The drop and the revision update are now one
  step in `drafts.js` (`dropAppliedOp`, replacing `setDraftRevision`)
  that persists once, after the draft no longer holds the applied op, so
  the mirror only ever contains what memory still considers pending.

- Browser editor: an unsaved edit no longer silently overwrites a change
  that landed on disk while the form was open. The form used to follow the
  file's newest revision on every rebuild, so a draft typed before an
  external change (a CLI edit, a `refdes:rebuilt`, a Navis mint) saved
  last-write-wins and the external change was gone. The first keystroke,
  body edit, pin, or link change now records the revision the form opened
  on, and Save against a moved file shows the conflict screen (keep mine /
  keep theirs / copy my draft) — the same screen a stale second tab already
  met — so nothing is lost without being shown.

- Editor: the link picker now offers candidates for a verb declared with an
  empty target-type list. `links: {verb: []}` means unrestricted everywhere
  the server reads it -- `Project.accepts_type` ("an empty list is
  unrestricted"), `build.resolve_links` (no type check), and the editor's
  link gate ("accepts any declared type") -- and the standard itself
  declares such a verb: `log.blocked_by: []` in hardware@3. The picker was
  the exception: `links.js` built one `/api/items?type=` query per declared
  type and issued none at all for an empty list, so the verb rendered
  "no candidates match" -- a picker offering nothing for a link the server
  accepts to every item. An empty list now fetches the unfiltered
  `/api/items`, so the picker offers exactly what the server accepts; verbs
  with declared target types keep their filtered per-type queries. The
  picker now also asks the list API for its full page (the server's
  5000-row maximum, not the default 500) and labels a list that even that
  page truncates ("showing the first N of M targets -- the filter searches
  only these"), so a candidate list never silently hides valid targets nor
  promises a filter remedy that reaches past the page. The picker also
  never offers the item being edited: a self-link is not a choice to make
  from a list.

The browser editor no longer drops focus and the caret when a rebuild lands
mid-edit. A revision-triggered re-render of the item already on screen keeps
the old view up while the fresh one is fetched, then carries its field
controls and body textarea into the new view by field identity (a stable
`data-edit-key` on each control): a carried-over control is re-bound to the
fresh editor instance and its value updated in place only when it differs,
and focus with the selection range is restored into the same logical field
afterwards. A control whose field is no longer editable is dropped, as
before.

- The browser editor's insert path no longer moves a trailing comment off its
  line. Setting a field the item does not have yet (`status: approved` on an
  item whose last field carries `# a note`) inserted the new key *before* the
  `#`, so the comment ended up attached to the new field's line -- in YAML
  list files, Markdown front matter, and on CRLF files alike. The insertion
  point now crosses the same-line comment to the end of its line, so the
  comment stays on the field the author wrote it on; `add_link` of a verb the
  item does not have uses the same path and is fixed with it.

- The link picker's undo button now takes a pending link op back instead
  of flipping it. Undoing a pending add used to leave a pending removal of
  a link the item does not have (and undoing a pending removal, a pending
  add of a link it already has); the server refuses exactly those ops with
  422, so Save went red, the draft stayed dirty through reloads, and the
  only way out was Discard -- taking the rest of the draft with it. Undo
  now cancels: the draft is clean, its mirror is gone, and a reload comes
  back clean. Clicking Add on the candidate of a link you have
  pending-removed cancels that removal, rather than stacking an
  `add_link` for a link the item already has.

- Browser editor: clicking an item in the editor's item list now opens it.
  Each row of `/edit/#/items` is an anchor to `#/items/<handle>` carrying the
  current filter query, so the row (and keyboard Tab+Enter on it) navigates
  the detail pane to that item; previously the row's anchor was built but
  never attached, and rows were inert text.

- Removing the last link from a verb whose flow list spans lines no longer
  deletes a comment living inside it. The whole-entry delete (the last target
  is going, so the `verb:` line goes too) guards its covered text for `#` in
  the key-to-value gap and the line tail after the value's end -- invisible
  to both was a comment inside a multi-line flow node, between the brackets:
  `satisfies: [\n  REQ-001  # keep me\n]` saved as "applied" with the entry
  and its comment gone. The guard now scans the value's own span for a `#`
  that sits outside every scalar beneath it, so a comment between the
  brackets refuses with the entry's existing message ("a comment sits on
  the 'satisfies' entry ... deleting the entry with its last link would
  destroy it"), while a `#` inside a quoted target's own text is data and
  stays a plain apply. A block scalar's marks cover its header line, where
  `satisfies: |- # keep` is a real comment, not data: for block scalars the
  covered data span starts on the body's line, so a header comment refuses
  too, while a `#` inside the block body stays literal data and applies.

- **Editor write-route responses no longer embed the server's absolute
  project paths.** A conflict's `message`, a 200's `message`/`describe`,
  and the create route's `message` used to quote the target file with
  the machine's project root in it (`conflict:
  /home/you/your/project/items/REQ-001.md changed since this edit ...`),
  while the sibling `path` field has always been project-relative
  (user-sim run 13). The rule is enforced once, at the write routes'
  exit: every string in an edit/create response payload — `message`,
  `reason`, `describe`, the diff, the diagnostics, and whatever field is
  added next — has every recognized absolute path under the root
  rewritten to the project-relative forward-slash spelling
  (`items/REQ-001.md`, `items/REQ-007.md:6` with a line suffix; the bare
  root becomes `.`), in every separator spelling, inside quoted spans as
  well as bare text; a Windows-flavored root (drive letter, UNC) renders
  its whole remainder with forward slashes — the `path` field's spelling,
  on every platform — case-insensitively for drive-letter roots (a UNC
  root is not case-folded), spaces included; a local
  `file:` URI goes with its prefix. Outside the root only the bare file
  name survives — the directories outside the project are the leak. The
  root never survives anywhere in a response: a root glued into a web
  URL or onto a preceding word — bytes no path rule can rewrite — has
  its root text replaced with the marker `<project root>`, everything
  else byte for byte. Dot segments are resolved lexically: an under-root
  remainder's `.` and `x/..` collapse to the normalized relative
  spelling, and a `..` that climbs out of the project makes the whole
  path outside — only the bare file name (and line suffix) survives.
  Known limits of the path reader:
  percent-encoding, 8.3 short names, long-path aliases, and
  escaped-space roots (`proj\ demo`) are not recognized; backslashes in
  the remainder of a POSIX-rooted path are kept as filename characters;
  outside the root only the final path segment survives (a path ending
  in a separator yields its last directory name); path-shaped prose (a
  regex, a `/verbose` switch) is shortened while an isolated `/`
  (arithmetic, a table cell) is left alone; a token extended over a
  space crosses at most one space and a `:line` suffix closes the
  reference; inside a quoted string that contains a path, other escape
  sequences in that same string may be rewritten to their plain
  characters; text after a path span is re-emitted byte for byte; alike
  keys get `#2`, `#3` suffixes. Reads, uploads, and the patch contract:
  unchanged.

- The editor's write route saves a keyless item through the handle its own
  list hands out. In a project where surrogate keys were never minted (a
  fresh `refdes init` plus `refdes serve`, which writes nothing), the
  `/api/items` rows carry the provisional `~<relpath>:<line>` dict key as
  the row `handle`, `GET /api/item/<handle>` resolves it, and the browser
  editor posts exactly that spelling -- but `POST /api/item/<handle>/edit`
  resolved the item at the model and then handed the raw `~`-handle to
  `patcher.plan_patch`, whose aliases are the file's `id:`/`key:` values, so
  EVERY editor save in a keyless project answered 422 `refused: no item
  '~items/reqs.yaml:4' in this file (it holds: REQ-001)` (user-sim run 13;
  the third spelling of EDIT-01 #355 and EDIT-03 #358 -- item identity has
  spellings, and the patch boundary had only two of them). The write route
  now plans the save against the spelling the file carries -- the surrogate
  key when the item has one, else the display id -- in both item shapes
  (YAML list and Markdown front matter). The handle's relpath:line is
  validated, not dropped: the resolver accepts a provisional handle only by
  exact dict-key hit against the tree loaded from disk under the write lock,
  so a stale line (the file changed and the item moved) and a hand-made
  handle naming no item's definition both resolve to nothing and keep the
  ordinary "no item" refusal, patching nothing -- the route never guesses a
  target from a dead line number. A conflict under the keyless handle keeps
  its diff: the conflict screen plans the draft against the file spelling,
  as it already does for a retired id. Display-id and surrogate-key saves
  are unchanged, and so is how handles are minted and listed; the patcher's
  ref contract (a display id or key, matched against the parsed `id:`/`key:`
  values) is unchanged.

- `refdes ls --workspace ''` and `refdes check --workspace ''` now refuse the
  empty value with `--workspace '' is not a workspace declared …` and exit 1,
  like any other name the `workspaces:` registry does not know. An empty
  value is falsy, so it used to disable the filter silently: `ls
  --workspace $WS` with `$WS` unset listed the whole project and exited 0.
  Unknown *names* are unchanged: `check` names them as registry errors, `ls`
  keeps answering with "no items match" (exit 0), its documented rule for
  every filter.

- Generated HTML now escapes single quotes too; this was latent hardening with no known live breakage.

- **The CLI reference now says which exit code a name that does not resolve
  gets, per command.** `docs/cli-reference.md` states the convention once -- `0`
  success, `1` errors found, `2` configuration error -- and that split does not
  cover "the id, baseline, preset, type, or file you named is not there", which
  the commands have been deciding individually ever since `history` landed. A
  reader who took the one line as a rule got it wrong half the time: `refdes
  history capture NOPE-001` exits `2`, exactly as its section documents, while
  `refdes fetch --item NOPE-1` exits `1` and the `fetch` section said nothing at
  all about the case. Both codes are kept -- `history`'s `2` is a documented
  contract, and `fetch`'s `1` sits with the other documented `1`s for a name
  that does not resolve (`new` and `schema --graph` on an undeclared type,
  `former-ids propose --baseline` on a baseline never stamped, a refused `keys
  restore`) -- so what changed is that the reference now records the split
  instead of leaving it to be guessed: a table at the exit-codes line listing
  every such command with its code, and a paragraph in the `fetch` section
  stating its three refusals (`--item` naming no item, `--item` naming an item
  with no `citations:` field, `--path` nothing cites) and the code they return.
  `refdes ls --board nosuchboard` exiting `0` with `no items match` is called
  out in the same table as the one command that reports an undeclared name as an
  empty result. **No exit code changed**, and `tests/test_exit_codes.py` pins
  every code in that table, so a future change to any of them fails a test
  rather than silently invalidating the table.

- **The lost-key error on an imported target now says the composite reference
  was written by refdes, not by you.** A downstream project that links into an
  imported item gets its bare reference expanded to `DISPLAY-ID@key` by the next
  **writable** load — `refdes check` included — so the composite sitting in your
  own file can be several commits old in a file you last touched to change a
  title. When the upstream project then loses that key and mints a replacement,
  your build fails with `constrained_by points at key '…' (labelled IFC-CAN-001),
  which no item declares`, and the old ending — `If it is the same item, restore
  its original key upstream.` — described only the upstream half of a problem
  whose local half was a tool rewrite you never asked for. It now continues
  `This composite reference was written into your file by refdes on a load, not
  typed by hand — see docs/multi-board.md.` Nothing about resolution, exit codes,
  or what you have to do changes: the key is still what resolves, the label is
  still never a fallback, and the fix is still upstream (restore the original key
  and rebuild the artifact, or accept the new one and re-point the reference). A
  lost key on a **local** target keeps its `refdes keys restore …` recipe and
  gains none of this text. `docs/multi-board.md` and `docs/troubleshooting.md`
  describe the same case, and `tests/test_keys_restore.py` reproduces the whole
  two-project scenario through the CLI and pins the wording on both branches.

- A `---` line inside an open fenced code block no longer splits a markdown
  item file (finding R10-X1 of the run-10 release-gate simulation). Pasting a
  front-matter example into an item's body as a ` ```yaml ` fence used to mint
  a live phantom item from the fenced text: `duplicate id` errors, a fenced
  `checks:` read as a real field, and the phantom listed by `refdes ls`. The
  splitter now recognises fenced code blocks (CommonMark's rules: a ` ``` `/
  `~~~` opener indented at most three spaces, closed by the same character in
  a run at least as long with nothing after it; fences do not nest; tracked in
  item bodies only — a ` ``` ` line inside front matter is YAML string
  content) and treats
  their contents as body text. Every `---` outside a fence splits exactly as
  before; an unclosed fence opener protects nothing, so a file whose fence is
  never closed parses as it does today. Suppression is never silent: a
  front-matter-shaped `---` (a YAML key on the next line) inside a fence warns
  once at its line, since the parser cannot tell a pasted example from an
  item hidden behind an unclosed earlier fence —
  a deliberate example now costs one warning, and an item can never vanish
  from the load without a word. No item in this repo's `items/` and no
  test fixture carried a `---` inside a fence, so no existing file changes
  meaning; docs pages are rendered by their own front-matter rule and were
  never affected. `docs/authoring.md` §"Several items in one file" states the
  exception.

- `refdes fetch` on a project with an items file that fails to parse now
  prints the load errors, exits 1, and its summary says how many load errors
  there were and that citations in files that failed to load were not
  processed — it no longer reports success while silently skipping every
  citation in the unparsed file. Citations in files that did load are still
  fetched and pinned exactly as before.

- The documented remedy for a missing kept copy works now. `refdes audit`
  says `cache_missing` / `no copy` for a citation whose lockfile keeps a copy
  whose bytes are gone, and told the reader to "re-run `refdes fetch --path
  <path>` to put them back" — which cannot: an already-pinned path is skipped
  unless `--update` (the same page says so in its `refdes fetch` section), so
  the remedy made no network call, left the blob absent, and printed
  `skipped ... kept` — the same lockfile-flag-only claim to `kept` that PR
  140 had just removed from `audit`, now printed by the command the reader
  was told to run. The doc remedy is now
  `refdes fetch --path <path> --update`, verified end-to-end in
  `tests/test_citations.py::test_a_skipped_kept_copy_with_a_missing_blob_does_not_print_kept`
  (no network and no blob for the plain skip; the blob back after `--update`),
  and a `skipped` fetch line whose kept bytes are not on disk reads `no copy`
  — audit's word for the same fact — instead of `kept`. The pin words a real
  fetch prints (`kept` when its bytes landed, `hash-only`) are unchanged.

- `refdes fetch` (plain and `--update`) now says which `values:` keys it
  removes. A key of a citation's lockfile record that no `source()` span
  references any more is pruned -- that has always been the record's
  documented shape, exactly the keys in use -- but the removal was silent: a
  key added by hand next to the pins was gone with no word, and `check` said
  nothing about it. Each removed key now gets one
  `source: dropped <path>: <key>` line naming the cited file and the key, on
  a run that still exits 0. A run that prunes nothing prints nothing new, and
  nothing about what is written to the lockfile changed.

- An unknown attribute name in an image's `{...}` suffix now warns wherever
  the suffix lands. A mistyped `{widht=60%}` on a captioned figure previously
  did nothing at all, in silence; it now reports
  `'widht' is not an image attribute and is ignored` against the file, line,
  and item id, and the figure still renders everything it does understand.
  `width`, `caption` and `id` are unchanged — a correct suffix is still silent,
  and the rendered HTML of every valid figure is byte-for-byte what it was.

# A flow-style YAML list file now names why the key cannot be minted

A list file whose whole list is a flow sequence — `items: [{id: NOTE-001,
title: Flow, body: "..."}]` — has no line the minted `key:` can be written
into. The mint kept it an ERROR (an item with no key may not persist), but
the bare `could not write key ... back into the source` message gave no
way out; the same refusal on the markdown side has always named its shape.
The YAML message now reads `key cannot be added to this flow-style list;
rewrite it in block style (one `- id:` entry per line)`, matching the
front-matter wording. The bytes are untouched in every such run, and the
flow-map-inside-a-block-list shape (`- {id: ..., ...}` on one line, key
minted inside the braces) is unchanged.

- The docs no longer present `follows:` as a link verb an author can write
  today. No bundled standard (hardware@1, @2 or @3) declares it, so writing
  `follows:` in an item is an unknown-link error; `docs/links.md`,
  `docs/design-log.md` and the `refdes keys adopt` entry in
  `docs/cli-reference.md` said otherwise. What the verb will do — continue a
  thread, frozen to the thread tip on first writable load — is still
  described, now as behaviour that ships with the threads work rather than
  as current authoring surface.

- A prose mention of a retired id rendered as `REQ-PWR-001 (formerly
  REQ-PWR-001)` — the link text repeated the marker, which reads as a
  self-contradiction and left the destination named nowhere in the sentence.
  The link text is now the item's *current* id and the marker keeps naming
  the former one, so the sentence reads `NEED-PWR-001 (formerly
  REQ-PWR-001)` and says where the old id landed, as the `former_ids:`
  section of `docs/ids.md` describes. An explicit `[[old-id|label]]` is
  unchanged: the author's label is still the link text, with the marker
  after it. Structured link fields (`refines:` and friends) never fell back
  to former ids and still don't.

- Docs: `docs/getting-started.md`'s sample output is what the commands print
  again. Every command that loads a project writable now leads with
  `(minted N key(s) while loading)` — or `(minted N key(s) and rewrote M
  reference(s) while loading)` — but the page's §2 `refdes id` block and §5
  `refdes build` block still showed the pre-notice output, so the two blocks a
  newcomer checks their terminal against were each missing exactly one leading
  line. Both blocks now carry the line the command prints, checked by walking
  the page from top to bottom in a fresh git repository and diffing every
  sample block per stream (`refdes build` sends the error and the
  `build completed` line to stderr and the rest to stdout, as the page says).
  The notice gets one sentence where it first appears — loading also writes a
  `key:` into each item, a surrogate key that survives a later rename of its
  `id:` — linking to [IDs](ids.md#surrogate-keys). Two smaller drifts in the
  same pass: §1's folder listing gained the `.gitignore` that `init` now writes
  to keep its machine-specific `.vscode/settings.json` out of commits, and the
  sentence describing that file says so; §1's generated `refdes-project.yaml`
  block was already byte-identical to a fresh `init` and is unchanged.

- `docs/getting-started.md` no longer dead-ends a reader on a permanently red
  build. The walkthrough fails `DEC-PWR-001`'s thermal check at step 5, adds a
  test and a log entry at steps 6 and 7, and never reaches green — and nothing
  on the page said so. Superseding the failed decision does not clear it: the
  decision's own numbers stay on the record, and `decision` ships
  `check_severity: error` for every status, so a `superseded` decision is
  still a build error. Added a short note at the end of the walkthrough saying
  exactly that, with the minimal `refdes-schema.yaml` overlay that demotes
  settled history (`default: error` / `superseded: info` / `rejected: info`),
  the mandatory-`default:` failure a reader hits if they omit it, and a
  pointer to the existing `check_severity` reference in
  [checks](checks.md#candidates-vs-decisions) rather than restating the
  feature.

- The invariant "a key whose write did not reach disk is not a key for this
  load" now covers the parse guard's own rollback, not just the two refusal
  channels it already wired. `revise.write_rewrites_verified` guards every
  load-time write and hands callers the set of files whose rewrite did not
  land, which is how `keys.mint_missing` keeps rolled-back items keyless and
  how the link-expansion passes drop their planned rewrites. The guard's
  rollback branch — a rewrite that parses worse than the original, restored
  to its original bytes with an error — never joined that set, so a forced
  guard failure left the rolled-back item holding its minted key in memory,
  and the next step of the same load wrote a sibling's `part_of:` into a
  `DISPLAY-ID@key` composite naming a key that exists in no file: every
  subsequent load, even read-only `refdes check`, then errored "points at key
  ... which no item declares", cleared only by hand-editing an item file.
  The rollback branch now reports its file like the filesystem refusals do,
  and the whole chain falls out: the item stays keyless in memory, no
  composite is planned or written for it, and the next load is clean.
  Ordinary input could not reach this (the guard is defence-in-depth; forcing
  it needs a corrupting writer injected), so no visible behaviour changes on
  any tree the guard never trips. (`revise.write_rewrites_verified`, finding
  KEY-GUARD-001, PR #113 review.)

- `refdes release --help` now names the eight `release_gate:` rules it runs
  (draft_items, unpinned_citations, missing_kept_copies,
  uncovered_requirements, unverified_requirements, info_check_failures,
  unaccepted_board_moves, unaccepted_workspace_moves) instead of mentioning
  `release_gate:` only in passing. The rules have been documented in
  `docs/lifecycle.md` since they shipped and a typo in a rule name already
  gets the full list back in the load error, but the help for the command
  could not answer "what is it going to check?" without sending you to the
  docs. Names cross-checked against `lifecycle.RULE_NAMES`; behavior
  unchanged.
- `refdes standard upgrade --help` no longer implies the whole multi-step
  invocation is atomic. It said the command "refuses (rolling back cleanly)",
  which read as all-or-nothing; what is actually true, and what
  `docs/cli-reference.md` has always said, is that only the failing step
  rolls back and earlier steps in the chain stay applied — so the project
  is left fully valid at whatever version it reached. The help now says so
  directly. Verified on a project pinned at `hardware@1`: `standard upgrade
  --to 9` applied v1→v2, refused v2→v3 on a `text:`→`body:` merge conflict,
  exited 1, and left `standard.version: 2` with the v1→v2 rewrites
  (`constraint`→`bound`, `CON-`→`BND-`, `title:`→`text:`) still on disk and
  the project checking clean.

- History: an event file in `.refdes/history/events/` that is not valid
  UTF-8 is a `HistoryError` naming the file, instead of a raw
  `UnicodeDecodeError` traceback. The store's contract is to be loud but
  graceful about a malformed record — an unparseable event, an unknown
  kind, an id that disagrees with its filename each raise a `HistoryError`
  that every reader catches and turns into its own "the history store
  could not be read" sentence. But the file is opened with
  `encoding="utf-8"` and decoded on the first read inside the loader, and
  a `UnicodeDecodeError` is not a `YAMLError`, so it escaped the one `try`
  that wraps the read and crashed every command that touches history
  (`refdes thread`, `refdes work`, anything building over a store with
  captures) over one stray byte. Now it takes the same path as the other
  malformed records: `refdes thread` still prints its thread with the
  captured lines missing, says the store sentence on stderr naming the
  file, and exits as before.

- History: `refdes history redact`'s rollback no longer restores removed
  files by opening each target with `open(path, "wb")` and writing. The open
  truncates the path it lands on, so a rollback whose write then faulted
  (ENOSPC, EIO) left a zero-byte event file in a store that had a valid one,
  and the faulting `OSError` escaped the rollback handler and replaced the
  failure that had triggered the rollback — the user lost the file, the
  original error, and (once the store is next read) every later history
  command. The restore now writes the bytes it holds in memory to a
  same-directory temp and lands them with one `os.replace`: the target is
  created with its full bytes or not at all, so a restore that faults leaves
  the path exactly where the removal left it (absent) instead of corrupting
  it. A faulted restore is disclosed rather than swallowed: the raised
  `HistoryError` names the original failure and every file the rollback could
  not put back, with the original preserved as its `__cause__`. (Finding from
  PR #244's review of the same truncate-then-write shape on the serve create
  path; `history.py`'s redaction loop was named there as the sibling.)

- An orphaned seal record whose display id opens with a hyphenated type prefix
  (`REQ-TMP-002`) or with one of a type's *legacy* prefixes (`DEC-001` of
  `hardware@3`'s `log`, whose `legacy_prefixes: [DEC]` `refdes check` already
  accepts as that type's own) is now recognised as belonging to that type.
  `_orphan_is_history_backed` cut the display id at the first hyphen, so
  `REQ-TMP` truncated to `REQ` and matched no declared prefix; the orphan fell
  back to *every* append-only type, and in a project mixing a history-backed
  type with a build-sealed one it was read as build-sealed: `refdes check`
  called the deletion an error whose own advice, `refdes build --reseal`,
  then *dropped the legacy seal record* while saying "nothing was rewritten"
  -- the silent record loss `docs/design-log.md` promises cannot happen. A
  match on `spec.prefix` alone still missed every legacy-prefixed record,
  landing it in the same fallback by a different spelling. The match now runs
  to a prefix boundary over each type's `prefix` *and* `legacy_prefixes` --
  the longest declaration the id starts with wins, so nested prefixes like
  `REQ` and `REQ-TMP` classify to the type that actually owns the id -- and
  the orphan is classified by the type it provably came from: `check` reports
  the promised legacy-seal warning, and `--reseal` keeps the record. Projects
  with a single append-only type and no legacy prefixes behaved correctly and
  are unchanged.

- `refdes id` now replaces a numeric `id:` hint in place instead of adding a second `id:` line above it, wherever in the item it sits. A hint written under `type:`/`title:` — the ordinary shape for a hand-written item — was missed by the old single-line check, so the expanded id landed above a quoted `id: '007'` that YAML then read last: the item reloaded as `007`, `check` reported `id: 007 has no prefix yet`, and a second `refdes id` refused it as a burned-number collision. Applies to Markdown front matter and YAML list entries, block and flow style, and to a bare `id:` placeholder the same way.
- `refdes id` no longer converts a CRLF item file to LF. The file is read back in text mode, which had already rewritten every CRLF before the line-ending style was chosen, so a one-line id write-back silently rewrote the whole file's line endings. The hint's own line is now the only line that changes.

- `refdes id`: on a project where some files failed to load and an item was
  waiting for an id, every load error was printed twice -- once before the
  allocation, and again after it, because the post-allocation report printed
  the cumulative `project.errors`, which still held them. Each load error is
  now printed once; errors the allocation itself raises (a numeric-hint
  collision, a write-back refusal) are still reported, and the allocation
  report, the exit code, and the nothing-pending path are unchanged.

- `refdes id` now says when its own load rewrote your files. A run with
  nothing left to allocate printed only "no items are missing an id" while the
  load on the way in had already minted `key:` lines and rewritten bare link
  targets into `DISPLAY-ID@key` composites (docs/design/keys.md §2) — three
  lines of your project changed and the tool reported a no-op. Such a run now
  leads with `(minted 2 key(s) and rewrote 1 reference(s) while loading)`.
  Nothing about when minting or expansion happens changed: a steady-state
  project, and every `--no-write`/`--dry-run` run, print exactly what they
  printed before.

- The id-reuse guarantee is now stated with the condition it actually has.
  `docs/design/keys.md` §8 said a reused display id cannot capture an old
  internal reference and that "risk is gone entirely"; it is gone once the
  references carry keys, which is a state a project reaches on its first
  *writable* load, because that is what writes the keys and the
  `DISPLAY-ID@key` composites. Before that, a reference still in bare form
  resolves by display id — and `--no-write` suppresses both minting and
  expansion — so on a project that has never been writable-loaded, deleting
  an item and creating an unrelated one under the same display id
  re-attaches every bare reference to the new item, silently: `0 errors`,
  exit 0. Verified by running it (`in-prog-logs/identity-remedy-wording.txt`
  §F4.1), along with the contrast that one `refdes check` on the same project
  first turns the same break into four `points at key ... which no item
  declares` errors. `docs/ids.md` said the same thing twice — "closing this
  fully needs identity that survives an id being retyped, which is what
  surrogate keys provide" and the bare-reference clause in its surrogate-keys
  list — and both now carry the condition. Nothing else changed: no
  behaviour, no diagnostic, no message.

- `refdes build` no longer dies with `TypeError: '<' not supported between
  instances of 'NoneType' and 'str'` when one item's body both leaves an
  image with a separator unresolved and resolves a second src to the same
  project-relative path -- e.g. `![a](assets/sub/img.png)` beside
  `![b](../assets/sub/img.png)` in an `items/` document, where the raw src's
  text is exactly the other src's resolved path. The hash pass's entry set
  then held `[path, None]` next to `[path, digest]`, and sorting the raw
  pairs compared the sentinel with a str digest. The crash fired in
  `compute_hashes`, before the render pass could report the missing image at
  its line, so the build died with a traceback instead of the ordinary
  diagnostic; the sort key now orders the entries without ever comparing
  `None` with a string, and the missing-image error stands. A set of
  all-resolved digests -- every ordinary project -- sorts exactly as the
  plain pair did before, so no existing content hash moves.

- Images: a local `<img src>` that resolves to a file the build cannot read
  (mode 000, EACCES from any cause) used to die as a raw `PermissionError`
  traceback from the render pass's digest read — `refdes check` and
  `refdes build` exited with the image named nowhere, and no reference after
  the unreadable one was ever checked. It is now a build error at the
  reference, naming the src, the resolved file and the OS's reason, next to
  its own sentence distinct from "does not exist"; the reference stays
  unrewritten, the hash pass keeps its deterministic `None`-digest sentinel,
  and the preview record marks the reference failed (IMAGE-ASSET-007). A
  mode-000 file inside a declared `site.assets:` directory — registered for
  bulk-copy with no reference gating it — used to escape `render_site` into
  `refdes build`'s "cannot write the site to _site" refusal, which names the
  output directory and sends the user to make it writable; the copy now
  names the asset and its reason, publishes the rest of the site, and leaves
  that file out. A `site.assets:` file no reference gates is refused by
  every build — `refdes check` names it (a command that renders, never
  publishes, cannot leave an unreadable declared asset unreported) and the
  site publishes without it; a file an item's body references *as an
  image* is reported at the reference, with the reference's own sentence
  (one error per reference, like a missing image). The gate is image-only:
  a *hyperlink* to an unreadable registered file gets the removal advice,
  and its published page keeps the link dangling to a file the site did
  not publish.

- An `imports:` artifact that is not valid UTF-8 is now the same clean
  `import <name>: could not read <path>: ...` error as a missing file or
  unparseable JSON, not a raw `UnicodeDecodeError` traceback: `json.load`
  decodes lazily, and the read only caught `OSError` and
  `json.JSONDecodeError`.

- An imported item's diagnostics now point at the upstream definition
  instead of a fabricated location. `refdes check` used to report every
  diagnostic on an imported item at `<import:platform>:1` -- a pseudo-path
  that is not a file, on a line that was never parsed from anything --
  because `imports.py` stamped every imported item with
  `source_file=f"<import:{origin}>"`, `source_line=1` and threw away the
  record's own `source`. The built artifact records each item's real
  `file:line` (`docs/output.md`: "enough for go-to-definition"), so the
  import now carries it through, prefixed with the import name to mark it
  as upstream: `ERROR platform:items/interfaces/req.md:2 [REQ-IF001] - ...`
  for an import named `platform`. A record whose `source` is missing or
  malformed keeps the old `<import:NAME>` line 1, so artifacts built by
  older versions load unchanged. Nothing else moves: imported items stay
  `external`, read-only, and keep their ids, keys, and hashes; the
  editor's and patcher's write refusals read the `external` flag, not the
  path spelling. The VS Code extension keeps ignoring imported-item
  diagnostics: it skips diagnostics of imported items by the item index --
  membership of the `external` items, retired ids included -- not by path
  spelling, so a local diagnostic in a file whose name contains a colon
  (`items/notes:2026.md`) still publishes.

- `refdes index --help` now names `navis` among the payload's conditional
  keys, with the condition that gates it — present when the project has
  Navis markers — matching what `render.items_json` emits and what
  `docs/output.md` and the `index` entry in `docs/cli-reference.md` say.

- **The inert body-` ```yaml `-fence warning (added for `checks:`) now covers
  the keys it missed, and stops firing where it was wrong.** A body fence
  declaring a link verb the item's type declares (`satisfies:` beside the
  calc fence) is the same trap as a field — it lands in no `links:` and
  coverage silently stays open — and now warns as "a link of type …". So do
  `id:`/`type:`, front-matter keys the body never reads. A fence quoted in a
  blockquote (`> ` ```yaml) renders as a real code block and now warns too.
  A ` ```yaml ` example escaped inside an outer fence (e.g. a ` ```text `
  fence) is literal example code and no longer warns with the nonsense
  "move it to front matter" remedy.

- `refdes init` now says it wrote `.vscode/settings.json`. On a fresh init it
  printed `wrote refdes-project.yaml` and nothing else about the second file it
  creates, so schema completion had been wired up (and a machine-specific file
  added to the tree, gitignored or not) with no word — invisible unless you
  listed the directory (user-sim release gate run 2, "Lower severity" list).
  Verified before the change: `refdes init` in an empty directory printed three
  lines — `wrote refdes-project.yaml`, `standard: hardware@3`, the
  candidate-parts pointer — while `.vscode/settings.json` sat there unwitnessed.
  It now prints `wrote .vscode/settings.json (gitignored -- the yaml.schemas
  path in it names one checkout)` immediately after the config line, so both
  writes are named and the parenthetical explains why the file is not worth
  committing. The skip case added by #109 is untouched and still prints
  `vscode_settings_note` instead, never both lines; `scaffold.init` still
  returns only the config path, and its docstring now states that the caller
  owns announcing both files (`src/refdes/cli.py:912-947`,
  `src/refdes/scaffold.py:191-215`).

- `refdes init`'s candidate-parts pointer now names the published docs site
  instead of a repo-relative path. It read
  `docs/parts.md#candidate-parts-the-recommended-layout`, but `init` creates
  no `docs/` directory and the wheel ships no `.md` files at all
  (`[tool.setuptools.packages.find]` is scoped to `src/`, and the
  package-data list carries only templates, standards and serve static
  assets) -- so the one place the tool pointed a newcomer at the docs named a
  file that does not exist for them, in the project it had just created for
  them. It now prints
  `https://squishiba.github.io/refdes/parts.html#candidate-parts-the-recommended-layout`,
  which resolves for anyone, checkout or install. The `Documentation` URL in
  the package metadata moved to the same site.

- `refdes init` now asks git itself whether a path is already covered.
  Inside a repository the project's `.gitignore` can carry git's pattern
  language, and init used to miss it: a file pair like `.vscode/*` then
  `!.vscode/*` -- an explicit intent to *track* the editor settings -- was
  invisible to init, which appended its own `.vscode/settings.json` line,
  and git's last-match rule made the appended line win, re-ignoring the
  file its author had just chosen to track. `git check-ignore --no-index -v`
  now answers the question in a repository (with the entry's parent
  directory asked as well, so a `!.vscode/` on the directory is read as a
  position on its contents too), and a winning match of any polarity --
  ignore *or* negation -- counts as the project having decided, when the
  winning pattern lives in one of the project's own `.gitignore` files:
  those travel with every clone. Git also consults the machine's global
  `core.excludesFile` and the clone's `.git/info/exclude`, and a winning
  match there is one checkout's configuration, not the project's position
  -- init writes its line all the same, so the ignore is in the shared
  file for every teammate to get (#328 review, finding 2). Outside a
  repository, and for a git that cannot be run, init's literal spelling
  list answers exactly as before.

- `refdes init` now writes a `.gitignore` entry for the project's
  cross-process write lock, `.refdes-write.lock` at the project root, too.
  `cli.main` runs its commands inside that lock (`serve`, `init`, `new` and
  `schema` exempt, as are read-only runs) and `refdes serve` takes it across a
  save's final revision check and write, so two writers on
  one project cannot write over each other; the file is created empty by the
  first write (not at startup, and not for reads) and carries no state a
  commit could carry to another clone. A project that had written once and
  never been `init`ed by this version saw it as an untracked file in
  `git status` -- the refdes repo's own `.gitignore` has covered it since the
  lock landed, which is the only reason the gap was not reported sooner.
  `init` remains the only writer of a project's `.gitignore`, so an existing
  project still adds the line by hand; the file table in
  `docs/cli-reference.md` and the note in `docs/getting-started.md` say so.

- `refdes init` now writes a `.gitignore` covering `.refdes/copies/` and
  `.refdes/schema.json`, not just `.vscode/settings.json`. Three places in the
  docs promised those two were gitignored and nothing in the product made them
  so: in a project `refdes init` had just created, `git add -A` staged a 6 MB
  copyrighted datasheet and a 1696-line generated schema, both still stageable
  (nothing `init` writes addresses them). `init` is the only writer of a
  project's `.gitignore`, so it is also the only place this could be fixed --
  appending, idempotently, one commented block per path, taking the file's own
  line ending, and skipping any path some existing pattern already covers
  (including an explicit `!` negation). The patterns name the one file or the
  one subdirectory rather than `.vscode/` or `.refdes/` wholesale: both
  directories hold things that are yours to commit. They carry no leading `/`,
  which makes them work whether the project is a repository root or one
  subdirectory of a larger repository (git resolves a pattern containing a
  slash away from its end relative to the `.gitignore`'s own directory).
  `init` now also announces the `.gitignore` it wrote or appended to, naming the
  paths it actually added -- and stays silent when it added none. An existing
  project keeps whatever `.gitignore` it had: `docs/cli-reference.md`'s file
  table, `docs/markdown.md` and `docs/standard-library.md` now say to add the
  two lines by hand.

- `init`: a `.gitignore` in the project directory that `init` cannot
  use — a directory (or symlink) wearing the name, non-UTF-8 bytes, a
  file the process cannot read, or a read-only file that is missing a
  pattern `init` wants to append — now refuses with a named
  `configuration error` at exit 2 and creates no files at all. These
  shapes used to escape as raw tracebacks, and the directory and
  read-only shapes left `refdes-project.yaml` and
  `.vscode/settings.json` behind, a half-created project whose orphaned
  config made every retry refuse to overwrite it. A read-only
  `.gitignore` that already covers every pattern `init` wants needs no
  append and still inits, as before.

- A newly created project `.gitignore` no longer writes entries the
  project's own `.gitignore` files already cover (finding R11-F3 of the
  run-11 release-gate simulation). The coverage question ran only on the
  append path, so a project nested in a repository whose root `.gitignore`
  ignores `.refdes/` got all five of init's lines while git read three of
  them as covered by the root. The create path asks git the same question
  now: `check-ignore --no-index` matches a path that is not on disk, and
  the patterns covering a fresh project's files live above it -- the
  repository's own `.gitignore` files. Git's answer is read for those
  shared rules only: a match from the machine's global `core.excludesFile`
  or the clone's `.git/info/exclude` is one checkout's configuration, not
  the project's position, and init writes the entry so every clone gets
  the ignore (#328 review, finding 2). Outside a repository nothing is
  ignored, so all entries are written there, as before. When git reads
  every entry as covered, init creates no `.gitignore` at all and prints
  no `wrote .gitignore` line -- an empty file announces nothing.

- `refdes init` no longer calls `.vscode/settings.json` gitignored when git
  does not ignore it (finding R11-F2 of the run-11 release-gate simulation).
  The paren in `wrote .vscode/settings.json (gitignored -- ...)` keyed on
  "init wrote the file", never on the coverage answer #328 made init ask git
  for the append decision, so in DOC-REMEDY-018's own shape -- a negation
  like `.vscode/*` + `!.vscode/*` that means the author tracks the file --
  init printed the lie two lines before `git status` showed the file
  committable. The announcement now asks git the same question the append
  decision asks: inside a repository a winning `!` pattern reads as tracked,
  not ignored, and outside one (or with a git that cannot answer) the
  project's own ignore lines answer, a negated line not counting. When git
  does not ignore the file the line reads `wrote .vscode/settings.json (NOT
  gitignored -- ...)` and says what a commit ships. When the only rule
  ignoring the file is machine-local -- the global `core.excludesFile`,
  `.git/info/exclude` -- the paren says so: `(gitignored by a machine-local
  rule only -- the .gitignore line init added makes it ignored for every
  clone; ...)`, because that rule is invisible to every teammate (#328
  review, finding 2). The gitignored case reads exactly as before.

- `refdes init` now puts `.vscode/settings.json` in the project's
  `.gitignore`, and prints a note when it leaves an existing one alone
  (user-sim release gate run 2, BUG 3). The `yaml.schemas` path in that file
  is absolute deliberately -- `redhat.vscode-yaml` does not reliably scope a
  relative schema path to the workspace folder that declared it, so two refdes
  projects open in one VS Code session could validate one's files against the
  other's schema -- but nothing handled the consequence: the file was left
  looking committable (`git check-ignore .vscode/settings.json` exited 1), and
  committing it bakes one developer's home directory into every other clone,
  where schema completion then fails silently in a file neither tool complains
  about. `init` now appends the entry when it writes the file, creating
  `.gitignore` if the project has none, appending without disturbing anything
  already there, and skipping the write when an existing pattern already
  covers the path (including an explicit `!` negation, which is the author
  having decided). The entry names `.vscode/settings.json`, not `.vscode/`:
  a project's `tasks.json` or `extensions.json` are shareable and worth
  committing -- this repo commits its own. An existing settings file is still
  never overwritten or merged into (`.vscode/settings.json` is JSONC, comments
  are the norm, so a comment-preserving merge is a parser rather than a patch,
  and a merge would write a machine-specific path into a file the author may
  already track); it now gets a one-line note carrying the exact
  `"yaml.schemas"` line to add by hand, with the real absolute path filled in,
  instead of `init` exiting 0 without a word.
- `docs/standard-library.md` showed `"./.refdes/schema.json"` under "refdes
  init writes this for you" while the code emits an absolute path, so the
  documented snippet was the exact form the tool exists to avoid. The example
  now shows the absolute form, with the multi-root schema-resolution reason
  for it and the new `.gitignore` behaviour spelled out alongside; a test
  parses the documented snippet and asserts the key is absolute, so the page
  cannot drift from the code again.

- **A span whose text before `:=` is not a calc name is now flagged as not a
  calc.** A filename, a range, an option list — ``src=a:=b.csv`` — is prose
  that happens to contain a colon-equals, not a calculation. Because the
  result separator required a surrounding space, its `=` was not the
  separator, so the span parsed as a calc missing its `= result` and the
  author got `stored result missing; write '= <quantity>'` for text they never
  meant as a calc (finding R12-F2 of the run-12 release-gate simulation). The
  text before the first `:=` must now be a calc name; when it is not, the
  span is flagged `` '<text>' is not a calc name before `:=` `` and the
  message names both ways out — the ``double-backtick`` escape hatch for
  literal text, the `name := expression = result` spelling for a real calc.

- The inline-calc release gate now says why it fails closed on an unreadable
  history store. Docs promised it (`docs/math.md`, `docs/lifecycle.md`: the
  gate "fails closed and names the unreadable store"), but the gate printed a
  generic "history store unreadable" line *instead of* the offenders: a
  previously capture-exempt stale span disappeared from the list, and the
  author reading the row had no way to tell "the gate could not read the
  store" from "my capture expired" — the opposite of the truth. Now, when
  (and only when) the store cannot be read and at least one stale inline-calc
  span is in play, the rule's output opens with one line naming the cause —
  `stale inline-calc gate: cannot read the history store .refdes/history
  (<error text>) -- failing closed` — and the offenders follow, exactly as
  they read when the store is readable. The offenders themselves, which items
  fail, and the exit codes are unchanged; with a readable store, or with no
  stale spans, nothing new is printed.

- A cross-item reference used *only* in an inline calc span no longer gets
  its target blamed for a value it defines. The build's cross-item evaluation
  order reads dependency edges from calc fence lines only, so such a span can
  run before its target is evaluated — a known gap — and the error said
  `DEC-001 does not define 'V_in' (it defines no calc values)` about an item
  whose fence defines `V_in = 2 V`, sending the author to edit the wrong file.
  The message now names the ordering gap at the span's line and points at the
  fix: keep the reference in a calc fence.

- `source()` used *only* in an inline calc span no longer gets advice that
  dead-ends. `refdes fetch`'s key discovery reads calc fences only, so for a
  span-only key it hashes the file, extracts nothing, and the same "has no
  locked value" error returns forever — the message's `run 'refdes fetch
  --path ...'` advice was a loop with no exit. The span-form diagnostic now
  says the span form is never pinned and points at the fence form (where
  fetch does extract keys); the fence form keeps its original advice, which
  works.

- The inline-calc stale-result warning no longer shows a number that looks
  accepted. The window rule is unchanged — a stored literal accepts a computed
  value within half of one place of its last written digit, decided on full
  values — but the message used to print the computed value at the project's
  `sigfigs`, which could round it *into* the window it just failed: raw
  3.4495 V outside the window of stored `3.5 V` (3.45..3.55), displayed as
  `now computes 3.45 V`, a number the author reads as passing. When the
  rounded display's own rounding interval touches the window, the warning now
  shows the raw value (`now computes 3.4495 V`) and the gap is visible.

- Inline-calc stale-result warnings: a computed value whose rounded
  display already reads as stale (stored `4.3 W`, computed `4.4 W`) now
  shows the rounded display, not the raw binary float the value carries
  (`4.3999999999999995 W`). The previous rule widened to the raw value on
  a mere edge touch between the displayed value's reading window and the
  stored literal's; it now fires only when a reader who reads the
  displayed value at the stored place would accept it as matching (the
  run-12 F12-4 case), and that raw value is normalised to a readable
  number of figures (`3.4495`, not `3.4495000000000005`).

- **The result separator in an inline calc span no longer needs surrounding
  spaces.** The `=` that introduces a stored result was required to have
  whitespace on both sides, so a tight spelling — ``x := 1 V*4|V=4 V``, and
  the no-space-equals on each side it implies — was read as a calc missing its
  `= result`, a false error on a valid span (finding R12-F3 of the run-12
  release-gate simulation). The separator is now the last unquoted,
  bracket-balanced `=` whose right side is a stored-result literal, matching
  the ordinary calc line. `:=`, a comparison operator (`==`, `<=`, `>=`, `!=`),
  and an `=` inside quotes or brackets are delimiters, never the separator, so
  they stay in the expression where the evaluator rejects them. A span that
  could be split more than one way as a whole calc is reported as ambiguous
  naming each reading, never resolved silently.

- An image attribute suffix (`{width=50%}`) on an image that is not alone in
  its paragraph — inline with a sentence, in a list item, in a table cell — is
  no longer rendered as literal text on the page. `width=` is applied to the
  `<img>` itself; `caption=` and `id=`, which only mean something on a
  `<figure>`, are dropped with a warning naming file:line and item id and
  telling you to put the image in a paragraph of its own to get them. An
  unknown attribute name warns the same way rather than passing in silence.
  Paragraph-only figures — `<figure class="md-figure">`, the caption fallback
  to `alt`, figure ids and numbering — are unchanged, and braces that are not
  an attribute suffix at all (`the set {a, b}`) are still ordinary prose.

- Keep surrogate keys as strings when reading older unquoted YAML files, including item declarations and key-indexed state, and avoid minting keys YAML would reinterpret.

- `refdes keys restore` no longer falsely refuses a batch that restores a
  linked pair of lost keys together. The baseline content comparison hashed
  each supplied item against the *pre-restore* project, where the link target
  was still keyless, so the owner's hash carried the `!nokey:`/`!unresolved:`
  sentinel where the baseline recorded the target's key -- an untouched item
  looked edited and the restore demanded `--force` (the target's own restore
  always passed, so restoring the target first, then the owner, worked). The
  comparison now runs on the proposed post-restore project: the same item,
  unedited, passes in either argument order, and a genuine content difference
  in either half of the pair is still refused, writing nothing.

- A corrupt `.refdes/keys-adopted.yaml` is no longer silently overwritten
  by `refdes keys adopt` at exit 0 -- a marker that does not decode, does
  not parse (e.g. a truncated `adopted: [`), is empty, or never declares
  `adopted:` true/false was read as "not adopted" and clobbered with the
  fresh marker. The command now refuses with the file named and says to
  repair it by hand or delete it, and leaves the file untouched -- the
  refusal `docs/troubleshooting.md` already promised for a corrupt marker.
  A well-formed `adopted: false` is not corrupt: it declares the state
  `keys adopt` exists to change, and adoption over it proceeds.

- `refdes keys restore` now refuses to move a recorded key onto an item
  the recorded history does not describe. Delete REQ-PWR-001, create an
  unrelated item under the same display id, and run the command the
  unknown-key diagnostic itself recommends: it was accepted, silently
  re-pointed every reference that named the old key at the new item, and
  left `0 errors`, exit 0 — with `refdes audit`'s `changed 1` line as the
  only trace, erased by the next release stamp. Where the most recent
  baseline recording the key shows a different title or a different
  content hash than the item the key is being moved onto, the restore is
  refused and names both sides, the baseline, and the way through:
  `refusing to move key 'k7f3m2q9x4a' onto REQ-PWR-001: baseline 'rev-a'
  records that key under 'REQ-PWR-001' with different content -- title:
  baseline 'Rail current', now 'Enclosure drop'; content hash: baseline
  'c7926b17234d6180', now 'edaa81a32f696859'. ... -- the same item,
  edited since that baseline was stamped -- pass --force.` The comparison
  uses the same hashing the baseline was stamped with, and an item's own
  key and display id are not part of its content hash, so restoring the
  *same* item's key — the ordinary recovery — is unaffected, as is every
  project whose baselines never recorded that key: no record means no
  comparison, not a refusal.
- `refdes keys restore --force` overrides that one refusal, for the case
  where the record and the item are the same item whose content legitimately
  moved since the stamp. It overrides nothing else the command refuses:
  a malformed key, a key owned by another item, a replacement key recorded
  in history, or a proposed project that would not build is still refused.

- Docs: three corrections in the lifecycle/design-log pages, no behaviour
  change. `docs/lifecycle.md` cited `open_tasks` and `captured_edits` as one
  and the same living-notes rule (§5 rule 5); §5's binding rule 5 is
  `open_tasks` only, and `captured_edits` is §3's allow-and-detect decision
  (§9 decision 2) — each now cites its own source. The same page says what
  the release gate does for real: ticking a task on a captured entry is an
  edit that trips `captured_edits` (task rows are part of the fields the
  history digest covers). `docs/design-log.md` documented every task row as
  carrying a stable `id`; in fact a row may omit `id` or leave it empty —
  validation accepts it — and the `open_tasks` gate names such an open row
  by its position in the list (`#1`). Nothing to do.

- **A link verb given an element that is not a string is named, not
  quoted.** A mapping inside a `satisfies:`-style list used to survive into
  the link graph as the `str()` of the loader's own line-tagged dict, and the
  dangling-reference rule reported it verbatim: `satisfies points at "{'name':
  'not-a-string', 'verdict': 'x', '__line__': 6}", which does not exist` —
  internal bookkeeping quoted at the person who has to fix the file, and the
  *shape* of the mistake never named. The entry is now refused where it is
  read, at the verb and the index that carry it —
  `satisfies[0]: {'name': 'not-a-string', 'verdict': 'x'} is not a string --
  a link target is one item id per entry` — with the entry shown as written
  (no `__line__`), the same granularity the `citations[0]:` and `options[0]:`
  diagnostics already use. A bare scalar link target (`satisfies: REQ-001`)
  is unchanged: one target, one edge.

- docs/links.md's link-verb table now lists `part_of` (inverse `contains`),
  the `hardware@3` verb for declaring that a requirement, bound, decision,
  test, or component belongs to a `group`; the table had omitted it while
  the standard declared it.

- **A list-of-strings field refuses an element that is not a string.**
  `tags:` (every bundled type) and `refdes:` (component) are `type: list` —
  a list of plain strings — and an element written as a mapping was accepted
  silently: `refdes check` reported `0 errors`, the built page rendered the
  tags row as a Python dict repr, and `refdes ls --tag x` matched the item on
  the mapping's *value*. Every entry of such a field is now checked, the way
  an `options:` or `tasks:` entry already was: the build fails with
  `tags[1]: {...} is not a string -- a tags entry is a plain string, one per
  line`. The scalar form of the field (`tags: power, analog`) keeps its own
  existing refusal, and an empty entry keeps being the field's own business.

# Load-time writes no longer corrupt flow-style Markdown front matter

A Markdown item whose front matter is a one-line flow mapping
(`{id: REQ-001, type: requirement, title: x}`) was destroyed on disk by any
writable load -- including plain `refdes check`: key minting inserted
`key: <minted>` as its own line *above* the braces, which is not valid YAML
next to a flow mapping, so every later load reported the file unparseable
("0 items, 1 error"). The insert now places the new pair inside the braces
(the way flow list entries were already handled) and refuses, with an error
naming the file and line, a flow mapping that does not close on its own line.
The same replace-or-refuse rule covers the `id:` and `former_ids:` write-backs
that share the helper.

As a general backstop, every load-time write (key minting, link/check
expansion, follows freeze) is now verified: a rewritten file that no longer
parses, or parses into fewer items than before, is restored to its exact
original bytes and reported as an error instead of being left broken on disk.

- Every command that loads a project writable now says what that load wrote,
  not just `refdes id` and `refdes stub-tests`. `check`, `ls`, `index`,
  `audit`, `build`, `revision`/`release`, `fetch`, `former-ids propose` and the
  three `history` commands all minted surrogate `key:` fields and rewrote bare
  link targets into `DISPLAY-ID@key` composites on the way in
  (docs/design/keys.md §2) while reporting a clean no-op. Such a run now leads
  with `(minted 2 key(s) and rewrote 1 reference(s) while loading)` — on stderr
  for `index`, whose stdout is JSON for the editor. `check --help` no longer
  claims the command writes nothing "with one exception": it writes nothing of
  the project's own, and says plainly that loading writes keys, composites and
  `.refdes/schema.json`. Steady-state runs, and every `--no-write`/`--dry-run`
  run, print exactly what they printed before.
- A read-only tree no longer crashes the load. `refdes check` over a checkout
  it cannot write died with a `PermissionError` traceback — from the
  `.refdes/schema.json` refresh or from the key-mint write-back — before it had
  checked anything. Both sites now warn (`could not write this file (read-only
  tree?); run with --no-write to silence this`) and carry on, so a `check` that
  cannot write reports what `--no-write check` reports. Each refusal names its
  file with `/` like every other message in the tool does — on Windows the
  schema warning first came out `.refdes\schema.json`, in the same run whose
  trip-wire called that same file `.refdes/schema.json`. A key whose write was
  refused is not applied for the run either, so nothing later in the load can
  freeze a composite naming a key that never reached disk. Commands that print
  no diagnostics of their own name the refused files in their own summary line.
  Writes you asked for — `revise apply`, `calc-rewrite`, `keys adopt`,
  `keys restore` — still fail loudly when the tree refuses them.

- The citation lockfile's header no longer claims `refdes fetch` is the only
  thing that writes the file. `.refdes/citations.yaml` carries a comment
  header in every project's committed copy, and it read "Written only by
  `refdes fetch`." — untrue since the editor became the file's second writer:
  an accept of a source value writes the file whole
  (`docs/design/editor-source-picker.md` §4, served by `refdes serve`). The
  header now names both writers. The header is a comment to the YAML reader,
  so existing lockfiles keep loading untouched; the next `refdes fetch` or
  editor accept rewrites it with the true sentence.

- Figure references now resolve inside log entry bodies on the design log
  page. A figure defined with `{id="..."}` in a log entry's body gets its
  "Figure N" caption number, and a `[[fig:...]]` reference to it renders as
  a resolved link, the same as on item, document, and page outputs —
  previously both markers were left unresolved and the reader saw an empty
  spot and an invisible span.

- `refdes ls` no longer matches a non-string `tags:` element's stringified
  dict. #235 made a mapping-shaped element of a list field a load error, but
  the item still loads (with the error reported) and is listed, and the
  filter's tag read stringified it — so `ls --tag not-a-string` matched the
  item whose tag list contains `{name: not-a-string}`, and the free-text
  query matched the dict's repr too (run-7 finding F16, the residual of 6a
  B6). The filter's tag read now yields only strings: a non-string element is
  not a tag and matches nothing, the string tags around it keep matching, and
  the load error keeps reporting. The `serve` pages' tag filters share the
  lenient read and are deliberately left as they are; the command's own
  filter is the one the finding reported. Pinned in
  `tests/test_run7_f13_f14_f16.py`.

- A micro value's rendered unit no longer depends on the interpreter. `60 uA` in
  a calc rendered as `60 µA` on Python 3.11 and `60 μA` on 3.13 from the same
  source tree: the two micro prefixes are different code points that look
  identical, and the units library picks the character itself — pint spells its
  micro prefix U+00B5 up to 0.25 and U+03BC from 0.26 on, which is also the
  first pint release installable on Python 3.12+. Refdes now prints U+00B5 MICRO
  SIGN everywhere a unit is displayed: computed values, the `{{compare}}` table's
  cells, and the calc errors that name a unit, so a build is the same bytes on
  every machine and a page cannot print `µA` in a table and `μA` in the error
  beneath it. Input is unchanged — `u`, `µ` and `μ` are all still accepted as the
  micro prefix, and `docs/math.md` "Writing units" now says so.

- The missing-image error is one grammatical sentence in both its branches. On
  a project with no `site.assets:` declared it read `... does not exist
  (searched no site.assets directories are declared to search)`, two clauses
  run together; it now reads `... does not exist (no site.assets directories
  are declared to search)`. The populated branch is unchanged
  (`... (searched the site.assets directories: shots, more)`).

- The VS Code extension's read-only status line keeps its tooltip across
  index repaints: after a `refdes.refreshIndex` (which repaints the
  status bar to the index's face), a lock set by a refused write used to
  come back with its text restored and its tooltip erased, so the
  sentence that names the `--no-write` refusal -- the one place hovering
  the lock explains itself -- was gone until the next refusal. The
  lock's tooltip is now remembered alongside the lock's text and
  re-applied with it, refreshed by each new refusal and cleared at every
  lock reset, which is the lifetime the plan asked for.

- On a served preview page, a Mint click that mints nothing while some
  markers could not be keyed now shows only the refusal sentence (no
  "Minted 0 key(s)." prefix), as the editor panel's status line does
  (slice M2's preview panel, `changelog.d/navis-preview-mint.added.md`).

- Navis markers no longer leak their bytes into a list-page title/summary
  projection: an item that takes its title from its body (no title field)
  gets the body with markers stripped, so a marker is not the one place
  the built site shows marker bytes outside the body's own HTML comments.
  The History disclosure's captured-snapshot body still quotes the item's
  stored body verbatim (it is the historical record as captured); docs say
  so. A no-marker project's site builds byte-identical.

- `--no-write` now suppresses every write the tool performs while loading, checking, or building a project — `.refdes/schema.json` regeneration (the staleness warning still fires, reporting it was not refreshed), the seal files and the membership manifest written by `build`, the baseline hash-format migration reached from `former-ids propose`, and the baseline stamp itself (`revision`/`release` report what they would stamp and write nothing). Explicit write commands either honor the flag by running their existing dry-run (`id`, `revise`, `keys adopt`, `stub-tests`) or refuse with a clear message and exit 2 (`fetch`, `init`, `standard upgrade`, `standard add-preset`/`remove-preset`, `former-ids propose --confirm`). `refdes build --no-write` still writes the site output directory — that is the command's own product, not a side effect (docs/design/keys.md §2).

- The global `--no-write` help text listed `id`, `revise`, `stub-tests`,
  `revision`, `release`, and `keys adopt` among the commands that report what
  they would change and write nothing, and left `calc-rewrite` out — even though
  `calc-rewrite` folds `--no-write` into `--dry-run` exactly as `revise` and
  `id` do, and `docs/cli-reference.md`'s global table listed it correctly. The
  flag's own documentation under-promised what it suppresses; it is now in the
  list, with a test pinning the whole set so the help text and the table cannot
  drift apart again.

- An item's `on_change:` mapping with `fields:` written as anything other
  than a mapping — a list, a string, a number, `null` — crashed every
  command that computes a content hash with a raw `AttributeError`
  traceback. It is now a clean load diagnostic naming the file, line and
  the expected shape (`on_change fields: must be a mapping of field name
  to mode ... -- write it as fields: {status: timeline}`); the entry is
  dropped and the rest of the override still applies.

- An item's `on_change:` mapping form is now validated like its scalar
  form: `mode:` and every `fields:` value must be one of
  `invalidate, timeline, ignore`, and the mapping accepts no keys beside
  `mode:`, `fields:` and `reason:`. Previously a typo like `mode: timeine`
  loaded silently and the whole-item suppression just stopped applying,
  so body edits churned the content hash with no diagnostic. A bad entry
  is reported at load and dropped, not applied.

`parse_markdown_file` opened its file directly instead of going through
`read_source`, so `Project.source_overlay` was invisible to `.md` files:
a candidate edit to a Markdown file was validated against the OLD bytes
(the edit service's delta gate saw nothing the overlay changed), and a
load whose overlay named a file that did not exist yet failed outright.
Markdown sources now read through `read_source` like list files, and
`read_source` normalizes CRLF in overlay text so a candidate matches what
the text-mode disk read would show. Found by the Slice 3 create path,
which validates a new `.md` file exactly this way.

- A `refdes check` diagnostic for a page block (`{{index}}`, `{{tree}}`,
  `{{compare}}`, `{{calcblock}}`, `{{cascade}}`) reported a line
  counted inside the page body, which has the front matter already stripped,
  so a page with front matter named a line a few lines early — front matter
  on lines 1-4 with the bad directive on file line 8 printed `:3`, pointing
  at an `order:` key. Block diagnostics now name the line in the file, front
  matter included, like every other page diagnostic. A page with no front
  matter is unchanged.

- A page whose front matter fails to parse is reported once, at the file line
  of the problem. `refdes check` and `refdes build` printed the same
  `invalid page front-matter: …` warning twice per page — a writable run
  loads the pages twice, once in the load's image-freeze step (to scan page
  bodies for image references) and once in `build()` (to pick up freeze's
  disk rewrites) — and the warning named no line, quoting only YAML's
  front-matter-relative "line N, column M", which sends the reader to the
  wrong file line. The warning is now guarded per page on the project (the
  double load is intentional and cheap; the double report is not), and it
  names the file line the YAML problem mark lands on, falling back to the
  opening `---` fence's line when the error carries no mark. The message
  keeps the YAML context/problem wording with the marks' position part
  dropped. A page with valid front matter, or none, is unchanged.

- Editing the body of a Markdown item in a CRLF file no longer writes a stray CR
  at the end. When the body ran to the end of the file, its closing break was
  converted to the file's line ending twice, so the saved file ended that body
  with `\r\r\n` — the LF was intact and the CR beside it was orphaned, which a
  check for bare line feeds cannot see. The body's final break is now converted
  once and the file keeps exactly one. The patcher's verification now rejects any
  replacement containing a CR that is not part of a line break (or, in a CRLF
  file, an LF that is not), anywhere in the text it writes and not only where the
  span meets the file, so a doubled conversion cannot reach a file from a
  hand-built or stale plan either.

- Inserting a field into an item in a CRLF file no longer splits a line break.
  Adding a field an item does not yet have (including a first `body:`) chose its
  insertion point by walking back to the end of the item's previous value, which
  on a CRLF file stopped between the CR and the LF: the saved file came back with
  `\r\r\n` at the insertion and a bare `\n` after the added block. The insertion
  point now lands on a line boundary, the added text uses the file's own line
  ending, and a file with no final newline still has none. The patcher's own
  verification now refuses any plan whose span edge falls inside a line break, so
  a broken splice cannot reach a file even from a hand-built plan.

- `refdes fetch` on a `source()` line naming a `.pdf` no longer dies with an
  uncaught `TypeError: PdfReader.extract() got an unexpected keyword argument
  'label'`. The pdf reader was never given the `label` keyword the source-reader
  protocol and the CSV reader gained, so every path that reads a cited file's
  source values — fetch, the source-drift warning, and the editor's accept —
  crashed instead of reporting. It reports again: the path is `FAILED` with the
  reader's own reason (a PDF's values are picked from a page's candidates and
  re-extracted from the quoted row), fetch exits 1, and nothing is pinned. No
  value changes and no new capability appears; a PDF is still not a source a
  `source()` line can read.

- An entry captured before #323 with a labelled ```calc fence no longer
  reports `edited after captured` on the first build after upgrading with
  nobody having edited it (finding R10-F5 of the run-10 release-gate
  simulation, a release blocker). That warning was permanent: its documented
  remedy, `refdes history capture` of the entry, is refused by the
  one-capture-per-item rule, and the only command that cleared it was
  `history redact`. The comparison in `capture_index` now also recognises a
  pre-#323 capture of an unchanged entry — the live entry's pre-#323 digest
  and its stored snapshot re-digested under the current formula — so an
  unedited entry is silent, and a label rename made after the upgrade stays
  silent (a label is not content). Real edits of an old capture, prose and
  calc rows alike, warn exactly as they did. The digest format and what new
  captures store are unchanged; sealing and baselines are untouched.

- `refdes standard add-preset` / `remove-preset` no longer destroy
  `refdes-project.yaml` when the write fails partway. Both wrote the config
  through a truncate-on-open, so a full disk (ENOSPC) destroyed the real
  config before the failure was noticed: the add-preset refusal claimed the
  presets line was "exactly as it was" while the file's tail was already
  gone, and the remove-preset refusal said "Nothing changed." while leaving
  a truncated `refdes-project.yaml.scratch` in the project root — its
  cleanup never runs when the write itself is what raised. The config write
  and the simulation's scratch copy now go through the same atomic write as
  the id ledger: a temp in the same directory, fsynced, renamed into place,
  unlinked on any failure. A refused write leaves the config byte-identical
  and the project root clean, which is what the refusals have always
  claimed; their wording and exit 2 are unchanged, and a successful write
  preserves the config's file mode.
- A `refdes-project.yaml` that is a symlink to a real file in the project
  keeps being a symlink, and the change lands in the file behind it. The
  atomic write resolves the link and renames onto the target, because a
  plain rename into the link's path replaces the link itself with a regular
  file — which is exactly how the atomic switch initially regressed
  symlinked configs (found in review, fixed in the same PR).

- Docs: the header comments in `refdes-project.yaml` and `refdes-schema.yaml`
  still described the project's own schema overlay as holding
  `types:`/`link_types:`/`field_sets:`. That key was renamed to `sets:` when
  sets widened beyond fields, and a `field_sets:` written into a project
  overlay is now a hard error that names the replacement, so the comments
  described a key the project's own files would reject. Both now read `sets:`,
  matching `AGENTS.md`. Comments only — no behaviour change, and released
  standard bundles (`hardware` v1, v2) keep `field_sets:` as frozen.

- `refdes former-ids propose` printed an empty old title for every candidate it
  paired by surrogate key — the form it normally takes, since keys are minted
  automatically. A current baseline is keyed by *display* id and carries the
  surrogate inside a `key:` field, so the lookup by surrogate found nothing and
  the one field that tells you which item you are about to re-identify came
  back blank. The record is now resolved in either baseline storage shape
  (`refdes keys adopt` flips the map to key-keyed), and the candidate line
  reads `CAN_00 (requirement 'The bus shall recover...') -> REQ-CAN-001 (...)`
  again.

- A PDF that pypdf cannot open no longer prints a line of its own to stderr.
  pypdf reports a damaged document partly by *logging* it — `EOF marker not
  found` on the `pypdf._reader` logger — and an application that configures no
  logging receives that text anyway, printed bare by Python's last-resort
  handler: no file, no path, no context, immediately above the `refdes fetch`
  warning that explains the same failure, so it read as the tool crashing and
  then recovering (run-5 gate finding F2). refdes now owns the report of a read
  refdes is performing: pypdf's words are collected while it reads and folded
  into refdes's own message, which names the file and — as `refdes check`
  already did — says what to do:

  ```
  WARNING  http://127.0.0.1:8899/bad.pdf: the pages could not be counted to
  check the page numbers cited here -- counting a document's pages failed:
  pypdf could not read the PDF: Stream has ended unexpectedly (EOF marker not
  found). The page numbers cited for http://127.0.0.1:8899/bad.pdf are not
  checked: confirm that http://127.0.0.1:8899/bad.pdf really is a complete PDF
  -- a download that ended early is the usual cause -- then run 'refdes fetch
  --update --path http://127.0.0.1:8899/bad.pdf' to count its pages
  ```

  Nothing that was printed before is lost, only attributed: the exception
  pypdf finally raises says only "Stream has ended unexpectedly", and the
  logged "EOF marker not found" is the fact that names the damage, so both
  appear. The missing-extra case is unchanged — `counting a document's pages
  needs the optional PDF extra: pip install refdes[pdf]` already carries its
  own remedy, and telling an author their file is broken because they did not
  install a library would be a false lead.

- Six more commands no longer print a `PermissionError` traceback when the
  checkout is read-only. `refdes stub-tests`, `refdes revise mapping.yaml`,
  `refdes calc-rewrite`, `refdes standard upgrade`, `refdes id`, and
  `refdes standard add-preset` / `remove-preset` each reached a raw
  `textio.write_text` whose only guard was that the filesystem would take it.
  Each now says `cannot write <path> (read-only tree?)` and what that cost,
  exits non-zero, and leaves nothing half-applied — which is what
  `docs/cli-reference.md` has claimed since the read-only work landed, and
  what run 4's F1 found to be false.

  Exit codes follow each command's existing convention rather than one new
  rule: `revise`/`calc-rewrite`/`standard upgrade`/`stub-tests`/`id` exit `1`,
  and `standard add-preset`/`remove-preset` exit `2`, the code they already
  used for "your config is not what you asked for it to be".

  `revise`, `calc-rewrite` and `standard upgrade` roll the whole rename back,
  not just the part that was refused. That meant two fixes inside the
  transaction: the item files are now written with the same refusal the
  carry-forward seal used to raise, *before* the rollback is defined (a
  rollback that only exists for the refusals discovered further down cannot
  answer for the first one), and every restore compares the file against what
  it would put back, so a rollback does not re-attempt the write the
  filesystem has just refused. Without that second fix the refusal came back
  out of its own rollback as a `PermissionError` again.

  `stub-tests` is the one command that cannot be all-or-nothing, and does not
  pretend to be. Its files are independent — one `stub-tests.md` per
  workspace/board, each holding only its own scope's stubs — and a stub that
  has been written is the author's from that moment, so what landed stays. The
  refusal names the files that did not, and re-running after the tree is
  writable picks up exactly the missed ones: deduplication is by declared
  link, so a stub already on disk is never emitted twice. The command still
  exits `1`, and still prints the summary of what it did write, so the
  account of a partial run is on the screen rather than in a traceback.

  `id` reports the same way and, as it already did for an id it could not
  place, allocates nothing for a file whose write-back was refused — the
  number stays free. The id ledger gets its own refusal, in its own words,
  because by the time it is written the ids are already in their source files
  and there is nothing left to roll back; the report says which half is
  missing rather than claiming an allocation it could not record.

  `docs/design/keys.md` §2 and `docs/cli-reference.md`'s destination table now
  list all of these instead of leaving the reader to infer them, and the
  "any other explicit write raises, as before" row is corrected: `keys adopt`
  and `keys restore` are the commands that still let the refusal propagate,
  and they are now documented as the one family of explicit writes whose
  message does *not* carry `(read-only tree?)` — so a CI filter written on
  that marker will miss exactly those two, which is worth knowing before you
  rely on it.

- `refdes build`, `refdes revision` and `refdes release` no longer die with a
  Python traceback when the checkout is read-only — a frozen CI tree, a
  read-only bind mount. Each write they make is now reported in the terms of
  what that write was for, and no command prints a traceback because a
  destination isn't writable.

  `build` still runs every check and still renders the site; a seal file or
  membership manifest it could not write becomes an error naming the file and
  saying the entries are not sealed, and the run exits `1` rather than
  reporting a clean build over entries it did not protect. (`.refdes/boards.yaml`
  is included — same write, same call, same command.) If the site's own output
  directory is what will not take the write, `build` refuses instead, naming the
  directory, and exits `2`: there is no partial site worth printing.

  `revision` and `release` exist to write one file, so a refused baseline is a
  refusal rather than a degraded success — exit `2`, `.refdes/baselines/<name>.yaml`
  named, and never a line reading "stamped". Nothing partial is left behind, so
  re-running against a writable tree stamps for real.

  `refdes audit` and `refdes former-ids propose` also stopped crashing when a
  baseline needed its stored-hash format rewritten; that rewrite is now named
  and the comparison it feeds is unaffected.

  `refdes history capture`, `redact` and `migrate-seals` no longer traceback
  either — they refuse with the store file named, which is the same refusal
  they already gave under `--no-write` arriving from the other direction.

  `refdes revise`, `calc-rewrite` and `standard upgrade` refuse too, naming the
  file, exiting `1`, and rolling the whole operation back. The seal hash or
  baseline entry they carry forward is the only record that a rename was not an
  edit to a sealed entry or a stamped baseline — so a rewrite that could not
  record it must not be left standing, reporting a carry-forward that never
  happened.

  All of it says the same thing in the same words as the load-time warning that
  was already there (`could not write this file (read-only tree?); run with
  --no-write to silence this`), so one filter catches every case.
  `--no-write` is unaffected: it never attempts the write, so it behaves the
  same whether or not the tree would have taken it.

  `keys adopt` and `keys restore` still raise on a read-only tree, which is the
  long-standing contract: the tolerance belongs to writes nobody asked for.

- `refdes history redact` no longer poisons the history store it just wrote.
  A redaction event's removal-set fingerprint -- 12 hex characters -- was stored
  in the event's `successor_key`, and that field holds surrogate keys:
  `keys.require_storage_key` refuses a value whose plain YAML spelling would
  resolve to something other than a string. About one fingerprint in 300 is all
  decimal digits (or all octal digits behind a leading zero), and for those the
  next `history` command in the project exited 1 with `key '213312678452' is
  malformed: expected exactly 11 characters` -- even though the file's bytes were
  correct, since `yaml.safe_dump` quotes the value and nothing had been lost. It
  looked like a Windows-only test flake (windows-latest, run 37099112528 attempt
  1, green on rerun) only because the fingerprint depends on the keys a run
  mints. A redaction event now carries its `fingerprint:` in a field of its own,
  which the event-id derivation and the duplicate-edge check read when there is
  no `successor_key`; every event id, including those already written to existing
  stores, is unchanged. `successor_key` is now written only by a `follows:`
  capture, and only ever with a key.

- `refdes check --refresh` says once, not twice, that a pinned citation could
  not be re-fetched. With one unreachable url it printed two lines saying the
  same thing — the per-url line naming the url and the errno, and a summary
  saying that one citation could not be refreshed — and the summary's only
  non-repeated word was the number one, which the reader can count (run-5 gate
  finding F6). The remedy that used to live only in the summary now rides on
  the single line:

  ```
  WARNING <project> — could not refresh https://…/tps62913.pdf: <urlopen error
  [Errno 111] Connection refused> -- upstream drift was NOT verified for it --
  drop --allow-unreachable to fail the run on this instead
  ```

  With more than one unreachable url the count line stays, because it is the
  only place the count lives, and each url is still named exactly once. The
  same holds without `--allow-unreachable`, where both lines were errors.
  Nothing about the failure or the escape hatch is lost in either case, and no
  exit code changes: one unreachable citation still fails the run without the
  flag and still passes with it.

- The design-log entry `refdes release` suggests now uses ids that look like
  placeholders. It printed `  - id: LOG-...` (and `records: [DEC-...]`), which
  pastes as a truncated-but-plausible id: `LOG-...` is not a display id —
  `ids.ID_RE` requires a trailing `-<digits>` — so the copy-paste fails the
  shape check with a diagnostic about an id nobody meant to write, on the one
  line the message invites you to copy (user-sim release gate run 2, "Lower
  severity" list). It now prints
  `- id: LOG-A-0NN  # placeholder: your log prefix, next free number` and
  `records: [DEC-A-0NN]  # the decision(s) this release turned on`: still
  invalid as ids, unmistakably blanks, and marked in place — the same posture
  `refdes new` takes with `limit:  # required -- limit`. `LOG-A-0NN` is also
  what `docs/design-log.md` and `docs/design/lifecycle.md` already showed for
  this nudge, so the CLI and its own docs now agree; `docs/lifecycle.md` was
  still quoting `LOG-...` and has been updated to match. Verified by running
  `refdes release rel-a` against a project whose gates pass. Two tests hold the
  line: one asserts both suggested ids fail `ids.split_id` and carry a `#`
  marker, the other runs the release and compares the printed block, line for
  line, against all three doc pages that quote it (`tests/test_revise_cli.py`).

- **Three diagnostics that printed Windows backslashes in a
  project-relative path now print `/`.** The cache-missing sentence
  (`local copy of <url> is missing at .refdes/copies/<sha>.pdf`), the
  citation case-mismatch warning (`... differs in case from the file on
  disk (docs/SCH.pdf); ...`), and the baseline-conflict remedy from
  stamping (`... delete .refdes/baselines/<name>.yaml first ...`) each
  interpolated the raw `os.path.relpath` result, which on Windows spells
  its separators `\` -- so the printed path read differently per
  platform and was not pasteable as quoted. Conditions, sentences, and
  exit codes are unchanged; only the separator spelling of the path in
  those three messages.

- `refdes rename <mapping-file>` (and `refdes revise`) crashed with a raw
  `AttributeError` traceback when a section of the mapping file was not the
  mapping it assumes: the flat `fields:` shorthand (`fields:` with
  `history: on_change` directly under it, instead of under a type name), a
  `types:` written as a list, a scalar `links:` — every section was read with
  `.items()` on whatever the YAML happened to parse to. Each is now refused
  with a one-line `error:` naming the file, the section, and the shape it
  wants (e.g. `fields: must map a type name to {old_field: new_field}, e.g.
  `constraint: {title: text}``), with the offending type entry named for
  `fields:`, and exit 2 — the configuration-error class the exit-code table
  gives a missing or unparseable mapping file, through the same handler.

- The citation severity table in `docs/markdown.md` no longer implies a
  `check --require-citations` flag that does not exist. Its intro said
  verification was "checked at every `build` and `check`" and four of its six
  rows ended with a bare "(error with `--require-citations`)", so a reader
  tightening citation policy for CI or pre-commit would reach for it on
  `check` -- the command the docs recommend for both -- and get
  `refdes: error: unrecognized arguments: --require-citations` (exit 2). The
  diagnostics themselves were always reported at both commands; only the
  promotion to a hard error is `build`-only, since
  `refdes build --require-citations` is the sole caller of
  `citations.verify(require=...)`. Each affected row now names the command
  (`refdes build --require-citations`), and the intro says plainly that only
  `build` can escalate, so the soft rows stay warnings at `check`. The two
  `**error, always**` rows fail either command and are unchanged.

- `refdes build --require-citations --help` now lists every diagnostic the
  flag promotes (unpinned citation, missing cache blob, a local citation
  changed since pinned, a `SOURCE FILE CHANGED` source pin, and an
  unresolvable `section:`/`page:`) and notes which are unaffected; the help
  named only the first two. No behavior changed.

- **A `type: decision` item in a project pinned to `hardware@3` now says
  what to do about it.** `decision` was retired into the merged `log` type,
  and a project pinned to `hardware@3` *by hand* (the default `refdes init`
  shape of the release that shipped v3 with `decision` in it) is the one
  shape the migration chain cannot reach: `refdes standard upgrade --to 3`
  refuses it, because it is already at `hardware@3`. Such a project used to
  get a bare `unknown type 'decision'.` on every item; it now gets the merge
  named — `type: log`, `title:` → `summary:`, `records:` → `follows:`, the
  fields and links that moved onto `log` — the reason the upgrade refuses,
  and the page in the standard-library docs that describes it. The four types
  the retired `design-debate` preset provided (`debate`, `option`, `claim`,
  `position`) get the same treatment: the preset is named, the two remedies
  (plain `log` items linked by `follows:`/`supersedes:`, or the four types
  declared in your own `refdes-schema.yaml`) with it. Like the `constraint` →
  `bound` hint this sits next to, the advice fires only in a schema that
  actually has the `log` type.

- A retired id resolves in `GET /api/item/<ref>`, and in the VS Code extension's
  id lookup. `docs/ids.md` promises that "every place that answers 'what is
  REQ-PWR-001?' answers it", and `editors/vscode/README.md` that "hovering the id
  you have from a schematic or a commit message tells you which item it is now",
  but `_find_item` tried only the `project.items` dict key and `item_by_ref`, so a
  retired id answered `{"error": "no item matches 'REQ-PWR-007'"}` with a 404, and
  `itemsById()` — keyed on `item.id` alone — meant `provideHover` returned nothing
  before it even asked. `refdes ls REQ-PWR-007` has resolved that spelling to the
  live item since #150, so the CLI and the editor disagreed about the same id.
  `_find_item` now consults `project.former_ids` after the live spellings and
  returns the live item, echoing the item's own key (or display id) as the handle
  rather than the retired spelling; `itemsById()` indexes each row's `former_ids`
  in a second pass, so a live id still wins any collision, which is what `refdes ls`
  does with one. Hovering a retired id now shows that item's card, including the
  `_formerly known as …_` row it already rendered for the live id.

# revise now rewrites flow-style `type:`/`section:`/`prefix:`/`id:` values

`refdes revise` only saw these four keys when each sat alone on its own
line, so a value written inside a one-line flow mapping -- a YAML item
`- {id: BND-001, type: bound}`, a `defaults: {type: bound, prefix: BND}`,
a flow section marker, or Markdown front matter `{id: BND-001, ...}` -- was
left behind while the run reported success (or renamed the id but not the
prefix, leaving the file disagreeing with itself). Flow mappings now rename
in place, quoted scalars included (`type: 'bound'` is the same type, and
keeps its quoting style).

Two spellings are refused with an error naming the file and line, never
silently mis-edited: a flow mapping that spells the same key twice (YAML
last-wins makes any rewrite a guess), and anything the single-line rewrite
cannot reach -- above every check, a post-rewrite guard re-parses the
rewritten text and refuses (rolling back, and leaving `--dry-run` with the
identical report) whenever any item, defaults or section marker still
carries an old type, section type, prefix, or old-prefixed id. "Nothing to
do -- mapping does not apply" is now a claim about the parsed project, not
about which spellings the regexes happened to match.

- `refdes revise` validates a type rename's target in both directions but not a
  link rename's: `links: {refines: narrows}` on a project declaring no
  `narrows` rewrote every `refines:` line to `narrows:` and reported success,
  and because an unknown link verb is only a warning (not the `unknown type`
  error that rolls a type rename back) nothing downstream noticed — every edge
  the rename touched had silently stopped being an edge. A link rename onto a
  verb the project doesn't have is now refused up front, before anything is
  written, with the remedy named. A verb counts as known from either end of the
  edge, so `refines: refined_by` is still accepted, and `refdes standard
  upgrade` is exempt so a bundled migration can still rename a verb the current
  version has never heard of (hardware v2's `equivalent` -> v3's `drop_in`).

- `refdes revise <mapping-file>` on a file that doesn't exist (or isn't a
  file, or doesn't parse as YAML) died with a raw `FileNotFoundError` /
  `IsADirectoryError` / PyYAML traceback and exit 1, past the `except
  SchemaError` that turns a bad mapping into the exit-2 the exit-code table
  promises. All three are now refused in `load_mapping`, before the project is
  even loaded, with a one-line `error: no such mapping file: PATH` /
  `error: mapping file could not be parsed: PATH: <detail>` and exit 2.

- `refdes revise` refuses the one read-only layout it was still renaming through:
  a single unwritable item file that holds **only a reference** to the item
  being renamed, while the renamed item itself sits in a writable sibling file.

  Every other read-only layout already rolled back — the whole tree, `items/`,
  a read-only subdirectory — because `apply()` writes the rename's own file
  rewrites through a hook that refuses on the first unwritable file. This one
  slipped past that guard for a structural reason: the read-only file holds no
  id the rename moves, so the rename's rewrite pass never plans a write for
  it. The display half of its `DISPLAY-ID@key` composite moves one step later,
  in the post-rename refresh, which went through the *load-time* write path —
  the one that degrades with a warning by design, because key minting and
  reference expansion are a normalisation nobody asked for.

  So the refresh dropped that file's planned rewrite, said nothing, and the run
  renamed ids in the writable files, left a structured composite naming the
  retired id, reported it as `1 prose mention(s) ... (a rename never edits
  prose)` — it was never prose, it was the reference the refresh was supposed
  to move — and exited `0`. `docs/cli-reference.md`'s destination table already
  promised a refusal and a full rollback here; this makes that sentence true
  for the last layout it was false for.

  The fix is the smallest one that reaches it: the post-rename refresh now
  refuses the way the rename's own writes do (`cannot write <file>
  (read-only tree?)`, exit `1`, whole transaction rolled back), and the
  `--dry-run` preview reports the same refusal instead of previewing a clean
  run. Load-time callers keep degrading exactly as before — minting a key on a
  read-only file is still a warning, not a failure.

  Exit code is unchanged (`1`); this is a refusal where there was a silent
  success, not a new code.

- `refdes revise` no longer prints "rolled back." over a half-applied rename
  when the post-rename display-half refresh is refused on its *second* file.
  Reproduced with `REQ-001` referenced from `items/dec_a.md` and
  `items/dec_b.md`, `dec_b.md` made `0444`, and a `REQ -> BUD` prefix rename:
  the refresh walks its files in path order, so `dec_a.md`'s write landed,
  `dec_b.md`'s refusal raised, and the handler rolled back — but its rollback
  restores `refresh_rewrites`, and that list was filled by code that runs only
  *after* the refresh returns. It was still empty, so nothing the refresh had
  already written was put back: `req.yaml` went back to `id: REQ-001` while
  `dec_a.md` stayed rewritten to `satisfies: [BUD-001@key]`, a structured
  composite naming the id this very operation retired and took back — the
  exact state the previous fix's changelog says it eliminates — and exit 1
  said the tree was "exactly as it was found". The comparison against the
  pre-rename snapshot now runs before the rollback as well as after the
  refresh, so the refusal path restores every write that landed; with two or
  more referencing files and a refusal on any but the first, the tree is now
  byte-identical to how it was found. That snapshot is also no longer gated
  to prefix renames: the refresh runs for *every* mapping kind — a `fields:`
  rename reaches it on the still-old-schema tree, since the full validation
  that would catch the moved field runs only after it — and a first-round
  review caught that with the snapshot gated, the comparison iterated an
  empty dict and the same false "rolled back." survived every
  `types:`/`fields:`/`links:`/`citation_keys:` mapping. The snapshot is now
  taken for every mapping, and the same two-referencing-files refusal is
  tested for a `fields:` rename as well as a prefix one. The printed refusal
  is unchanged — only now it is true — with one addition on a tree that
  cannot be re-read mid-rollback: a file whose re-read fails with an I/O
  error is named as left and possibly rewritten, not rolled back silently
  and not allowed to escape as a traceback over the half-applied rename.
  (`revise.apply`, findings TXN-ROLLBACK-001 and the PR #179 review.)

- `refdes revise` now refuses a mapping file with an unrecognised top-level
  section instead of silently ignoring it. Every section it reads is `.get()`-ed,
  so anything else in the file vanished: `ids:` — the obvious thing to reach for
  when you want to rename one item, which `revise` cannot do, since it renames
  ids only as part of a `prefixes:` rename — made it print `nothing to do --
  mapping doesn't apply to this project` and **exit 0** having renamed nothing
  (verified). A file mixing a recognised section with an unrecognised one was
  worse: the recognised half was applied and the rest dropped without a word
  (verified). Both now stop before any project load, with a one-line `error:`
  naming the section and listing the five that are accepted — `types:`,
  `fields:`, `links:`, `prefixes:`, `citation_keys:` — and exit 2, the
  configuration-error class the exit-code table in the CLI reference gives a bad
  input file, through the same handler that already turned a missing or
  unparseable mapping file into that exit. `--dry-run` refuses identically, so
  the plan can no longer read as "nothing to do". An `ids:` mapping is also
  pointed at what does rename a single item: edit the item's `id:` by hand,
  after a writable `refdes check` has expanded references to composite form so
  they follow the rename. `refdes revise --help` and the CLI reference now list
  `citation_keys:` too, which both had been omitting while the bundled
  standard's own `migration.yaml` uses it.

- **The schema reference stopped claiming a bare `doc:` is a configuration
  error.** The `doc:` section listed "`doc: 42`, `doc: [a, b]` and a bare
  `doc:`" as errors naming the block path, while the `differs_from:`
  section -- three paragraphs later -- said a bare `differs_from:` is *not*
  one, "like a bare `doc:`". The code agrees with the second sentence only:
  YAML null reads as no definition at all (`configcheck.definition` and
  `schema._doc_text` both return `""` for None; a scratch project with a
  bare `doc:` loads and builds fine). The `doc:` sentence now names the two
  wrong-typed shapes as errors and the bare key as not one.

- A `refdes-schema.yaml` type whose name is 11 characters of the key
  alphabet, such as `12345678901:`, no longer crashes `refdes check` with a
  `TypeError` traceback. YAML reads an all-digit name as a number, and the
  config loader was the one loader that did not keep such a scalar spelled as
  written, so the type name reached the schema as an int. It now loads under
  its own name, with the usual three-character prefix (`123`), like every
  other type.

- Seals: the *first* seal file a project writes (`.refdes/log-seal.yaml` on
  the first sealing build) now gets the same file mode a plain write would
  give it — the umask default — instead of the private 0600 its temp file was
  created with. A rewrite has always carried the existing file's mode over,
  but with no earlier seal file there was nothing to carry, so a group-shared
  project (umask 002) got a `.refdes/` where `schema.json` and the write lock
  were group-readable and the one file holding the append-only guarantee was
  not. The seal file's own mode is still left exactly as it was by any
  rebuild, deliberate or not.

- **Accepted reseals now leave durable audit evidence.** `refdes build
  --reseal` appends an event to the existing seal file with the item, UTC
  timestamp and old/new hashes, and `refdes audit` displays it after later
  builds. Repeated edits and accepted removals preserve earlier events;
  key adoption and hash carry-forward preserve the history too. Preview
  reseals (`--dry-run`/`--no-write`) record nothing and say so. Prior reseals
  cannot be recovered from a seal file that already lost their old hashes.

- A new append-only entry is no longer sealed in a build that reports an
  ERROR attributed to it. Sealing it over the broken text turned the fix
  the error itself asked for into "modified since it was sealed" — the
  author was punished for following instructions. The entry is reported
  once ("LOG-001 was not sealed because it has errors; it will be sealed
  on the first clean build") and seals on the first later build where it
  is error-free. The rule is per-entry, not per-build: an error on some
  other item never stops a healthy entry from sealing, and project-level
  diagnostics (attributed to no entry) never block sealing either.
  Entries without errors seal exactly as before; nothing else about
  sealing changes.

- Serve: the three `POST /api/assets` refusals that share `kind="sealed"`
  (upload *for* a sealed entry, replace of a file a sealed entry references,
  capture of a bare reference a sealed entry writes) carried three
  incompatible `details` row shapes, so a client reading one key on a sealed
  row could find it missing on the other two. Every sealed row now carries
  the same core — `item`, `source_file`, `srcs` (the references naming the
  file in question, empty for an upload *for* the entry), `sealed`, and `why`
  — and a branch adds its own keys on top of the core, never instead of it
  (the capture row keeps `src` and `resolves_to`). Nothing was renamed or
  removed, so readers of the old keys keep working.

- `section:` that names no outline entry now suggests the title the author
  meant, in more of the ways a person actually gets it wrong. Finding P2 of
  `in-prog-logs/pdf-picker-exercise.md` (low): the "closest outline titles" the
  `FAILED` line has always promised came from `difflib.get_close_matches` at its
  default 0.6 cutoff, which is calibrated for typos of similar length and is
  **silent on a truncated title** — the near-miss a person makes retyping a
  heading out of a datasheet's table of contents. Against that report's
  8-entry outline, `Therma`, `Electrical` and `Ordering` are prefixes of real
  entries and got **no** suggestion at all (0.480, 0.556 and 0.571 against
  `Mechanical Data`'s 0.800), while `Mechanical` got one. The same threshold
  also produced the wrong answer: `Regulatory Information` suggested
  `'Thermal Information'` **first**, because 0.683 > 0.625 for the correct
  `'Regulatory'`. The hint is now ranked by how the mistake was most likely
  made — the same title differing only in case, then one that is a prefix of the
  other, then one contained in the other, and only then difflib's spelling
  similarity — so a near-miss of the same length cannot outrank an exact
  wording apart from case. All three empty cases now name their entry, and
  `Regulatory Information` names `'Regulatory'` first. Still a hint: matching
  stays exact and case-sensitive, so nothing here resolves a title that did not
  match, and at most five titles are named, as before. `docs/markdown.md` now
  says which order they come in and that the closest one is never resolved for
  you.

- A conflicting `refdes serve` save of a source-value accept no longer
  deletes a *successful* save's pin. Reproduced by driving two cooperating
  accepts of the same item with the second's lockfile write landing in the
  window between the first's `.refdes/citations.yaml` write and its late
  revision check: the loser correctly returned `409 conflict`, but its
  rollback restored the lockfile bytes *it* had read — the pre-accept ones —
  so the winner's body, which names its pin, was left on disk with the pin
  gone, and `refdes check` failed the project with
  `calc '...': source(..., ...) has no locked value`. The accept's whole-file
  lockfile write cannot move inside the cross-process check-and-replace
  section without holding that lock across the candidate gate (which the save
  path itself notes "can take seconds"), so the rollback was made safe
  instead: `_LockfileWrite.rollback` now re-reads the lockfile and restores
  its snapshot only while the file still holds exactly the bytes this writer
  wrote; if another writer replaced it, the rollback leaves the file alone,
  which is the design's own inert-pin posture
  (`docs/design/editor-source-picker.md` §4) rather than a destroyed landed
  save. Single-writer refusals are unchanged — there the file still holds
  this writer's bytes, so the byte-identical rollback the §4 tests pin still
  happens. Pinned by
  `tests/test_serve_sources_accept.py::test_a_conflicting_accept_does_not_unpin_a_save_that_already_landed`.

- Concurrent saves through separate `refdes serve` instances now serialize the final file revision check and write. A stale save receives a conflict instead of reporting success and overwriting another save; staging files also have unique names so concurrent writers do not collide on a shared temp file.

- `POST /api/items/create` now reads an empty `id` the way
  `GET /api/create/preview` always has -- as "not given" -- so a create
  body with `"id": ""` takes the next free id instead of answering 422
  (`'' is not shaped like a display id (a PREFIX-NNN form such as
  REQ-042)`). The two routes disagreed on the same empty string: the
  preview collapsed `?id=` to the auto plan while the POST handed it to
  `CreateRequest` as an explicit override, which made the one save that
  could not go through exactly the one the preview had just promised --
  an empty id box on the create form. A non-empty malformed id (`"   "`,
  `"not-an-id"`) is still refused, on both routes alike; the id layer's
  "explicit overrides are honoured verbatim or refused, never
  renumbered" posture is unchanged.

- `GET /api/create/preview?workspace=<name>` now refuses a workspace the built
  project does not know: a name that is neither registered in the project's
  `workspaces:` registry nor the resolved workspace of any of its items --
  the exact set `GET /api/items?workspace=` has always accepted, checked by
  the same function (`serve.filters.validate_facet`, made public for this one
  call site) and answered with the same `400` and message: `workspace: no
  such workspace 'nosuchws' in this project; known workspaces: product-a,
  product-b`. (An item counts by its *resolved* workspace, which
  `workspaces.resolve()` only ever assigns from the registry, so on a built
  snapshot the accepted set is the registry's.) It used to ignore the unknown
  name and answer `200` with the *unscoped* suggestion, so a direct API
  caller asking about a workspace that does not exist was pointed into some
  other workspace's file tree with nothing said about the scope it ignored
  (run-9 finding R9-F3). The gate is on the scope itself, so an unknown
  workspace paired with an explicit `destination` is the same `400` -- that
  pairing used to answer `200`, the named file winning and the ignored scope
  going unmentioned. The browser editor cannot send an unknown name -- its
  New Item form lists only registered workspaces -- so this is the
  scripted-caller path. Unchanged: a known workspace (with and without
  `board`, with and without `destination`), an absent or empty `workspace`,
  every other preview parameter, and `refdes ls --workspace <unknown>`,
  which keeps printing `no items match`.

- `refdes serve` now lets a refused request's body drain briefly before
  closing the connection, so clients see the 4xx (405/403/411/413/415)
  instead of a connection reset. Every refusal is decided on the request
  headers, before the body is read, and the old close landed while the
  client was still writing: the socket sent RST instead of FIN, and a
  Windows client discards its buffered response on the abort — the
  recurring `WinError 10053/10054` in the serve tests, reachable in
  principle by any client (curl, a browser) uploading to a refused route.
  The drain is bounded (2 MiB, 0.25 s per connection), so a client still
  cannot make a refused request buffer an oversized body.

- The browser editor's routes report a lock failure as a refusal instead of
  crashing. `serve/edit.py` documents that a project write lock the filesystem
  will not host becomes an ordinary refusal on every editor writing route, but
  the item-creation route had no handler at all — an unwritable project root
  turned a create into an unhandled `LockUnavailable` (a 500 from the editor
  route) — and the source-pin accept caught only `LockUnavailable`, so any
  other `OSError` the lock raises on its way in escaped the same way. Both now
  come back as `refused: could not lock <project> for writing: ...`, the
  spelling every editor save already used. Tests in
  `tests/test_citations_lockfile_locking.py`.

- `serve`: a lockfile `sections:` value that is not a page number is now
  reported on the PDF citation panel, not a dead handler. The page the
  lockfile resolved for a citation's `section:` used to be read with a bare
  `int()`, so a record like `sections: {Intro: nope}` — which loads, because
  the lockfile validator types the `sections:` mapping but not its values —
  crashed the handler with `ValueError: invalid literal for int()`, leaving
  the browser with no response on the page route and taking the picker's
  file listing down with it. The value is now read by the shared page
  grammar (the same one a `page:` is checked against, so an oversized digit
  run is refused there too): the picker opens page 1 and the citation names
  the bad value and the fix, `refdes fetch --update --path <path>` to
  re-resolve it — the same posture the panel already keeps for a `page:`
  that is not a page, a page past the document's count, and a section
  resolved against other bytes. Valid numbers, YAML integer or string, open
  the resolved page as before.

- `serve`: an oversized page/row/token on the Editor's PDF citation
  routes is now a refusal, not a dead handler. A `page`, `row` or
  `token` query longer than 64 digits — e.g. the 5000-digit value a
  stray paste can produce — used to crash the handler inside `int()`
  (`ValueError: Exceeds the limit (4300 digits) for integer string
  conversion`), so the browser got no response at all
  (`RemoteDisconnected`) while the equivalent short garbage (`page=abc`)
  answered 422/400. The page route now answers its documented 400
  ("page must be a positive integer"), the proposal route its
  documented 422 ("must be an integer >= N for a PDF pick"), the accept
  path refuses the same way, and a 5000-digit `page:` in a citation
  loads as a named check error instead of a traceback. The 64-digit
  bound is the grammar's own, not the interpreter's conversion limit
  (default 4300, disable-able, smallest non-zero limit 640 on CPython
  3.13): a 65-digit page is refused under every setting, and accepted
  values are unchanged below the bound.

- `refdes serve --port P` can now be relaunched on its own port while the
  previous launch's sockets are still finishing their close. A listener bound
  without `SO_REUSEADDR` refuses its own port for as long as one of its old
  accepted connections still lingers in TIME_WAIT (up to a minute), so
  crashing or killing a serve that had a page open -- then starting it again
  on the same `--port`, the ordinary scripted recovery -- could fail with
  `cannot listen on 127.0.0.1:<port>: Address already in use` for a minute
  after nothing actually held the port. The bind now allows that reclaim
  (POSIX only; on Windows the flag means bind-over-anyone, so there the
  strictness stays). A port that is genuinely held -- by another live serve,
  or by any other process -- is still the same refusal and exit 2, though on
  macOS/BSD (standard BSD `SO_REUSEADDR` semantics, as in Python's own
  `HTTPServer` default) a listener on the wildcard address does not block a
  loopback bind.

- `serve --token-file` Ctrl+C race: the launch file is now written only
  once a clean stop is armed, so Ctrl+C the instant the file appears stops
  cleanly. `--token-file` is documented as "removed when serve stops cleanly --
  Ctrl+C or SIGTERM", and a scripted client's readiness signal is the file's
  existence (`until [ -s file ]`). Serve used to write the file at construction,
  *before* it entered the `try/except KeyboardInterrupt` that turns Ctrl+C into
  an exit 0. A SIGINT landing in that gap is an uncaught KeyboardInterrupt, and
  CPython's top-level behaviour for one is to re-raise SIGINT with the default
  action: the process died by signal 2 (returncode -2) and left the bearer
  credential on disk. The window is real and narrow -- a stress loop reproduced
  it at ~3% under CPU contention (10/300, token left behind every time), which is
  how `test_token_file_is_removed_when_serve_stops` failed on main's CI (run
  42651482508). The write now happens inside the guard, so "the file exists"
  always means "Ctrl+C is safe". After the fix the same 300-run stress finished
  0/300 signal-kills and 0/300 credentials left behind.

- `refdes serve` now sends each response as a single write with TCP_NODELAY
  set on the accepted connection, so a refusal's reply can no longer sit in
  the server's stack while its linger window expires and the close turns
  into a connection reset -- the windows-latest flake that replaced a
  refusal's 4xx with WinError 10053/10054 (run 42606063274).

- `refdes serve` now treats a `SIGTERM` as a clean stop, the same as Ctrl+C.
  Finding N4 of `in-prog-logs/user-sim-release-gate-run3.md`: `--token-file`
  exists so a script can read the launch credential instead of scraping stdout,
  and the ordinary scripted stop is `kill $pid` — a `SIGTERM` — which was the
  one signal nothing handled. So the one line the flag's own `--help` promised
  ("removed when serve stops cleanly") was true of Ctrl+C and false of the stop
  a script actually sends: a credential-shaped file holding a token that
  authenticates nothing stayed on disk after every scripted run. `kill $pid` now
  exits `0` and removes the file, as Ctrl+C does, and removes the preview temp
  directory with it. The handler is installed for that launch only, never at
  import, and it raises `KeyboardInterrupt` so the stop takes the one existing
  shutdown path rather than a second copy of the teardown. Only a signal that
  cannot be caught — `kill -9` — still leaves the file behind, and the next
  `--token-file` at that path rewrites it as before.
- On Windows this is unchanged, deliberately: `signal.SIGTERM` exists there and
  registering a handler for it succeeds, but nothing can deliver it —
  `Popen.terminate()`, `taskkill` and `os.kill(pid, SIGTERM)` all end in
  `TerminateProcess`, which no handler intercepts. So no handler is installed
  there (rather than installing one that provably cannot run), a Windows
  `serve` stopped that way leaves the file behind exactly as a hard kill does,
  and the new test is skipped on `nt` for the same reason the Ctrl+C clean-stop
  test already was. The `--help` text and the stdout line now name the two
  clean stops and the one that cannot be caught, on every platform.

- The editor's write route resolves retired ids. `GET /api/item/<ref>` has
  answered an id some item records in `former_ids:` since run-5 B5, and
  `_find_item` in `serve/edit.py` documented that it accepted "the same
  spellings the read API accepts" -- but its retired-id step was the one
  spelling it did not have, so `POST /api/item/REQ-000/edit` for an item
  `REQ-007` carrying `former_ids: [REQ-000]` returned 422 "no item
  'REQ-000'" while the read route found it. Both routes now run one shared
  resolver, `serve/resolution.resolve_ref` (extracted from the read route,
  not copied), so the spelling lists cannot drift: the dict key, the display
  id, the surrogate key, then a retired id. A retired id that is also a live
  display id resolves to the live item (the live lookups run first, as in
  `refdes ls`); a retired id two items claim resolves to nothing -- the
  write refuses and names both claimants, the read 404s. That is a real
  change on the read route: the map it used to consult keeps the first
  claimant of a contested id (`ids.collect_former_ids` reports the double
  claim as a build error but records the first claim, leaving only
  live-id collisions out), so a double-claimed retired id used to answer
  200 with that first claimant; both routes now refuse to pick. A retired
  id found nowhere keeps the ordinary "no item" refusal. A save that lands
  under a retired id patches the item's CURRENT spelling (a retired id is
  not in the file) and the applied response now carries the item's live
  `id` and
  `handle`, so the browser can correct its ref -- the same correction
  `GET /api/item/<retired>` already hands back. A conflict under a retired
  id keeps its diff: the conflict screen plans the draft against the
  item's live handle, not the retired spelling (which is not in the file),
  so the author whose disk moved sees the same side-by-side as on any
  other edit.

- **A malformed `differs_from:` on a field of a `sets:` entry is a
  configuration error now, wherever it comes from.** Through the bundled
  standard (base or preset, which skip `configcheck`), such a field of a
  set *no type includes* was checked by nothing at load -- it never becomes
  `FieldSpec`s, and the vocabulary page renders raw set dicts -- so it
  surfaced as a raw `dict(42)`-style TypeError/ValueError while *rendering
  the page*. It is now the same load-time SchemaError naming the path
  (`sets.<set>.fields.<field>.differs_from`) that every other
  `differs_from:` gets.

- A file that already mixed line endings is no longer normalized by a command
  that writes it back. Every write-back picked one ending for the whole file —
  `"\r\n" if "\r\n" in text else "\n"` — so a single CRLF line anywhere re-typed
  every untouched line around it, and a one-line edit produced a whole-file diff
  that was nothing but line endings. `refdes id`, key minting, link/check/calc
  expansion, `follows` freezing, `former-ids confirm`, `revise`, and
  `calc rewrite` now leave every line that survived the edit holding the exact
  bytes that used to terminate it: an LF file stays LF, a CRLF file stays CRLF,
  and a mixed file keeps its mix. A line the edit *adds* takes the ending of the
  line it was inserted above, so a new `key:` line in an LF front matter does
  not arrive wearing CRLF.
- `refdes former-ids confirm` no longer converts a CRLF item file to LF. It read
  the file in text mode, which had already rewritten every CRLF before the
  line-ending style was chosen — so this one lost the endings on *every*
  platform, not only Windows.
- `refdes standard upgrade` no longer restyles `refdes-project.yaml` to bump one
  number, and `standard add-preset` / `remove-preset` no longer restyle it to
  add or remove one entry. All three read the config in text mode and wrote it
  back through a bare `open(..., "w")`, so a CRLF config came out all-LF on
  Linux and an LF one came out all-CRLF on Windows. The edit itself is still a
  span edit: nothing outside `presets: [...]` or the one `version:` number moves.
- Creating an item in the browser editor no longer gives it CRLF endings when
  the file it is appended to is otherwise LF but happens to contain one CRLF
  line. The appended block takes the ending of the line it is appended after.
- `refdes stub-tests` no longer appends CRLF into an LF `stub-tests.md` on
  Windows, and `refdes standard add-preset`/`remove-preset` no longer append
  CRLF into an LF config. Both wrote the new lines in text mode, so the platform
  translated them a second time.
- The tool's own committed state files — `.refdes/ids.yaml`, the citation
  lockfile, captured-history objects and events, and `.refdes/schema.json` — are
  now written with the same bytes on every platform. They are regenerated whole
  and are meant to be committed, so their line endings must not depend on which
  machine last ran the command that wrote them; on Windows they were coming out
  CRLF where Linux produced LF. Baselines, seals, and the board manifest already
  behaved this way. Site HTML and the site manifest are unchanged: they are
  build output, and a Windows build is still expected to produce Windows line
  endings there.

- `refdes revision`/`release` now report a stamp refused by a full disk as a
  full disk. The stamp refusal (`error: cannot write .refdes/baselines/<name>.yaml …`)
  and the revision engine's carried-baseline refusal hardcoded the
  `(read-only tree?)` marker and the "make the tree writable" remedy, so
  ENOSPC and friends were answered with a permission hunt on a fully writable
  tree — the same false hint DIAG-WORD-008 (PR #230) removed from `id`'s
  write-back, in the two destination refusals that change did not reach
  (run-7 finding F14). Both refusals now pass the caught `OSError` through
  `model.destination_refusal`: the marker stays for a failure a read-only tree
  could produce (byte-identical, so CI filters keep matching), and for the
  rest the parenthetical is the operating system's own reason —
  `(No space left on device)` — with a remedy that says fix the reported
  failure. The seal-carry refusal of `rename`/`calc-rewrite`/`standard
  upgrade` keeps the marker: it is reported by `seal.save_seals` as a
  boolean, with no `OSError` to read a cause from. Pinned by injection tests
  in `tests/test_run7_f13_f14_f16.py`.

- **The standard-library status table says what `retired` actually does.**
  The `retired` row claimed a retired requirement or bound "drops out of
  coverage and its warnings entirely". Coverage it does -- the status gate
  (`coverable_statuses: [active]`) lives in the coverage builders alone --
  but nothing else goes quiet: a retired item's own diagnostics still fire
  (a retired requirement with a dangling `refines:` is still a build
  error). The row now says coverage and coverage's warnings about it, and
  says the rest does not.

- Docs: `standard-library.md` said the bundled standard ships **six** item
  types, in both the intro and the "What's in it" table, and omitted the
  `group` type (`GRP`) that `hardware@3` adds — the very type whose whole
  purpose is to be a named collection. The count is now seven, `group` is in
  the table, and the version-history list gained the `group`/`part_of:` change
  it was also missing. Verified against `refdes schema` in a scratch project
  pinned at `hardware@3`: seven types, and `part_of: [group]` authored by
  exactly `requirement`, `bound`, `decision`, `test`, and `component`, with
  `group` absent from every `satisfies:` target list. The separate claim that
  `hardware@1` has six types is correct and left alone.

- A `.refdes/` store file that is not valid UTF-8, or does not parse as
  YAML, is now a loud error naming the file everywhere it is read, not a
  raw `UnicodeDecodeError` or YAML parser traceback. This finishes what
  the history event files got (#207/#209) for the rest of the store:
  history *object* files (a capture that must save that exact snapshot --
  `refdes history capture` of that content, say -- now fails with a
  `HistoryError` naming it; a build, check, or serve with no capture
  pending never reads the file),
  log seals, the board/workspace manifest, the id ledger, baselines, and
  the citation lockfile's non-UTF-8 half. A corrupt
  `.refdes/keys-adopted.yaml` is no different: `refdes keys adopt`
  refuses with the file named and says to repair or delete it, and the
  marker's usual posture holds elsewhere -- an unreadable marker still
  simply means "not adopted".

- A directory in the place of a `.refdes/` store file is a clean error
  naming the path, not a crash. A directory named `*.yaml` under
  `.refdes/baselines/` killed every command with a raw
  `IsADirectoryError` traceback, and the `isfile`-guarded readers of the
  seal file, the id ledger, the board/workspace membership manifest, and
  the citation lockfile silently read a directory as "absent" -- an empty
  ledger, `{}` for the lockfile. Every store reader (baselines, seals, the
  id ledger, the membership manifest, the lockfile, and the history
  store's event and object files) now raises its own error naming the
  path; `refdes keys adopt` refuses a directory marker the same way.

- `refdes stub-tests` now says when its own load rewrote your files, the same
  way `refdes id` does. A run with nothing left to stub printed only "no
  coverable item is missing a verifying test" while the load on the way in had
  already minted `key:` lines and rewritten bare link targets into
  `DISPLAY-ID@key` composites (docs/design/keys.md §2) — your project changed
  and the tool reported a no-op. Such a run now leads with
  `(minted 3 key(s) and rewrote 1 reference(s) while loading)`. Nothing about
  when minting or expansion happens changed: a steady-state project, and every
  `--no-write`/`--dry-run` run, print exactly what they printed before.

- Unknown composite-key diagnostics now report a live display label's different or missing key, including possible key loss/regeneration, without falling back to that label. After confirming identity in git history, use `refdes keys restore DISPLAY-ID@ORIGINAL-KEY ...` to restore original keys transactionally; `--dry-run` and `--no-write` validate without writing. References and history remain intact, and adoption keeps its existing error gate.

- Fix: `refdes audit` on a project pinned to a pre-v3 standard printed an
  item's `on_change:` override as `timeline` in the overrides section while
  the schema section of the same report printed the standard's own `log` —
  one report, two spellings of the same mode, read as two modes. The
  override section now prints the spelling the file carries (`log` on a
  pre-v3 pin, the authored spelling of a canonicalised v3 override); the
  canonical `timeline` stays on the parsed override, so behaviour is
  unchanged. (#196 review c1)

- `serve` preview pane (#481 follow-up): the pane's `data-refdes-revision`
  used to be read from disk at response time while its task rows came from
  the server's last completed build, so an external edit that changed a
  task between the two let an author tick against the old list and save
  against the new bytes with no Conflict. The revision is now the per-file
  hash the snapshot recorded when the model behind the rows was built: a
  page built from old bytes names the old revision, so the save drafted
  from it cannot silently succeed against bytes the author was never
  shown.

- `docs/design/thread-workbench.md` §7a and `docs/design/browser-editor.md`
  now record the owner-approved static-site rule for the read-only task pane
  (2026-10-10): it is progressive enhancement — with JavaScript off the site
  still reads fully and the pane simply doesn't appear — and it shows the
  tip's task list read-only, no checkboxes that write, no token, no write
  API, so it stays within the rule that no editor control is emitted into
  `_site/`. The same Status-header pass names the §7a decisions and phases
  them as W5 (not started, blocked on living-notes-plan H6/H7).
- Stale design-doc references corrected against the current tree: the
  subcommand list in `docs/design/living-notes.md` §6 (`refdes history`
  exists today as the captured-history store command; `serve` and
  `calc-rewrite` were missing from the list), the engine-reserved /
  conditionally-overridable item keys and their `parse.py` line refs in
  `docs/design/browser-editor.md` and `docs/design/living-notes-plan.md`
  (item-level `history:` renamed to `on_change:`, which is now in
  `parse.OVERRIDABLE`; `RESERVED`/`OVERRIDABLE` live at `parse.py:40`/`44`),
  and the `README.md` line citation for the no-server / JavaScript-disabled
  promise in `docs/design/browser-editor.md`.

- A theme colour token set in both `site: tokens:` palettes with different
  values now keeps its light value: it is emitted in the generated
  stylesheet's `:root` block, so light mode shows the theme's light colour
  instead of the shipped stylesheet's default. Dark mode is unchanged (the
  dark value still wins in the `prefers-color-scheme: dark` block and under
  `[data-theme="dark"]`). Built-in themes were the visible case: every
  built-in sets every colour token this way, so selecting e.g.
  `theme: paper` used to render the default palette in light mode.

- **The thread projection's three states it could not tell apart (living
  notes H7b review).** `branches[].verdict` now carries a `state` —
  `resolved` or `conflicting` — because a folded `status` that *refused*
  between differing equal-distance declarations used to render as the same
  null as "nothing on this branch ever declared a status"; the conflict is
  now its own explicit state, the way `tasks.state` already distinguishes
  `ambiguous` from `undeclared` (the field fold grew
  `chains.fold_field_at_tip` to report it — the same recording
  `fold_tasks` uses, and `fold_at_tip` is now a thin wrapper over it, so
  the equivalence test against `resolve_current_with_source` still pins the
  walk). A declared-but-entirely-malformed task list now stays
  `tasks.state: "declared"` with a `malformed` count instead of reporting
  the author's empty `cleared` list. Each thread view also gained
  `captured`: the members the history store holds a live capture for, with
  the event's kind and its `occurred_at` when one exists (a
  `followed` or `followed-corrected` edge deliberately carries none), so
  H7b's capture line reads it instead of opening the store itself. And the docstring's "oldest-root first" claim
  about the thread list became what the code actually does: threads are
  ordered by their root's label.

- Two fixes to the `refdes serve` task pane's Save seam, from the run-17
  user-simulation report. Clicking **Discard** used to leave the **Save**
  button visible over an empty draft (its visibility recomputed only on the
  panel's `change` event, and Discard resets the checkboxes
  programmatically), inviting a no-op click: the pane's refresh is now
  wrapped with the Save button's redraw, so every refresh -- Discard
  included -- recomputes the button. And the conflict panel no longer lists
  ticks whose value already equals the file's ("yours open, the file has
  open"): only rows that differ (and the current rows you did not tick) are
  listed, and when none of your pending ticks conflicts with the file the
  panel says so in one plain line. The three outcomes -- Keep mine / Keep
  theirs / Copy it out -- are unchanged.

- Two fixes to the `refdes serve` task pane's save seam. A clipboard that
  refuses the "Copy it out" copy (a denied permission prompt is the real
  case: `navigator.clipboard.writeText` rejects asynchronously, which the
  surrounding try/catch cannot see) no longer surfaces as an unhandled page
  rejection: the refusal is swallowed, the read-only transcript textarea
  stands, and a refused clipboard costs the copy, never the pane. And
  "Keep mine" in the conflict panel no longer works from a stale choice:
  it used to re-store the tick pairs captured when the panel was shown,
  so ticks added while the panel stood open were silently dropped. It now
  reads the draft's pending ticks at click time, keeping the current draft
  under the current tip key and revision -- the three outcomes and
  "nothing merges" are unchanged.

- `{{tree board=}}`/`workspace=` scoped to a scope with no items now
  renders the same "No items in ..." note as the unscoped empty case,
  instead of a bare board label — a tree node with no count, no children,
  and no explanation.

- `{{tree}}` on a narrative page emitted an anchor inside an anchor. The block
  renders `tree.html`'s markup, where every item ID is already the text of an
  `<a class="ref">`, and the page linkifier swept over the whole page, found
  those IDs again and wrapped them a second time:
  `<a class="ref" href="grp-001.html" data-ref="<a class="ref" href="grp-001.html" data-ref="GRP-001">GRP-001</a>` —
  a start tag inside another start tag, a `data-ref` carrying a fragment of
  markup, and a stray `ref` attribute. A tag-depth scan misses it, because the
  inner `>` closes the outer tag first. `_linkify` already refused to touch
  `<pre>` and `<code>` for the same reason — code is already-marked-up text too
  — and now skips `<a>` regions as well, so a row is one link. An ID in the
  tree's own plain text (an item title mentioning another item, the
  `(expanded under ...)` hint) is still linked, as is every other block: a full
  before/after site build of a project using `{{tree}}`, `{{index}}`,
  `{{cascade}}` and `{{compare}}` on one page differs in the tree block's line
  and nowhere else, and this repository's own site build is byte-identical.

- `{{tree}}` now reports a build error when given both `board=` and
  `workspace=`: the pair silently intersected the two scopes, rendering a
  set no scoped report page has. `docs/blocks.md` always said "at most one
  of the two" — the block now enforces it. Give one, or give neither.

The project tree files an item under its own board, not under its first
group: a boarded item in a project-wide group now expands inside a group
node within its board's branch (referenced under the group's own
expansion), and every boarded item is guaranteed to appear in its board's
branch, expanded or as a reference. Groups with members on several boards
show a node under each board holding only that board's members.

- One dangling key, one diagnostic. A reference pointing at a surrogate key no
  live item declares was reported three ways depending on the shape of the
  reference, and only one of the three named the way out: a composite whose
  label happened to name a live item ended with
  `run refdes keys restore REQ-PWR-002@k7f3m2q9x4a --dry-run`, while a
  composite with a stale label and a still-bare key each ended with "Check git
  history before restoring the original key or removing the reference" — the
  same trap, sent either to the command that fixes it or to archaeology
  (run-5 gate finding F8). Every local shape now gets the same explanation and
  the same remedy, with the command spelled out with that reference's own label
  and key. A bare key carries no label — which item the key belonged to is the
  very thing the author has to go and find out — so its command uses
  `DISPLAY-ID@` for the label, the same shape `refdes keys restore --help` asks
  for, with this reference's own key already filled in, and says in words that
  the label still has to be substituted:

  ```
  ERROR   items/req.yaml:6 [REQ-002] — refines points at key '1qdn93k2nf4',
          which no item declares. The target may have been deleted or its key
          lost or changed. A reference resolves by its key alone, so check git
          history to confirm identity. If it is the same item, run `refdes keys
          restore DISPLAY-ID@1qdn93k2nf4 --dry-run`, replacing DISPLAY-ID with
          the item's display id, then repeat without --dry-run to restore the
          original key.
  ```

  The shared sentence says "a reference resolves by its key alone" rather than
  "the label is not used as a fallback", because for a bare key there is no
  label in the reference to fall back to and the old phrasing asserted one.

  What still varies is what is true rather than how it is said: when the label
  does name a live item, the report still adds that item's current key (or that
  it has none), which `docs/troubleshooting.md` promises. The imported-target
  ending stays different on purpose — `keys restore` writes a file in *this*
  project and cannot reach a key that lives upstream, so that shape still says
  to restore it upstream and names the docs page. Resolution itself is
  unchanged: the key resolves, the display label never does.

- The generated vocabulary page (`vocabulary.html`, `docs/vocabulary.md`)
  no longer claims an inverse link name like `verified_by:` can be authored
  on the far end -- builds reject it; it is a computed backlink. It also
  tells the truth about the rest: a required `body:` is enforced as a
  warning, `former_ids:` is written by `refdes former-ids propose
  --confirm` or by hand (never automatically on a re-mint), the `board:`
  path segment resolves only against the `boards:` registry, and a
  `section:` marker asserts the type of the items after it.

- **The VS Code extension activates on a current project again.** Its
  activation glob and its project-root walk both looked for `refdes.yaml`,
  which is retired, so in a project holding `refdes-project.yaml` the
  extension never activated and a command that needed a root could only say
  it found no config file. `editors/vscode/package.json`'s `activationEvents`
  is now `workspaceContains:**/refdes-project.yaml`, `findRoot()` in
  `editors/vscode/extension.js` walks up to `refdes-project.yaml`, and the
  warning reads "Refdes: no refdes-project.yaml found." Nothing to change in
  your project — the fix is entirely on the extension's side.

- The VS Code extension's id completion (after `[[` or a `PREFIX-` typed
  inline) now replaces exactly the id text already typed instead of VS
  Code's default word range, which does not treat `-` as part of a word.
  Accepting a completion while partway through typing a hyphenated id (e.g.
  `LOG-MAIN-0`) used to insert the full id after only the trailing run of
  characters since the last hyphen, duplicating the prefix
  (`LOG-MAIN-LOG-MAIN-001`); the same default range is also what VS Code
  filters the open suggestion list against as you keep typing, so entries
  that should still have matched stopped appearing past a hyphen.

- **`editors/vscode/README.md` no longer claims the extension has no test
  coverage.** It does: `tests/test_vscode_extension.py` runs with the project's
  suite and pins the extension's own invariants — the activation marker, the
  `refdes serve:` launch line, the `X-Refdes-Token` header, the item-view facts
  the hover renders, and the ban on a second write path — by reading the
  extension's source and cross-checking it against the server. The earlier note
  had searched `editors/vscode/` for tests, which is the wrong tree: this
  project's extension tests are Python, in `tests/`. The "Developing" section now
  says what the coverage is and what it is not: the real remaining gap is a live
  extension host (`@vscode/test-electron`), which
  `docs/design/editor-vscode-adapter.md` §7.2 defers to whichever slice first
  ships a webview, so the features still have to be exercised in a real VS Code
  instance.

- Writes on Windows no longer fail with "Access is denied" when another
  process (the server's poller, an editor, antivirus) briefly has the
  destination file open: the rename behind a save, a seal write, and
  every atomic store rewrite is retried for up to about a second before
  the write is refused. POSIX behavior is unchanged.

- `refdes work` now prints the same `(N malformed row(s) not shown)` note on a
  thread's authored-tasks heading that `refdes thread` prints. It used to print the
  bare heading, so a worklist entry whose declared task list held a malformed row
  silently showed one fewer open task than the author declared it has.

- `docs/design/thread-workbench.md` still said "W3 ('values') is in
  progress" three phases after it landed (`serve/server.py::_decorate_calc_values`,
  `static/preview.js`, `tests/test_serve_preview_values.py` are all in the
  tree). The Status header now names W1–W3 landed and points at their
  `in-prog-logs/` entries, §8's phase bullets say so too, and a note under
  §5 records the one place the shipped D1 is narrower than its row: dotted
  `ITEM.NAME` mentions in prose stay undecorated, because they are not prose
  syntax and a value beside them would be the pane implying meaning the site
  does not have (§3.3) — held open for Jared as the question of whether they
  become real site-side syntax first. `in-prog-logs/thread-workbench-w3.md`
  joins `thread-workbench-w1.md`/`-w2.md` as the phase's entry in that
  series, alongside the implementation log `wb-w3-values.md`.
- New test `test_a_real_publish_of_the_same_project_shows_none_of_it` pins
  the thread-workbench invariant (§4, "Never touches `_site/`") at the
  publish boundary rather than the serve one: the same sources a decorated
  preview was served from, run through `render_site`, produce a site with no
  workbench marker and the plain published `<code>12 V</code>`. A second
  test pins that a calc table with no `{{name}}` cited in prose gains no
  show-values toggle.

- `docs/workspaces.md` warns about the shared board/workspace name namespace
  where the registries are introduced, not three sections later. The collision
  is refused at load with a good message — `'power' is declared as both a board
  and a workspace — boards and workspaces share one namespace for generated
  report names (e.g. coverage-power.html); rename one of them`, exit 2,
  confirmed by running `refdes check` against a project declaring `power` twice
  (`src/refdes/schema.py:742-751`) — but the page only mentioned it in the last
  paragraph of "Overriding the derived value", which a reader reaches only after
  writing both blocks and hitting the error. The new "Workspace names share one
  namespace with board names" subsection sits directly under "Declaring
  workspaces", quotes the real error text and exit code, names the five report
  filenames that collide (`coverage-`, `document-`, `log-`, `references-`,
  `summary-` — the per-board and per-workspace loops at
  `src/refdes/render.py:1124-1265`, both keyed by the registry key), and says
  what does *not* dodge it: `path:` renames the `items/` segment, while the
  namespace that collides is the key. The duplicate paragraph in the override
  section is gone. A test pins the coupling — it triggers the real `SchemaError`
  and requires the doc to name `coverage-power.html` and to appear before the
  "The two-level layout" section, so neither the reason nor its position can
  drift silently (`tests/test_workspaces.py`).

- A malformed XLSX defined-name destination (one openpyxl's own `destinations`
  parser crashes on, like a bare `A1:B2` with no sheet) reported
  `invalid defined-name destination: 'NoneType' object has no attribute
  'group'` — a Python-internal with no mention of the offending destination.
  The message now quotes the destination text and says what a defined name
  must be: a cell reference to exactly one cell, like `Sheet1!$B$2`.

## [0.5.0] - 2026-08-21

### Added

- `hardware@2`, the first version bump since the standard library shipped.
  Three vocabulary changes, arriving as one version because they came out of
  one development cycle and none of them was ever published on its own:
    1. `constraint.title` is now `constraint.text`, matching
       `requirement.text`'s role as the type's one required content field --
       `title` was a short-label field with nowhere for a constraint's
       actual normative sentence to go but the optional, overflow-only
       `body:`. `preview` follows it, becoming `[status, text, limit]`.
    2. `constraint` is now `bound`, prefix `CON` -> `BND`, and `bound`
       additively gains `refines: [bound]` alongside its existing
       `derives_from: [requirement, bound]`. `requirement` and `constraint`
       read as near-synonyms in plain English -- a constraint colloquially
       *is* a requirement -- which is what produced the authoring mix-up
       this comes from; `bound` doesn't have that problem, and it names the
       `limit:` field that makes the type mechanically distinct. Before
       this only `requirement` could `refines:`, so a constraint narrowing
       another constraint had nowhere to say so; `derives_from:` stays,
       since the two answer different questions and only `derives_from:`
       may cross into `requirement`.
    3. `component.equivalent` and `component.alternate` are restricted to
       `[component]`, where v1 wrote both as `[]`. An empty target list
       means *unrestricted* -- which is what it deliberately means on
       `decision.blocked_by:` -- so v1's dictionary accepted `equivalent:
       [REQ-PWR-001]` on a component with no diagnostic at all, while the
       spec and every version of the docs said component -> component.

  `hardware@1` is untouched and still resolves exactly as it always has:
  this ships as a new pinned version rather than an in-place edit, since
  `standard.version: N` is byte-identical forever once released.

  `refdes standard upgrade --to 2` applies parts 1 and 2 to an existing
  project's item files and their ids. Part 3 renames nothing -- it only
  starts checking what is already written -- so there is nothing for the
  migration to rewrite, but the step still re-validates and will refuse,
  rolling back, if an existing equivalence no longer satisfies it, naming
  the offending link. Moving the pin by hand instead gets a diagnostic
  naming the type rename rather than a bare "unknown type 'constraint'."
  with no did-you-mean (the two names are too dissimilar for difflib to
  suggest anything).
- `refdes schema --graph`: Mermaid flowchart source for the project's
  actual type/link graph -- the same resolved schema `--json` emits, walked
  with a different renderer, so a preset or project overlay changing a verb
  can't leave a hand-drawn diagram silently stale. The worked example in
  [links](docs/links.md#starter-link-types) is generated from it.
- A generated site sidebar, replacing the top nav bar: narrative pages and
  project-wide reports first, then one collapsible group per board or
  workspace holding that scope's own pages and reports, boards nesting
  inside the workspace their items resolve into. A group renders
  pre-expanded when the page being read lives inside it, the current page's
  link carries `aria-current="page"`, and below a narrow viewport the whole
  tree collapses behind one "Navigation" line -- a CSS-only toggle, so it
  still works with JavaScript disabled. A page's own in-document contents
  list additionally highlights the section in view as you scroll, where
  JavaScript is available.
- A quoted bare-numeric `id:` (`id: "042"`) is expanded against the item's
  prefix by `refdes id` and frozen at exactly the number the author typed,
  rather than being handed the next free one. A number at or below the
  current high-water mark for that prefix -- already live, or burned by a
  since-deleted item -- is refused with an error naming the number to beat,
  never silently renumbered. An *unquoted* one is refused outright: YAML
  resolves a leading zero as octal (`id: 042` parses to 34, not 42), so by
  the time the value arrives it may already be the wrong number with nothing
  left to recover the intent from.
- An already-id'd item whose id doesn't match the prefix its own `type:` or
  `prefix:` would derive is now a build error rather than passing silently.
  Checked as "starts with", so a free-form category segment typed straight
  into the id (`CON-IO-004` against a bare `prefix: CON`) is correct, not a
  mismatch. Never auto-corrected: the id is the one string every link,
  backlink, and ledger entry is keyed on.
- `refdes revise <mapping-file>`: rewrites project-local vocabulary (type
  names, field names scoped per type, link verb names, id prefixes) across
  every item file in one operation, from a hand-written old->new mapping.
  `refdes standard upgrade --to N` does the same thing for a bundled
  standard's own version history, needing no hand-written mapping -- each
  standard version ships its own `migration.yaml` describing its delta from
  the version before it (`hardware@2`'s ships the renames described above),
  and a multi-version jump chains every intervening version's own delta in
  order rather than merging them into one combined rename. Both carry each affected item's content hash forward
  in every stamped baseline *and* seal file, id by id, so a purely cosmetic
  rename never looks like a content change or, for a sealed append-only log
  entry, a build-breaking seal violation. Refuses, rolling back cleanly,
  rather than guessing at an ambiguous mapping, an already-used target
  name, or a rename the current schema doesn't yet support. Baselines now
  also record which standard version they were stamped under
  (`Baseline.standard`), so a multi-version upgrade knows where an existing
  baseline started -- one stamped before this field existed is left alone
  (reported, not guessed at) during a chained upgrade rather than silently
  matched against whichever version happens to be current.
- `section: <type>` markers (finding 6, replacing the type-keyed `items:`
  mapping the finding originally proposed): a `- section: <type>` list entry,
  or a `section: <type>` fenced block in Markdown, asserts the type for every
  item after it until the next section or end of file, so a file mixing
  several types no longer has to restate `type:` on each one. Unlike
  `defaults: {type: ...}`, a section *asserts* rather than defaults -- an
  item inside one that names a conflicting type is an error, not a silent
  override, and a file-level `defaults:` naming a different type than an
  active section is likewise an error rather than a silent pick-a-winner.
  No `enforce_grouping:` setting was added: a section makes interleaved
  types within it structurally impossible rather than something to lint for.

### Fixed

- `refdes revise` and `refdes standard upgrade` refused to run on any
  project with a failing `checks:` result. A decision currently violating a
  bound is the tool working, not failing, and a state a real board sits in
  for weeks -- this repository's own sample project ships one deliberately,
  as the teaching example on the front page of the docs, and so could not be
  migrated at all. The refusal now covers what it was actually for: a
  document that doesn't validate (an item that doesn't parse, a missing
  required field, a link pointing at nothing, a schema the data no longer
  satisfies), where a hash change caused by the rename really could hide
  behind an already-broken build. A rename moves the arithmetic and the
  limit together and cannot change a check's verdict.
- A registered board with no items was given a full set of six report pages
  describing nothing, three of which the nav then declined to link -- so
  they were unreachable as well as empty. The mirror image of the
  boardless-items fix in 0.4.0: there, items with no page; here, pages with
  no items. A *populated* board with no log entries had the same problem one
  report down, getting a `log-<board>.html` nothing pointed at. Which
  reports exist for a scope now comes from one function that both the nav
  and the renderer read, so the sidebar and the output directory cannot
  disagree in either direction. Workspaces get the same treatment.
- This repository's own sample project reported six "no board" warnings on
  every build, one per design-log entry: the `log` type declares its own
  `board` field, so the reserved `board:` override the other Board A folders
  use cannot reach it, and the file sat in `items/log/`, which is not a
  registered board. Moved to `items/board-a/log.yaml`, where the path itself
  matches the registry. Content hashes are unchanged, so all six seals
  migrated into the board's own seal file untouched.
- A check against a limit in an offset temperature unit (`<= 85 degC`, one
  of the six forms the limits table documents, and about the most obvious
  constraint a board has) aborted the whole command with an unhandled
  `pint.OffsetUnitCalculusError` traceback -- from `check`, `build`, and
  `index` alike. The crash was in the margin calculation, which divides a
  temperature *difference* by a temperature *reading*; there is no honest
  fraction to report either way, since 45 degC of slack under an 85 degC
  limit is 53% on the Celsius scale and 13% in kelvin, so this joins the
  two cases a margin was already undefined for. The check itself was never
  in question and is unchanged, as are absolute scales (`<= 350 K`) and
  ranges (`0 degC .. 60 degC`), which still get real margins.
- `refdes id` reported "allocated REQ-002" and "allocated 1 id(s)" directly
  below the error saying that id could not be written into the source, and
  recorded it in the ledger's `allocated:` list and burned its number -- so
  the next run gave the item a different id and the burned one stood for
  nothing. A refused write-back touches nothing, so it is no longer counted
  as an allocation anywhere, and the item stays pending for a later run.
  Per item, not per file: a neighbouring entry that can be written still is.
- The `refdes release` readiness-gate table picked a stream per row (FAIL to
  stderr, everything else to stdout), so under redirection -- CI, where it
  matters most -- the table arrived split across two files with its ordering
  lost. It is one block of output and now goes to one place.
- `refdes check --help` and the CLI reference both claimed `check` writes
  nothing to disk. It refreshes `.refdes/schema.json`, like every other
  command that loads the project. Reworded to the guarantee that actually
  holds: nothing of the project's own is written.
- A `---`-fenced block partway down a multi-item Markdown file whose YAML
  didn't parse -- or parsed to something that isn't a mapping -- was skipped
  with no diagnostic at all. The item vanished from the project, its body
  text folded into the previous item's, and the build exited 0 with zero
  errors. The file's own head block always reported both conditions; every
  later block now reports them identically, at the real failing line.
- Deleting a sealed append-only entry was undetected. Editing one was
  already a build error, but removing it outright produced a clean build, a
  clean `audit`, and an orphaned hash left in the seal file forever --
  the louder half of the same tamper-evidence question. Now reported the
  same way, with the same (optionally board-scoped) `--reseal` escape hatch,
  which drops the orphaned seal. An id still live under a different board,
  or claimed by another item's `former_ids:`, is present rather than
  deleted and is not reported.
- `refdes revise`/`refdes standard upgrade` never rewrote a block-style
  link target list (a bare `key:` with `- TARGET` entries under it) -- only
  flow style had ever run through the engine. That didn't leave those
  references merely untouched: the rewritten project then had a dangling
  link target, so the whole operation refused and rolled back for any
  project writing its links the idiomatic way, reporting the symptom and
  nothing about the cause.
- Both also reported success while leaving prose mentions of a renamed id
  pointing at nothing. Prose is still deliberately never rewritten --
  editing a sentence, including a sealed one, is not a rename's business --
  but every mention that no longer resolves (to a live item, or through some
  item's `former_ids:`) is now listed with its file and line, across items
  and narrative pages alike.
- An explicit `null` on an enum field no longer bypasses its schema default
  and the enum check that skips any `None` value -- it's coalesced into
  absent, same as an omitted key, and reported when it happens.
- `refdes id` no longer inserts a second `id:` key when run on an
  already-scaffolded bare `id:` placeholder -- it fills the existing key in
  place, in both the YAML-list and Markdown front-matter write-back paths.
- The generated JSON Schema no longer hard-rejects a field `refdes check`
  only warns about -- `additionalProperties` on a type's merged schema node
  is permissive, matching the CLI's actual leniency.
- Every generated `.vscode/settings.json` used to point at the same relative
  `yaml.schemas` path, so two refdes projects open in the same VS Code
  session could validate one project's files against the other's schema.
  `refdes init` now writes an absolute, project-specific path.
- A malformed YAML file always reported `line 1`, regardless of where the
  problem actually was -- not a fallback, wrong for every parse failure past
  the first couple of lines. Both catch sites now read the real location off
  the exception. A bare `>`/`>=` value (read by YAML as a folded-block-scalar
  indicator, not a comparison, on any field) now also gets a targeted hint
  telling you to quote it. `limit:`'s generated JSON Schema fragment carries
  `examples` showing the quoted forms, verified against the real
  `yaml-language-server` to actually surface as editor completions.
- A multi-item Markdown file only ever reads its very first block as
  `defaults:`. A `defaults:`-shaped block anywhere else used to be silently
  misparsed as a malformed item -- an "unknown field 'defaults'" warning, and
  every item after it silently kept whatever type came from the *original*
  leading defaults, wrong or not. Now an error naming the mistake, pointing
  at `section: <type>` as the fix.

### Breaking

- **The bundled standard moves to `hardware@2`, and `constraint` is now
  `bound`.** The id prefix moves with it, `CON` -> `BND`, so this touches
  every id, every link target, and every `checks:` entry pointing at one.
  `constraint.title` is also now `bound.text`, and
  `component.equivalent`/`alternate` no longer accept a non-component
  target. `refdes init` pins `version: 2` from now on.

  **A project pinned at `version: 1` is completely unaffected** and stays
  that way until it chooses otherwise -- that is what pinning is for. To
  move: `refdes standard upgrade --to 2`, which rewrites the item files and
  their ids, carries content hashes forward in every stamped baseline and
  seal so the rename doesn't read as a content change, and refuses (rolling
  back) rather than leaving a half-migrated project. Prose mentions of a
  renamed id are deliberately not rewritten but are reported by file and
  line; recording the old id once in the replacement's `former_ids:` makes
  every one of them resolve again.

- **Three things that used to build clean are now errors.** Each was a
  silent failure rather than a lenience worth keeping:
  - deleting a sealed append-only log entry (editing one was already an
    error; removing it outright was not detected at all);
  - a `---`-fenced block partway down a multi-item Markdown file whose YAML
    doesn't parse (the item used to vanish from the project, its body text
    folding into the previous item's, with the build still exiting 0);
  - at `hardware@2` only, an `equivalent`/`alternate` pointing at something
    that is not a component.

- **The generated site's top nav bar is replaced by a sidebar.** Anything
  styling, scraping, or linking into the old markup will need updating. The
  tree is collapsible, marks the current page with `aria-current`, and
  collapses behind one line below a narrow viewport, still without
  JavaScript.

- **A scoped report page is only written when it has something to show.** A
  registered board with no items gets no report pages at all, and a board
  with no log entries gets no `log-<board>.html`; previously both were
  written and then left unlinked. A hand-written link to one of those URLs
  will now 404. Everything the sidebar links exists, and everything that
  exists is linked.

- **`checks[].margin` is `null` for a limit in an offset temperature unit**
  (`<= 85 degC`), where the command previously crashed outright with an
  unhandled traceback. Consumers already had to handle `null` for an `==`
  limit and a limit of zero; this is a third case, not a new shape.

- **`refdes id` no longer counts a refused write-back as an allocation.** An
  id it could not write into the source is no longer reported as allocated,
  no longer recorded in `.refdes/ids.yaml`, and no longer burns its number.
  Anything parsing the `allocated N id(s)` line will see a different count
  in that failure case -- and the id stays available for the next run.

## [0.4.0] - 2026-08-18

### Added

- Project lifecycle: `refdes revision <name>` cuts an internal checkpoint
  unconditionally (past the always-on error floor); `refdes release <name>`
  runs the full readiness gate and stamps only if it passes -- on failure it
  writes nothing and prints exactly what's blocking, since running it when
  you're not ready *is* the check (neither command takes flags). Both write
  `.refdes/baselines/<name>.yaml`, a content-hash snapshot of every local
  item -- re-stamping the same name with identical content is a no-op,
  with different content it's an error, since a name is a permanent label
  once written. The seven `release_gate:` rules (already parsed from
  `refdes-project.yaml`) are wired up: `draft_items`, `unpinned_citations`,
  `missing_vendored_copies`, `uncovered_requirements`,
  `unverified_requirements` (off by default for `release` -- boards go to
  fab to get tested), `info_check_failures`, and `unaccepted_board_moves`.
  `stamped_by` defaults to the OS username with zero git involvement;
  `baseline_identity: git_identity` opts into `git config user.name`,
  warning and falling back rather than erroring if it can't be resolved.
  `refdes audit` reports what's changed since the last revision (either
  kind) and since the last release (specifically) -- this is deliberately
  not the git-history layer: both are a directory scan and a hash
  comparison, no git object ever read. See
  [project lifecycle](docs/lifecycle.md).
- The standard schema library: a bundled `hardware@1` dictionary (six item
  types -- `requirement`, `constraint`, `decision`, `test`, `component`,
  `log` -- their fields, status lifecycles, and thirteen-verb link
  vocabulary) resolved live, by reference, into any project declaring
  `standard: {base: hardware, version: 1, presets: []}` in `refdes.yaml`.
  `refdes.yaml` never contains a copy of the standard's `types:`/
  `link_types:`/`field_sets:` -- only the pointer -- and the project's own
  overlay merges on top (add a field, remove one, redeclare an enum, add or
  remove a whole type, with a load-time error if the removal breaks
  something still relied on). `standard: none`, or omitting `standard:`
  entirely, is the explicit escape hatch: today's fully self-declared
  behaviour, unchanged. See [the standard library](docs/standard-library.md).
- `field_sets:`/`include:`: named, reusable groups of field definitions
  pulled into a type instead of retyped on each -- the mechanism the
  standard is itself authored with (`provenance`, `stewardship`), also
  available to a project's own custom types.
- An optional `design-debate` preset (`debate`/`option`/`claim`/`position`),
  bundled but not enabled by default, opted into with
  `standard.presets: [design-debate]`. Presets are peers: purely additive
  against the base and each other, with a name collision a hard load-time
  error naming both sides.
- `coverable:`, `coverable_statuses:`, and `verifying_statuses:` on any
  `types:` entry (standard or bespoke) -- engine-level coverage flags, not
  standard-specific plumbing. They replace three previously hardcoded
  behaviours in `compute_coverage()` (a fixed requirement/constraint type
  gate, a hardcoded `status == "retired"` exclusion, and detecting `test`
  items by type name). A type that declares no `coverable:` falls back to
  the old name-based convention with a one-time warning, preserving
  pre-existing behaviour exactly.
- `required_when:` on any field: conditionally required based on a sibling
  enum field's current value, or on a link being present
  (`required_when: {links: alternate}`), cross-validated against the fully
  merged schema at load time. Wired to `decision.rationale` via the
  already-parsed `require_rejection_rationale` setting in
  `refdes-project.yaml`.
- This repository's own sample project now declares
  `standard: {base: hardware, version: 1}` instead of hand-declaring its six
  types.
- `refdes-project.yaml`: an optional, committed, project-level settings file
  sitting next to `refdes.yaml` for presentation/behaviour preferences that
  aren't schema -- `sigfigs`, `item_layout`, `baseline_identity`,
  `require_rejection_rationale`, `publish_datasheets`, and `release_gate:`.
  Absent entirely, a project behaves exactly as before this change (see
  Breaking, below, for the one exception). `item_layout`,
  `baseline_identity`, `require_rejection_rationale`, and `release_gate:` are
  parsed and validated now for features landing in later steps
  (workspace-layer item layout, `refdes revision`/`refdes release`, and the
  `required_when` standard-library mechanism); they have no effect yet.
- `sigfigs` (default 4, range 1-15) replaces the hardcoded significant-figure
  count in calc results and check messages, resolved once at project load.
  Formatting also now prefers positional notation over `%g`'s scientific
  flip when only a couple of trailing zeros need inventing (606.0606 at 2
  sigfigs now renders "610", not "6.1e+02"); a number far enough past the
  requested precision (1234567 at 4 sigfigs) still renders in scientific
  notation.
- `publish_datasheets: true` copies `vendor: true` citation PDFs into
  `_site/assets/datasheets/<sha256><ext>` (flattened, not mirrored under
  `.refdes/vendor/`, since dot-prefixed directories are skipped by several
  static hosts including GitHub Pages via Jekyll).
- Workspaces: a `workspaces:` registry (an ownership boundary one level above
  boards), `item_layout: workspace` as the second of the two fixed layouts
  `refdes-project.yaml` already validated, an item-level `workspace:`
  override, a cross-workspace reference lint (`cross_workspace_severity`,
  default warning) that flags an authored link crossing into a workspace not
  marked `shared: true`, per-workspace pages, nav grouping (boards nest under
  their workspace), `--workspace` scoping on `refdes check`, workspace drift
  tracked in `.refdes/boards.yaml` and reported by `refdes audit`, and an
  eighth release-gate rule, `unaccepted_workspace_moves`. Entirely inert with
  no `workspaces:` registry declared. See [workspaces](docs/workspaces.md).
- Board-grouped site navigation: once `boards:` is registered, the top bar
  groups a project's pages and generated reports under each board's label
  instead of one flat list; a narrative page joins a board's group by tagging
  `board:` in its front matter. A project with no `boards:` registry renders
  the same flat nav as before.
- Append-only seals are now split per board: each registered board gets its
  own `.refdes/log-seal-<board>.yaml`, and `--reseal` optionally takes a
  board name to accept edits only to that board's own entries (bare
  `--reseal` still accepts everywhere). A project with no `boards:` registry
  is unaffected (single `.refdes/log-seal.yaml`, as before).
- `refdes check --board NAME` narrows which diagnostics print, and the item
  count in the summary line, to one board's own items -- the whole project
  still parses and every link still resolves regardless; a project-level
  diagnostic with no attributable item is never hidden by `--board`.
- Generated blocks, `{{index}}` and `{{cascade}}`: `{{index by="<field>"
  type="<type>"}}` groups a type's items into ID/Title tables by a field's
  current value (enum fields in declared-`choices:` order, dates
  chronologically, everything else lexicographically, with an `(unset)`
  bucket last); `{{cascade from="<id>" direction="down|up|both"}}` renders a
  bounded, rooted walk of the traceability graph, a revisited node rendering
  once more as a terminal leaf rather than erroring. Both are extracted and
  validated before markdown rendering, sharing the standard hover-preview
  linking; an unrecognized block name passes through as literal text, and a
  block shown as an example inside a fenced code block is left untouched
  rather than executed. `link_types:` entries gain a `trace:` flag (default
  `true`) controlling which verbs a cascade walks by default -- the bundled
  standard sets it `false` on `amends`/`records`/`supersedes`/`addresses`.
  See [blocks](docs/blocks.md).
- Figures: an explicit `id="..."` on a figure registers it in a project-wide
  registry and enables numbering; each rendered document numbers its own
  figures fresh in its own reading order; `[[fig:id]]` resolves to a linked
  "Figure N" (or a custom label) wherever both the figure and the reference
  are rendered together. `refdes check` now catches a dangling `[[fig:...]]`
  immediately, the same as a dangling `[[ITEM-ID]]`, instead of only
  discovering it on the next `refdes build`.
- `blocked_by:` link and its cascade report: a decision (or any type) can
  declare `blocked_by: [...]`; the report resolves each direct edge to its
  structural root, detects cycles as a hard build error, and flags a blocker
  that reached a settled status while the edge is still declared. Surfaced
  in `refdes audit` ("Blocked chains"), a panel on the blocked item's own
  page, and folded into `coverage.html`'s "claimed but not verified"
  warnings.
- Parts indexing (`parts.html`, plus per-board/per-workspace variants,
  broken out separately in `refdes audit`'s "Parts:" section) and part
  equivalence: `parts.html` indexes any type's `part_number` field and any
  citation's own nested `part_number` by exact string, so a part cited but
  never made into a component still shows up. `equivalent`/`alternate`
  links on `component` (already in the bundled standard) now render
  correctly for the self-inverse case (`equivalent`'s inverse is itself),
  merging outgoing and incoming declarations instead of showing the same
  claim twice.
- `refdes init`, `refdes new <type>`, `refdes schema --json`, and
  `refdes standard add-preset`/`remove-preset`: `init` writes a minimal
  `refdes.yaml` pointing at the standard (no copied `types:`/`link_types:`)
  plus a `.vscode/settings.json` wiring up `yaml.schemas`; `new` scaffolds an
  item's front matter for any type in the merged schema; `schema --json`
  emits a JSON Schema over the project's actual merged schema, written to
  `.refdes/schema.json` (gitignored) as a side effect of every
  project-loading command, with staleness detected by `refdes check`;
  `standard add-preset`/`remove-preset` edit `standard.presets:` in place as
  a minimal text patch, `remove-preset` reporting exactly what breaks before
  writing the change.
- VS Code extension: declares `redhat.vscode-yaml` as a dependency, so
  `items/**/*.yaml` gets full YAML-schema completion/validation from the
  association `refdes init` now writes; adds a third completion trigger for
  `.md` front matter, which that mechanism can't reach -- field and link key
  names, once the current item's type is known from context.
- `refdes stub-tests`: writes one multi-item markdown file per (workspace,
  board), one starter test item per still-uncovered coverable item in that
  scope (`verifies:` already pointing at it, the type's own default
  `status:`, an empty `method:` if the type declares one). Deduplicates by
  declared links, not text, so re-running never doubles up and deleting a
  stub makes its target eligible again.
- `former_ids:`, a reserved list field recording the id(s) an item replaces
  after a renumbering: `[[old_id]]` and a bare `old_id` (when it fits the
  ordinary `PREFIX-NNN` bare-reference shape) resolve to the declaring item
  with a visible "(formerly old_id)" marker; a former id colliding with a
  live id, or claimed by two items, is a build error; every former id is
  folded into the ID ledger so the allocator can never reissue it; `refdes
  audit` lists the full mapping.
- `refdes former-ids propose`: infers old-to-new id candidates by comparing
  the most recent baseline snapshot to the live project and scoring title
  similarity; shows every candidate with its confidence and writes nothing
  until specific old ids are named via `--confirm`.

### Fixed

- `refdes check`/`refdes build` now warn when an item resolves to no board
  (a `boards:` registry is declared but a path segment isn't in it), and
  treat a recorded board going away as drift -- both were previously
  silent, so a restructured `items/` tree could hollow out a board's pages
  with no diagnostic at all.
- A limit's parse-failure diagnostic now appends a hint when the
  unparseable text looks like several bounds run together in one sentence
  (two or more numbers plus a list-like conjunction), suggesting a split
  into separate constraint items.
- A `[[ITEM-ID]]` reference inside prose no longer produces nested
  duplicate `<a>` tags (the bare-reference pass was re-scanning the
  explicit-reference pass's own already-substituted HTML).
- A `{{index ...}}`/`{{cascade ...}}` directive shown as a literal example
  inside a fenced code block was being executed as a real block instead of
  left as text.
- Packaging: `standards/**/*.yaml` (the bundled standard library) is now
  included in the built wheel -- previously an installed, non-editable
  `refdes` would fail to resolve `standard:` at all, since the files it
  needs simply weren't shipped.
- Finding 9: a tolerance written on the wrong side of a calc declaration
  (`name : unit ± tol = expr` instead of `name : unit = expr ± tol`) now
  gets a diagnostic naming the fix (`a tolerance belongs on the right-hand
  side — ...`) instead of `unknown unit 'W ± 10%' in declaration`.

### Breaking

- The "satisfied but not verified" coverage warning now only fires for an
  item whose coverage stage is actually `satisfied`, not merely "not yet
  verified" (which also matched `addressed`). Latent since `constraint` was
  always coverable but never eligible for this warning; migrating a
  project's `constraint` type onto `coverable: true` (as the standard does)
  can surface it for the first time on an addressed-only constraint.
- Vendored citation PDFs are no longer copied into the built site by
  default. Manufacturer datasheets are generally copyrighted, so publishing
  them is now opt-in via `publish_datasheets: true` in
  `refdes-project.yaml`. With it left unset (or the file absent), the
  rendered citation links upstream only, same as an unvendored citation.
- `refdes check`/`refdes build`'s failing-`checks:` message now leads with
  the worst-case bound instead of the nominal value it previously (and
  incorrectly) reported -- e.g. `P_dens = 0.2366 W/in² violates CON-THM-001
  (<= 0.15 W/in^2)` is now `P_dens violates CON-THM-001: worst case 0.2366
  W/in² vs <= 0.15 W/in^2`, with `(nominal X)` appended only when a
  tolerance widens the check. Anything scripted against the old message
  text will need updating.
- Coverage diagnostics now aggregate: "nothing addresses, satisfies, or
  verifies this yet" and "satisfied but not verified" each collapse into
  one project-level summary line (pointing at `coverage.html`) instead of
  one warning per item; "satisfied but not verified" is additionally
  suppressed entirely when the project declares no verifier (`test`-like)
  items at all. A new `info` diagnostic severity was added, hidden by
  default and shown with the new `-v`/`--verbose` flag on `check`/`build`.
- An unpinned citation (no fetched record yet) is now reported at `info`
  severity, not `warning` -- it's the routine state before `refdes fetch`
  has run. Still promoted to error with `--require-citations`.
- Local image (`<img src>`) destinations in the rendered site are now
  content-hashed leaf filenames (`figures/curve.<hash>.png`) instead of
  mirroring the source path exactly. Ordinary `![alt](src)` markdown images
  are unaffected -- the rendered `<img src>` is rewritten to match
  automatically -- but a hand-typed link into `_site/assets/...` hard-coding
  the old, unhashed destination path will now 404.
- A project that adopts the bundled `hardware@1` standard (`standard:
  {base: hardware, version: 1}`) gets `coverable_statuses: [active]` on
  `requirement`/`constraint` and `verifying_statuses: [passing]` on `test`:
  a `draft`-status requirement or constraint now leaves coverage tracking
  entirely (no `coverage.html` row, doesn't count toward "N item(s) with no
  coverage"), and a `test` whose own status isn't `passing` -- including
  `planned`, both the standard's own default and what `refdes stub-tests`
  generates -- no longer counts as verifying anything it links to. A
  project not using the standard, or a custom type that doesn't declare
  these flags, is unaffected.
- This repository's own sample project migrated onto the standard:
  `decision.constrains` is now `constrained_by`, `requirement`/`constraint`
  status choices renamed `accepted` -> `active` (the standard's
  `draft`/`active`/`retired` enum has no `accepted`), and `REQ-PWR-003`'s
  self-referencing `derives_from` is now `refines`. Anyone using this
  repository's `refdes.yaml`/items as a starting template should expect the
  same renames on adopting the standard.

## [0.3.0] - 2026-08-11

### Added

- Asset pipeline: local `<img src>` references resolve, are copied into the
  rendered site under `assets/`, and support Quarto-style
  `{width=... caption="..."}` suffixes rendered as `<figure>`/`<figcaption>`.
  An opt-in `site.assets:` list in `refdes.yaml` copies directories verbatim.
- Datasheet citations: a new `citations` field type with hash-pinning and
  opt-in vendoring. Provenance (sha256, fetched timestamp, vendored flag)
  lives in a committed lockfile, `.refdes/citations.yaml`, and is never
  folded into an item's own content hash.
- `refdes fetch [--item ID] [--url URL] [--update]` — the only command that
  touches the network — to fetch and pin (and optionally vendor) datasheet
  citations.
- `refdes check --refresh` to scan for citation drift against upstream
  without touching the local cache; `refdes build --require-citations` to
  make a missing or unvendored citation a hard build error for CI.
- `references.html` (and a per-board `references-<board>.html`) listing
  citations by URL, and a Citations section in `refdes audit`.
- `item.citations` in `items.json`, exporting resolved citation provenance
  (state, sha256, vendored, pinned) per field.

### Breaking

- A local image `src` that doesn't resolve to a file on disk is now a build
  **ERROR**, not a warning. In 0.2.x this only produced a warning and the
  build succeeded; any existing project with a dangling image reference will
  now fail the build with a non-zero exit code. Fix or remove dangling image
  references before upgrading.

## [0.2.1] - 2026-08-11

> **Provenance note:** this release was published to PyPI by hand — the
> version was bumped directly in a locally-edited `pyproject.toml`, built,
> and uploaded with `twine`, bypassing `release.py`'s clean-tree check. The
> edit was never committed, tagged, or pushed at the time, so **no commit
> exactly reproduces the uploaded artifact**. The `v0.2.1` tag was added
> retroactively at `d12afb7`, the last commit on `main` before the upload
> (PyPI recorded the upload at 2026-08-11T21:46:06Z / 17:46:06 -04:00, ~30
> minutes after `d12afb7` and ~45 minutes before the next commit,
> `15e727c`). Treat this tag as a best approximation of what was published,
> not a guarantee of an exact match — the dirty working tree at upload time
> was never captured, so it may differ from the tagged tree in ways git
> cannot show.

### Added

- Rendered pages warn when a local `<img src>` doesn't resolve to a file on
  disk (this becomes a hard build error in 0.3.0).
- Multi-item markdown files: a single `.md` file can hold several
  `---`-fenced items behind a leading `defaults:` block, mirroring list
  files. Existing single-item files parse unchanged.
- `prefix:` is now a reserved key usable on an individual item, not just in
  `defaults:`.
- Opt-in board scoping: items are grouped into boards by their path under
  `items/`, declared via a `boards:` registry in `refdes.yaml`. Adds
  per-board document/coverage/log/summary pages, `.refdes/boards.yaml`,
  `refdes build --accept-board-move`, and board listings in `refdes audit`.
  Entirely inert with no `boards:` registry.

### Fixed

- ID allocation into flow-style YAML list entries (`- {text: ...}`) rewrites
  the mapping in place instead of corrupting the file.
- Coverage distinguishes "claimed" (an unsettled item says it satisfies a
  requirement) from "satisfied" (a settled one does), via an opt-in
  `satisfying_statuses:` type option.
- A misspelled link key (e.g. `sattisfies:` for `satisfies:`) now fails the
  build instead of silently dropping the traceability edge.
- The site build prunes stale output pages left behind by deleted or renamed
  items, via a build manifest, without touching files it didn't write.

## [0.2.0] - 2026-08-11

### Added

- Project summary view with check margins.
- `release.py`, a release script for the CLI and the VS Code extension that
  enforces version ordering, a clean working tree, and a PyPI-unpublished
  check before building.
- VS Code extension Marketplace metadata (icon, repository, homepage, bugs,
  keywords, gallery banner) and a registered publisher ID.

## [0.1.0] - 2026-08-10

### Added

- Initial release: typed items, units-aware math, and traceability for
  hardware design decisions.
- `.gitattributes` normalizing line endings so content hashes are
  line-ending independent.
- Author, licence, and project URL metadata.

[Unreleased]: https://github.com/Squishiba/refdes/compare/v0.7.2...HEAD
[0.7.2]: https://github.com/Squishiba/refdes/compare/v0.7.0...v0.7.2
[0.7.0]: https://github.com/Squishiba/refdes/compare/v0.6.1...v0.7.0
[0.6.1]: https://github.com/Squishiba/refdes/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/Squishiba/refdes/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/Squishiba/refdes/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/Squishiba/refdes/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/Squishiba/refdes/compare/v0.2.1...v0.3.0
[0.2.1]: https://github.com/Squishiba/refdes/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/Squishiba/refdes/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Squishiba/refdes/releases/tag/v0.1.0
