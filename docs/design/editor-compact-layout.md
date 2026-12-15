# Compact editor layout (browser editor, 2026-12)

Status: **agreed design, not implemented** (2026-12-05). Jared reviewed ten
rounds of mockups between 2026-12-03 and 2026-12-05 and approved the last one
("Looks fantastic"). This page records what was decided so each build slice
has one written target. The interactive mockup is the reference for anything
this page does not spell out.

## The mockup

`docs/design/editor-compact-layout/editor-mockup.html` is a static,
self-contained page. It loads `icons.js` and `data/items.js` from beside it,
so open it from that directory, not as a lone file. For example, run
`python -m http.server` in that directory, or use a `file://` URL with all
four files in place. The dark bar at the top switches between the proposed
layout and a screenshot of the editor as it was on 2026-12-03
(`before-current-editor.png`), and between the 20 example items of this
repo's own project and a generated 400-item project. Nothing in it saves.

`#r:` hash commands drive it into fixed states for screenshots and tests:
- `r:big`, `r:closed` (side panel collapsed) and `r:links;add` (the link picker open)
- `r:edit` (unsaved changes)
- `r:hover`, `r:hoverbad`, `r:hovercalc` and `r:rowhot`

`icon-sheet.html` shows the pixel icons at 2× and in toolbars. It also keeps
the alternatives that were turned down. **`icons.js` is the canonical icon
set**: where the sheet and `icons.js` differ, `icons.js` wins (the sheet's
"Divider" is the rejected ornament; the chosen divider is `---`).

What the mockup fakes, and the real build must not:
- The live calc evaluator is a toy that handles only V/A/W/ohm/Hz/s with
  k/M/m/u prefixes. The real results come from `POST /api/item/<ref>/calc`
  (`src/refdes/serve/static/live-calc.js` header).
- Link target types per verb are guesses. The real ones come from the schema,
  through `candidatesFor` in `pickers.js`.
- Incoming links, checks and coverage hold sample content.
- "Recent" items are in-memory.
- The "uses / used by" lists on the calc hover card come from the toy
  evaluator. Whether the server's calc response carries dependencies is
  unverified (see slice W8).

## What the editor looks like today

These are the parts the slices change. Checked against `main` at `3f3e7100`.
- **Shell:** `src/refdes/serve/static/index.html` has three columns:
  `#sidebar` (filters and the #502 browse tree), `#list` (item cards) and
  `#detail` (the item).
- **Item page** (`item.js`): the link pickers sit above the body (#501). Below
  the body textarea come the image and source pickers, then the live calc
  panel (`item.js:199-207`). After those come the Edit block (`editor.node`),
  Links (Outgoing and Incoming), coverage, checks, diagnostics, and a rendered
  preview iframe (`item.js:215-241`).
- **Format bar** (`formatbar.js`): it inserts markdown into the textarea with
  `execCommand('insertText')`, falling back to splicing `.value` plus one
  synthetic input event where that fails (`formatbar.js:106-114`). Bold, for
  example, inserts `**…**` (`formatbar.js:768`).
- **Navis panel**: `navis-panel.js:126` creates the toggle, and `style.css:218`
  fixes it at the top right of the viewport.

## Decisions

### D1. Two columns plus a side panel
The sidebar and the item list merge into one left column of about 310 px. It
can collapse to a 42 px rail with ☰. The item fills the middle. A docked side
panel on the right (D8) replaces everything that used to sit below the body.

### D2. The item list is always visible, and scope is a filter on it
The #502 browse tree is replaced. Under the search box, a scope row reads
`In [any workspace ▾] ▸ [any board ▾] ▸ [any type ▾]`:
- Each dropdown lists its values with counts.
- A level with only one value in the project is hidden.
- Changing a level clears lower levels that no longer match.
- A "clear" link resets all three.

The list under it is never empty because of navigation; it shows whatever
the scope, filters and search match. With nothing narrowed, the top shows up
to three **Recent** items (per browser), then "All items".

### D3. List rows are two lines
Line one has a status dot (red: failing check, amber: open), the bold id, and
the type (plus the board when the board is not scoped). Line two is the title,
clamped to two lines. These replace the cards.

### D4. A "needs attention" line, with other facets tucked away
Under the scope row, quick-filter chips such as `● 1 failing` and `● 1 open`
toggle the matching filter. Every other facet (stage, check, tag, source file,
blocked, links-to, …) moves behind a collapsed "Filters" disclosure. Active
filters show as removable chips above the list.

### D5. A compact item header
The header is the title (`ID — title`) plus the Navis button. Under it is one
metadata line: type chip, board chip, stage, check, and `file:line`.

### D6. Inherited fields shown as one line of text
Fields that are set on the item stay as inputs, in a two-column grid. Inherited
fields are collapsed into a single line: `Inherited: owner J. Bin · status
active — override`. "Override" turns them into inputs.

### D7. One Save bar for every change
A sticky bar at the bottom of the item pane appears only when something is
unsaved. It lists what is unsaved (fields, body, link changes) and holds
Discard and Save. Save is the only primary (blue) button in that bar. Drafts
are kept per item, so switching items is allowed and the other item's draft
is still there when you return; nothing is dropped silently. (A switch would
only be refused if a future change made it lose edits.)

### D8. A docked side panel with tabs that collapses to a rail
The panel is about 380 px wide, on the right. Its tabs are Links · Checks ·
Coverage · Preview, and it opens on Links.
- **Checks** holds checks and diagnostics. Its label shows the failing count.
- **Preview** holds the rendered preview and the "Open preview" link.
- **Collapsing** shrinks the panel to a 46 px rail of tab icons, with an
  animated width change of about 0.15 s. The toggle stays in the same
  top-right spot in both states, and its icon flips between collapse and
  expand. Clicking a rail icon opens the panel on that tab. The rail shows the
  link count and a red failing-checks count.
- **Narrow windows:** below 1200 px wide the panel starts as a rail.
- **Link summary line:** while the panel is collapsed, one line under the
  metadata summarises outgoing links, e.g. `governed_by BND-THM-001 ·
  part_of, refines: none · edit links`. The ids are clickable, and "edit
  links" opens the panel.
- There is no separate "Links" button in the header.

### D9. The link editor inside the Links tab
- **Outgoing:** one row per editable verb, showing the verb and its declared
  target type (`governed_by → bound`) and an "add" button. Current links are
  chips with ×. Pending adds are green chips and pending removes are
  struck-through red chips, each with an undo.
- **The add popup:** a type-ahead with at most 8 results. Each result is two
  lines (id and title, with the board on the right). Items on the same board
  come first. Already-linked items are greyed out and cannot be picked. The
  popup shows nothing extra until the author types. The candidates are the
  existing `candidatesFor` ones.
- **Incoming:** a read-only list of `verb  ID  title` rows. The ids are
  clickable.

### D10. Live calc results in a column beside the body (live calc style)
The body becomes a box with a header strip: "markdown" on the left and
"Live calc" (calculator icon plus a summary such as **4 results · 1 stale**)
on the right. Under the strip, the text sits on the left and a results column
on the right.
- **Size:** the column defaults to about 40% of the body, between 230 and
  340 px. A draggable divider resizes it, from 200 px up to 60% of the body.
- **Position:** each result sits level with the visual row where its calc
  span ends, including rows the text has wrapped onto. Results that would
  overlap are stacked down.
- **Row style:** each row is a tinted band with a thick left edge, at the
  body's font size, with the value in bold:
  - green with ✓: up to date
  - amber, showing `≠ stored`: stale
  - blue: not stored yet
  - red, with the message: error

  Fill is a bordered button.
- **Empty state:** an item with no calcs shows a hint with an example to
  type.
- **Toggle:** a "Calc" toolbar button shows and hides the column.
- **Unchanged:** the existing debounce, staleness guards and auto-fill rules
  in `live-calc.js` stay as they are.

### D11. Styled source
The body remains a plain markdown textarea. A highlighted copy of the same
text sits behind a see-through textarea (`color: transparent`, visible caret).
Typing, selection, undo, the format bar, live calc and drafts keep going
through the textarea, as today.
- **Styles:**
  - bold and italic shown as such, with the markers in light grey
  - headings bold and dark blue, at the same size as other text
  - strikethrough
  - list and quote markers in blue, quote text italic
  - inline code in a grey band, `:=` calcs in a blue band
  - `[[REF]]` blue and underlined, unknown ids red with a wavy underline
  - `[text](url)` links
  - Navi markers (`<!--navi: …-->`) in an amber band
  - fenced code blocks
  - `---` dividers
- **Constraints:**
  - Use the same monospace font and line height everywhere, and no change of
    font size, so the live calc rows stay level.
  - Redraw only when the text or the width changes.
  - Pad the copy by the textarea's scrollbar width, and keep scrolling in
    sync.
- **Check:** before landing, render the textarea's own text visibly over the
  copy and confirm every glyph and line wrap coincides.

### D12. Hover cards and cross-highlighting in the body
- **References:** hovering a `[[REF]]` for a quarter of a second shows a card
  with id, type, board, full title, a status dot, stage and check, an
  **Open** link, and the hint "Ctrl/⌘ + click to open". For an unknown id the
  card says "No item with this id in the project."
- **Opening:** Ctrl/⌘+click opens the item. A plain click only places the
  caret. Opening another item keeps this item's draft (D7): nothing is lost,
  and the draft is still there when you return.
- **Web links:** a `[text](url)` card shows the address. Ctrl/⌘+click opens it
  in a new tab.
- **Calcs, from the text:** hovering a calc span outlines it and its result
  row together. After the delay, a card shows:
  - the name and a status badge
  - the value in large type, plus `text says …` when stale
  - the expression and its unit
  - "uses" and "used by", if the server provides dependencies
  - a Fill button when fillable
- **Calcs, from the results:** hovering a result row outlines it and its span
  in the text.
- **Closing and redraws:** cards close on scroll, on Escape, or when the mouse
  leaves both the card and the span. The highlight survives a live calc
  re-render.

### D13. 1-bit pixel icons
Every toolbar and panel button gets an icon from `icons.js`.
- **The grid:** each icon is a 12×12 grid drawn at 2 px per pixel, so 24 px
  on screen, with `shape-rendering: crispEdges`. `#` is ink
  (`currentColor`) and `o` is the accent (`var(--accent)`, white on primary
  buttons).
- **Centring:** icons are centred automatically by trimming their bounding
  box.
- **The set:** bold, italic, strike, code, codeblock `{01}`, heading H₁,
  bullets, numbered, quote, hr `---`, link (two rings), table, image, source
  (book), calc (calculator), links (one lit node joined to two),
  navis (paper plane), filter, collapse, expand, checks, coverage, preview,
  save (floppy), discard, search and add.
- **Names:** every icon button keeps a `title` tooltip and an accessible name.

## Build slices

Each slice is one PR under the 350-added-line src/ gate. New CSS goes in a
stylesheet named for the slice, linked from `index.html` after `style.css`;
existing `style.css` rules are edited only when a slice changes them. Each
slice:
- updates the `docs/browser-editor.md` claims it makes false
- adds a `changelog.d` fragment
- writes node-harness tests red-first
- is checked in real Chromium

A slice that will not fit under the gate (slice CSS counts too) is split
into `a` and `b` PRs, each mergeable on its own. The worker stops and
proposes the split before widening anything.

Slices that touch the same region of `item.js` are chained, so that each
lands on top of the previous one:
- **The header region** goes W1 → W3 → W4. W3 builds the D5 header and moves
  the Navis toggle into it, using W1's icon. W4 then adds the D8 link summary
  line under W3's metadata line.
- **The region below the body** goes W6 → W4. W6 puts the live calc column
  beside the textarea. W4 then moves everything that is still below the body
  into the side panel tabs, and leaves the calc column where W6 put it.

| Slice | Decisions | Main files | Depends on |
|---|---|---|---|
| W1 icons | D13 | new `icons.js`, `formatbar.js`, Save/Discard, Navis toggle | — |
| W2a list column | D1 (left column), D3, Recent | `index.html`, `app.js`, `list.js` | — |
| W2b scope + attention | D2, D4 | `filters.js` (replaces the #502 tree) | W2a |
| W3 item header + Save bar | D5, D6, D7 | header and Save bar in `item.js`, `editor.js` | W1 |
| W4 side panel | D8 (shell, tabs, rail, summary line) | below-body region of `item.js`, new `sidepanel.js` | W3, W6 |
| W5 link editor | D9 | `links.js`, `pickers.js` | W4 |
| W6 live calc column | D10 | `live-calc.js`, body placement in `item.js` | — |
| W7 styled source | D11 | new `highlight.js`, `editor.js` (body textarea only) | W6 |
| W8 hover cards | D12 | `highlight.js`, `live-calc.js` | W6, W7 |

W7 (every D11 token class) and W8 (cards in both directions) are the slices
most likely to need the `a`/`b` split.

Open points, with defaults if nobody decides otherwise:
- **Navis toggle:** `navis-panel.js` floats its toggle at the top right of the
  viewport, where the side panel now sits. Default: the toggle moves into the
  item header (D5), and the Navis panel opens over the side panel as it does
  today.
- **Task pane:** the floating task pane (thread workbench) keeps its own
  placement. Check it does not collide with the side panel rail when W4 lands.
- **Narrow-window cut-off:** Jared has not chosen between collapsing the panel
  below about 1500 px and narrowing the calc column. Default: keep 1200 px
  and the 230 px minimum calc column.
