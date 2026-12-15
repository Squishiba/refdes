# The browser editor

`refdes serve` serves your built project as a static site *and* an editor
at `/edit/`. The editor is plain JavaScript and CSS shipped with refdes —
no Node, no build step — and every save goes through the same validation
the build runs, so the editor cannot put your project into a state the
build rejects. The command itself, the token-protected launch URL, and the
watch-and-rebuild behaviour are in the [CLI
reference](cli-reference.md#refdes-serve).

This page is the guide to the editing surface: the formatting bar, the
refdes insertion buttons, the live calc results column, the docked side
panel, the font setting, and what the editor refuses to save.

## Opening an item

The launch URL from `refdes serve` opens the site; the editor lives at
`/edit/` on the same port. The item view is one page — a form for the open
item. Its compact header is `ID — title` with the **Navis** button beside it,
followed by one metadata line (type and board chips, stage, check,
`file:line`, and the import/seal state). Fields set on the item are a
two-column grid; fields whose value is only inherited are folded into one
`Inherited: owner … · status … — override` line, and **override** turns them
back into the same controls. The body — shown as styled markdown behind a
see-through textarea (see [Styled source](#styled-source)) — and its
formatting bar follow, and one **Save** bar sticks to the bottom of the item
pane while anything is unsaved. A docked side panel on the right holds four
tabs — **Links** (the link editor: a row per editable verb with a type-ahead
**add** and the current links as chips, then the incoming links), **Checks**
(checks and diagnostics, with the failing-check count on the tab),
**Coverage**, and **Preview** (the rendered page, whose iframe is created
only when the tab is first shown). It opens on Links. The panel collapses to
a 46 px rail of tab icons that shows the link count and a red failing-check
count (the open tab is marked with an accent edge, and the link count moves
with pending link edits, not only after a save); the open tab and the
collapsed choice are remembered per browser, and a window narrower than 1200
px starts as a rail (an explicit expand lasts until the page reloads). While
the panel is a rail, one line under the header's metadata summarises the
outgoing links — `governed_by BND-THM-001 · part_of, refines: none ·
edit links`: verbs with targets list their ids (each opens that item), verbs
with nothing on them group as `…: none` (the verbs an editable item may use,
and the non-editable verbs a read-only item reports), and **edit links**
opens the panel on Links (an item with no editable link verbs says **show
links** instead). The line is one row: a long list clips with an
ellipsis and **edit links** stays in place. The line is absent while the
panel is open. It counts and lists links the way the Links tab's chips do
(one arithmetic, shared with the tab's count), so a pending remove drops its
id at once; a pending add names its target as soon as the editor knows it,
and reads `…` while the name is being looked up — a surrogate key is never
displayed. The filters and the item list share one left column: a search box on
top, then one scope row, then a scrolling list. The scope row reads `In [any
workspace ▾] ▸ [any board ▾] ▸ [any type ▾]`. Each dropdown lists its values
with counts; the workspace and board levels are hidden when the project has at
most one non-null value for them (a project without workspaces starts at the
board, a single-board project shows only the type). Changing a level clears
lower levels that no longer exist under it, and **clear** resets all three;
the choices are the same `workspace`, `board` and `type` URL filters as
before. Items with no workspace or board have no filter value, so their count
shows as a disabled option in that level and they remain under **any**.

Under the scope row is a "needs attention" line: **● N failing** and **● N
open** toggle the `check=fail` and `stage=open` filters, and a **Filters**
disclosure holds every other facet and text filter (stage, check, blocked,
tag, source file, links to, linked from, missing link verb). The disclosure
remembers on this browser whether it is open, and active non-scope filters
show as removable chips above the list. Each list row is two lines — a status
dot (red when the item's check is failing, amber when its stage is open, grey
otherwise), the bold id, and the type (plus the board when no board filter is
active), then the title clamped to two lines. **☰** at the top of the column
collapses it to a 42 px rail and back, and the browser remembers the choice.
With no filter or search active, up to three recently opened items appear
under **Recent** above **All items**; the list is keyed on the served
project. Recent shows only items present in the current list page, so in a
project larger than the page an older entry can be off-page and is skipped.
The **New item** form (see [authoring](authoring.md) for what each field
means) shares the page.

The create form has no formatting bar: the body there is a plain textarea.

## Styled source

The body is still a plain markdown textarea, but a highlighted copy of the
same text sits behind it and the textarea's own text is transparent, so you
read the styled version while typing, selecting and undoing in the textarea
exactly as before. What is styled: **bold** and *italic* with their markers in
light grey, ~~strikethrough~~, inline code as a grey band, calc spans as a
blue band once the live calc response has placed them, and headings bold and
dark blue at the same size as the rest. `[[ID]]` references (including a
`DISPLAY-ID@key` composite, `#field` fragment or `|label`) are blue and
underlined, and an id no item in the project has is red with a wavy
underline. The id list is a second `/api/items?limit=5000` request (the item
list sends no limit, so the server's default 500 applies), made once per page
and refreshed after a project rebuild: immediately if a body is open,
otherwise the next time one opens. It is never requested per keystroke;
nothing is marked unknown before it loads, and a truncated answer (more items
than the limit) marks nothing unknown either. `[text](url)` links are blue
and underlined, Navi markers
(`<!--navi: …-->`) sit in an amber band, fenced code blocks (``` or ~~~) show
as a grey block with no styling inside, `---` is a divider, and list and
quote markers are blue while quote text is italic. Everything uses one
monospace font, size and line height, and the copy's scroll follows the
textarea's, so the live calc rows keep their level. A read-only body (a
sealed item) stays a plain `<pre>`. A body that ends in a newline shows that
last empty line.

## Hover cards

The copy is inert — the see-through textarea receives every pointer event — so
a hover is hit-tested against the token spans' own client rects, including each
rect of a wrapped reference. Hovering a `[[ID]]` reference for a quarter of a
second opens a card with the id, its type and board (when set), the full title,
a status dot (red for a failing check, amber for an open item), the stage and
check, an **Open** link, and the hint *Ctrl/⌘ + click to open*. The fields come
from the rows the id list already fetched, never a request per hover. An id no
item has says *No item with this id in the project.* only once that list has
loaded complete; before it loads, or after a truncated answer, no unknown card
is shown, and a `fig:`/`cite:` namespace is not an item and gets no card.

Hovering a `[text](url)` link shows the address. **Ctrl/⌘ + click** on a
reference opens that item as a hash link — a plain click only places the caret,
and a drag still selects text — while on a link it opens a new tab with
`noopener`, but only for `http`, `https` and `mailto`; any other address
(`javascript:`, `data:`, a bare path) is shown with no open action. Cards close
on scroll, on **Escape**, on typing, and when the pointer leaves both the span
and the card; a card does not survive the item view being replaced.

Hovering a calc span (the blue band the live calc response placed) outlines
that span and its live-calc result row together immediately, on hover — the
outline is independent of the card and has its own short grace, so it stays
while you move between the span, the card and the row. After the quarter-second
delay a calc card opens. It shows the calc's name and a status badge (`up to
date`, `stale`, `no stored result` or `error`), the computed value in large type
with `text says …` when the span is stale, the expression and its unit, and a
**Fill** button exactly when the row has one (the same stale-plus-result-slot
gate live-calc uses). Hovering a result row outlines the row and its calc span
together, with no card (D12 asks only for the outline from the results side).
The outline is keyed to the calc's id, not to a DOM node, so it survives a
debounced recompute and a field edit without flickering. Auto-fill and **Fill**
rewrite the text, which clears it the same way typing does, and it clears when
the hovered span is deleted or edited away. The calc card and outline close on
scroll, Escape, typing and leaving both span and card, the same rules as the
reference and link cards.

The `/calc` row carries the name, status, computed value and message only, so
the card reads `text says …` from the server's own stale message and shows the
expression and unit by splitting the span's text at its delimiters for display
(the browser still evaluates nothing). It shows no `uses` / `used by`: that
response carries no dependency data, contrary to the mockup's toy evaluator.

## Formatting buttons

The bar sits directly above the body textarea. Twelve buttons cover the
markdown every body uses (all syntax is in the [markdown
reference](markdown.md)). Each button that has a matching 1-bit pixel icon
shows the icon instead of a text label; hovering it shows its tooltip /
accessible name. The table names each icon:

| Button | With a selection | With the caret only |
|---|---|---|
| **Bold** / **Italic** / **Strikethrough** / **Code** icons | wraps the selection in `**` / `*` / `~~` / `` ` `` | inserts the markers around a placeholder (`bold text`, `italic text`, `text`, `code`) with the placeholder selected, so you can type over it |
| **Code block** icon | wraps the selection in a fenced code block as its own paragraph, the text staying selected (a longer fence when the selection contains — or encloses whole — a ` ``` ` line); nothing happens when *either end* of the selection falls inside an existing fenced block | inserts an empty fenced block as its own paragraph, with the caret on the inside line so typing goes inside; with the caret inside an existing fence, the new block lands after that fence |
| **Heading** icon | cycles the line's heading level: none → `#` → `##` → … → six → none | same, on the caret's line |
| **Bulleted list** / **Numbered list** / **Block quote** icons | prefixes every line the selection touches with `- ` / `1. ` / `> `; pressing again removes it | same, on the caret's line |
| **Link** icon | wraps: `[selection](url)` with `url` selected; if the selection is itself an `http(s)://` URL, it becomes the target and `link text` is selected | inserts `[link text](url)` with `url` selected |
| **Table** icon | inserts a three-row skeleton (`| a | b |`, a separator row, an empty row) as its own block, with the first cell's `a` selected | same |
| **Horizontal rule** icon | inserts `---` as its own block | same |

Wrapping is layer-aware: a selection (or caret pair) that already carries
the marker removes one layer instead of adding a second, so **Bold** on
`**word**` unwraps to `word`.

Inline buttons wrap the exact selection. Block inserts (the code fence,
Table, HR, the calc fence skeleton) go in as their own paragraph, padded
with blank lines — and when the caret sits *inside* a fenced code block, a
block insert lands after the block's closing fence, so fences stay balanced.

Keyboard shortcuts, handled while the body textarea is focused:
**Ctrl/Cmd+B** (bold), **Ctrl/Cmd+I** (italic), **Ctrl/Cmd+K** (link),
**Alt+Shift+5** (strikethrough). There are no shortcuts for the code-fence,
heading, list, quote, table, or rule buttons. Every insertion — button,
shortcut, or picker — goes into the textarea the way typing does, so the
browser's own **Ctrl+Z** undoes it as a single step. (In a browser where the insertion
can't go through the native text path, the bar edits the textarea value
directly and shows the note: *Undo may need more than one step in this
browser.*)

## refdes buttons

Eight more buttons sit in the same bar, visually separated. They insert the
project's own syntax (the full syntax is in [markdown](markdown.md) and
[math](math.md)):

- **`[[ID]]`** opens a picker over the project's items — a
  `filter items…` box, one row per item labelled `ID — title`. Type to
  filter, use arrow keys and Enter to pick (Escape closes; focus always
  returns to the textarea). The picker loads a page of at most 5000
  items; on a larger project it says so —
  `showing the first N of total items -- the filter searches only these` —
  and the filter only reaches the loaded rows. A pick inserts `[[ID]]` at
  the caret, or `[[ID|your text]]` when text was selected — a labelled
  cross-reference, as in [links](links.md).
- **`[[fig:]]`** inserts a figure reference with the caret between the
  brackets, so you can type the image name.
- **Calc** (calculator icon) inserts a calc fence skeleton as its own block:

  ````text
  ```calc
  name = expr | V
  ```
  ````

  with `name` selected, so typing names it.
- **`:=`** inserts an inline calc span skeleton `` `name := 0 | V` `` with
  `name` selected.
- **`{{}}`** inserts a calc value reference with the caret inside the
  braces.
- **`Navi`** inserts a keyless Navi marker `<!--navi: text-->` with `text`
  selected, so typing replaces it; with a selection it wraps the selection
  (`<!--navi: your text-->`) and leaves it selected. A selection containing
  `--` or a newline is left untouched — a Navi is a one-line HTML comment
  and `--` inside one is not safe. The next writable command mints the
  marker's key ([markdown](markdown.md#navis-markers)).
- The **Image** and **Source** icons don't insert anything: they open and focus the
  images panel and the sources panel below the textarea — the image picker
  and uploader ([markdown](markdown.md#uploading-an-image-from-the-browser-editor))
  and the source-value composer
  ([markdown](markdown.md#picking-a-source-value-in-the-browser-editor)).

### The skeleton save gate

The calc skeletons are deliberately *invalid* until you fill them in, and
saving with them unfilled is refused — you cannot save a `name = expr`
calc into your project. Save shows the build's own message:

```text
blocked: the edit would leave 1 error(s): calc 'name': unknown name 'expr'
```

for the fence, and

```text
blocked: the edit would leave 1 error(s): inline calc name := 0 | V:
stored result missing; write '= <quantity>'
```

for the span, with the offending line listed. The Save bar stays visible
with its `Unsaved: …` line, the file on disk keeps its old bytes, and filling
in the name (and, for the span, a stored result `= <value>`) makes the save go
through.

## Live calc results

The body is a box. Its header strip reads **markdown** on the left and
**Live calc** (calculator icon) with a one-line summary — *4 results · 1
stale*, or *none yet* — on the right. Under the strip the text sits on the left and a
results column on the right, each row level with the visual line where its
calc span ends (including a line the text has wrapped onto); rows that
would overlap stack down. As you type, the draft is evaluated on a short
(0.4 s) debounce and one row appears per span with the computed value:

- a green row with ✓ when the span's stored result matches,
- a blue row when the span has no stored result yet,
- an amber row, `≠ stored`, when the stored result has fallen behind the
  expression (its tooltip says `stored result says 5 V, now computes 4 V`),
- a red row whose tooltip carries the build message when the span can't be evaluated.

The column defaults to about 42% of the body (between 230 and 340 px); drag
the divider to resize it between 200 px and 60% of the body. An item with
no calcs shows a hint with an example to type. The **Hide**/*Show* toggle
beside **Live calc** hides and restores the column and is remembered per
browser. The column scrolls in step with the text. The whole box can be made
taller (or shorter) by dragging the thin grip under it, between 320 px and
4000 px; that height is also remembered per browser.

The `auto-fill` checkbox is on by default: when a span
becomes stale, the panel rewrites the stored result in the textarea for
you, after you pause typing (~0.4 s). Every stale row with a result slot
has a **Fill** button, which applies the same rewrite to that span alone;
the checkbox only controls whether stale slots also fill themselves as you
pause. Rows are display and drafts only — nothing reaches the file until
you press **Save**.

## Link editing

The side panel's **Links** tab opens with one row per editable link verb,
showing the verb and the target type(s) the schema declares for it (for
example `governed_by → bound`, or `→ any type` when the verb accepts any
type). The item's current links are chips with a **×** to remove one. A
removal is a draft operation: the chip turns red and struck through, and its
**↶** puts it back. **add** opens a type-ahead; it lists nothing until you
type, matches ids and titles, caps at eight results, and puts items on the
same board first. Each result shows the id and title with the board on the
right; an item the verb already links is greyed out and cannot be picked.
Arrow keys move through the results, **Enter** picks one, and **Escape**
closes the popup and returns to **add**. A picked link becomes a green chip
with its own **↶**. The typed search and the open popup survive a re-render
caused by someone else's save. Saving sends the link operations through the
same draft as fields and the body — nothing is written until **Save**.

The incoming links are read-only `verb  ID  title` rows; an id is a link
that opens that item (and keeps this item's draft, like any item switch). A
read-only item has no editable rows, so its Links tab shows the plain
outgoing and incoming lists.

## Navis panel

The editor has a Navis panel: a **Navis (N)** button in the item header,
right-aligned beside the title (N = the number of active markers). With no
item open — the **New item** form, the empty selection, or a failed item
fetch — the button falls back to its old fixed top-right spot so the panel
stays reachable. It opens a list of the active Navis — short key, the
source item's id as a link to
that item in the editor, and the marker text — plus a **Show all (N)**
disclosure that also lists the archived ones. An archived row is tagged
`[archived]` and shows the text as snapshotted when it was archived; a
row whose marker was deleted is labelled `marker not found (file)`, and
a row whose marker text has moved since is noted *marker text has
changed since archived*. A keyed active row has an **Archive** pill; an
archived keyed row in Show-all has **Restore**. An orphaned archived row
keeps Restore disabled and points at the hand-restore path. A keyless
row has no button, and its key slot names the reason (*No key yet — use
Mint keys*). While the panel has any unkeyed rows it shows a **Mint keys
(N)** pill at the top; it writes a key into every unkeyed marker in your
item files (`POST /api/navis/mint`), refreshes the panel in place, and
reports what it minted — and any marker it refused to key (a YAML list
body, for example). Because the mint edits item files, a draft open in
the editor at Save time meets the conflict screen, not a silent
overwrite. The actions use the same serve routes as the CLI, with the
marker's full key in the request; the row's 6-character key is only the
display.

A successful action refreshes the panel in place and leaves it open —
the page does not reload, so an unsaved item draft survives it. A failed
request re-enables the clicked button and shows the server's message at
the top of the panel. A `--no-write` server disables every remaining
action — the mint included — for the rest of the editing session and
keeps its refusal shown. The message clears on the next successful
action and when the panel is reopened. The panel refetches when the
editor learns the project changed and each time you open it; Escape
closes it. The `refdes navis` CLI commands ([markdown](markdown.md#navis-markers))
remain available.

On 2026-11-05 the mint was verified in Chromium and Firefox against a
live `refdes serve`: **Mint keys (N)** counted the unkeyed rows, posted
the empty body, refreshed the panel in place with no reload, keyed the
rows it accepted (which gained Archive buttons), left a folded YAML list
body unkeyed, and showed the mint/refuse status line; item files changed
only by the key splices. With an unsaved draft open on a file the mint
edited, the minted key landed on disk, the draft was not written, and
Save met the conflict screen; a draft on a file the mint did not touch
saved with no conflict. A read-only server showed its refusal with the
mint and every action disabled and left the tree unchanged; the hostile
marker text stayed literal; the panel fit 375×640. Picking *Keep mine*
at the conflict screen writes your draft over the minted key — the mint
is reported, not silently kept, in that case. The earlier
Archive/Restore actions were verified in Chromium: the Archive button
posted the full key, the refreshed panel showed the server's response, a
hostile server error remained literal, and a read-only server showed its
refusal with every action disabled. Node tests cover the full action and
mint rule sets, including a refresh that lands after the 403.

## Font setting

The **Font** button beside the bar opens the `Editor font setting` popover:
the body editor's **family** (Mono, Sans, Serif), **size** (11–20 px,
default 12), and **line height** (Compact 1.35, Normal 1.5, Loose 1.7).
The setting is personal, not project data: it lives in the browser's
`localStorage`, applies to every item you edit, and survives reloads. A
corrupted stored value falls back to the defaults.

## Draft, save, discard

Everything you type, click, or insert accumulates as a draft. While the
draft is clean the Save bar is hidden; the moment it is dirty one bar appears,
stuck to the bottom of the item pane, listing what is unsaved — for example
`Unsaved: 2 fields, body, 1 link change` — with **Discard** and **Save**
(Save is the only primary button in that bar). **Save** writes it through the server
(one save per item, per edit you made) and the bar disappears. A draft
survives a page reload — it is kept in the browser tab's session — and
**Discard** restores the saved text. Drafts are per item: switching to
another item keeps this one's draft and shows the bar again when you return.
In the item list, a row for an item with unsaved changes carries a small
marker (tooltip and accessible name `unsaved changes`), so you can see which
items are still dirty while you are on a different one. It appears on the
first edit and clears on Save, Discard, or when the last pending change is
undone — including for a draft a page reload restored from the browser tab,
before you have opened that item again.
The moment the form becomes dirty it records the file revision it opened on,
so a rebuild started by someone else meets a conflict screen on your next
Save instead of overwriting their change; a form you have not touched follows
the file and adopts each new revision.

Saves are refused, with the reason shown in the editor, when the project is
[sealed or imported](design-log.md), when the file changed on disk
underneath the open form (the conflict panel shows your draft against what
is there now), and when the edit would leave the build failing — including
the skeleton gate above.

## Read-only items

A sealed [design-log entry](design-log.md) opens with no editing surface at
all: no formatting bar, no textarea, no Font button, no Save. The body
renders as static text and the item carries a `sealed — read only` badge
with the reason: *a sealed entry is append-only: a correction is a new
entry, not this edit.* The side panel is still there: its Links tab shows
the outgoing and incoming lists, Checks its checks and diagnostics, Coverage
its stage, and Preview the rendered page — only the link editor's add buttons,
the body textarea, the formatting bar and Save are absent.

## The preview task pane (threads)

The preview of a threaded log entry carries a task pane. A floating **Tasks**
button at the bottom-right of the page (invisible until JavaScript runs)
opens it: the thread's open tips as one tab each when the thread has forked,
the tip's task list, the verdict line, and a collapsed *Derived (auto clears
when fixed)* section. On an older entry the pane says
`viewing LOG-007 · tasks as of tip LOG-012`, so you can tell which entry's
list you are reading. The published site shows the same read-only pane; the
controls below are the live preview's addition.

### Ticking, and the per-tab draft

On a writable preview the pane's task rows have tick checkboxes. The pane
says what they do: `Preview: ticking a row changes this page only -- nothing
is saved.` A tick lives in the browser tab as a draft — the panel gains an
`N unsaved tick(s)` line and a **Discard** button, and leaving the page while
a draft is pending raises the browser's leave-page prompt. The draft is per
tab, not shared between tabs. **Discard** releases it: the rows return to the
state the page was rendered with, and nothing is written.

### Save

While the current tab has unsaved ticks, a **Save** button joins the panel.
One click sends the draft's ticks to `POST /api/item/<ref>/continue` (the
tip's surrogate key as the ref, the launch token from the page) and writes
**one new continuation entry** at the thread tip. The new entry copies the
tip's scalar fields and its whole task list with your ticks applied, has an
empty body, and carries a `follows:` to the tip; the same locked operation
records the predecessor's captured state (the `followed` event). On success
the draft clears and the page reloads onto the new tip. A refused save shows
the server's own message and keeps the draft for a retry.

### The conflict panel

If the tip's file changed after the page was built (someone else saved, or an
editor rewrote it), Save meets a conflict panel instead of writing. It lists
your ticks against what the file now says and offers exactly three outcomes:

- **Keep mine** — keeps your ticks, re-stamped onto the revision the file has
  now (a row that no longer exists is dropped, never re-invented); the page
  reloads with the draft still pending, ready to Save again.
- **Keep theirs** — releases your draft onto the current list; nothing is
  written for you.
- **Copy it out** — puts your pending ticks in a read-only transcript
  (copying it to the clipboard where the browser allows).

Nothing is merged automatically: the two lists are shown, and only a choice
you make moves the draft.

### What the pane will not do

- A built or published page (`_site/`, no `serve`) shows the read-only pane:
  no checkboxes and no tick module. Only the live preview of a writable
  `serve` gets the controls.
- A server started with the global `--no-write` flag ships the same read-only
  pane: it has no tick controls at all, not merely disabled ones.
- A tip without an `id:` (or without a surrogate key) has no save context, so
  no **Save** is offered; its ticks stay preview-only and the pane says so.

The command, its launch URL, and the `--no-write` flag are in the [CLI
reference](cli-reference.md#refdes-serve); the thread view itself is
[`refdes thread`](cli-reference.md#refdes-thread-lt-ref-gt).

## Where it is verified

The committed checks run the real served modules (the same
`formatbar.js`, `fontsetting.js`, `live-calc.js` the browser loads) under
node with a stubbed DOM — see `tests/test_editor_format_bar.py` and its
sibling `tests/test_editor_*.py` files — plus HTTP-level tests against a
live `refdes serve` (`tests/test_serve_editor_e2e.py` and friends); CI has
no browser job. The behaviours on this page were additionally verified by
hand, on 2026-11-01, in Chromium and Firefox against a live `refdes serve`
instance: the button set and shortcuts, insert/selection/placeholder
behaviour and native-undo single-step insertions, the picker, the skeleton
save gate, live-calc autofill and Fill, the font round-trip, and the
read-only rendering of a sealed entry.

The compact header, the inherited line with **override**, and the sticky Save
bar (D5-D7) were checked on 2026-12-05 in headless Chromium against a live
`refdes serve --no-write` at 1400 px: the header and metadata line, a field
edit, a body edit and a link add each showing the right unsaved line, Save
succeeding and the bar disappearing, and Discard restoring the saved text.
Node tests (`tests/test_editor_compact_header.py`) cover the same states and
the per-item draft across an item switch.

The docked side panel (D8) was checked on 2026-12-07 in headless Chromium
against `refdes serve --no-write` on a scratch project at 1400 px and 1100 px:
all four tabs, the failing-check and link counts, the lazy preview iframe,
collapse to the 46 px rail and a rail click re-opening its tab, the
narrow-window rail default with an expand surviving a re-render, a re-render
keeping the open tab, the panel scroll and focus in the link editor's
type-ahead, the Navis
panel opening over the panel, and a link add in the Links tab reaching the
Save bar (the save itself was checked once against a writable scratch copy).
The threaded preview's task pane renders inside the preview iframe, below the
panel's own chrome, so it does not collide with the rail. The rail's link
summary line was checked in the same run on a writable scratch project at
both widths: absent while the panel is open and present from the first paint
of a 1100 px rail, `verb id · …: none · edit links` over a ten-target verb
clipped to one row with **edit links** in place, an id click opening that
item, **edit links** opening the panel on the Links tab,
the rail's open tab showing the accent edge, and a
pending link add moving the tab's count with no re-render. Node tests
(`tests/test_editor_side_panel.py`) cover the same states, the summary
line's markup, and the side panel's scroll restore leaving a reader who
scrolls away alone.

The chip-style link editor (D9) was checked on 2026-12-07 in headless Chromium
against `refdes serve` on a writable scratch project at 1400 px: the verb row
and its declared type, the add popup listing nothing before typing and then
same-board-first results with the already-linked item greyed out, the keyboard
(ArrowDown/Enter/Escape returning focus to **add**), the green pending-add and
struck-through pending-remove chips with their undo, the popup and its typed
text surviving a revision-triggered re-render, and a saved add and a saved
removal in the item file. Node tests
(`tests/test_editor_link_editor.py`) cover the same states plus the
eight-result cap, the handle-not-composite rule and the truncated-page notice.

The reference and web-link hover cards (D12, first half of W8) were checked on
2026-12-07 in headless Chromium against `refdes serve --no-write` on a scratch
project at 1400 px: a reference card after the quarter-second delay, the same
card for a reference wrapped over seven client rects, an unknown id's card, and
web-link cards for `http(s)`/`mailto` (address plus hint) and `javascript:` (no
open action). Ctrl+click opened the item as a hash change and Cmd+click did the
same; a plain click only placed the caret; dragging across a reference selected
text and did not navigate. The card closed on Escape, on a textarea scroll and
on typing. Node tests (`tests/test_editor_hover_cards.py`) cover the same
states plus the close-on-leave timers, the destroy-on-replace path, and no
request per hover. The mockup's link cards show the click hint even for an
unopenable address and fake the open with a toast; this build shows no hint
there and really opens a tab.

The calc hover cards and cross-highlighting (D12, second half of W8) were
checked on 2026-12-07 in headless Chromium against `refdes serve` on a scratch
project at 1400 px with three calc spans, one stale and two adjacent on the
same line: hovering each span showed its card (name, `up to date` or `stale`,
the value, `text says 7 V` on the stale one, the expression and a **Fill**
button only on the stale row) and outlined exactly that span and its row;
hovering each result row outlined exactly that row and its span; the two
adjacent spans highlighted independently; and **Fill** through the card
rewrote the stored `7 V` to `6 V`, closed the card and cleared the outline.
Node tests (`tests/test_editor_hover_cards.py`) cover the same states plus the
touching-different-id ranges, the Fill-gate parity, and the recompute-survives
/ disappears-clears cases. A truly zero-separator pair (`` `a``b` ``) is one
multi-backtick code span by the server's own `code_span_ranges`, so the
browser fixture puts one space between the two adjacent spans; the merge rule
is tested against touching ranges directly.
