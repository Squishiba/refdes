// tutcontent.js — interactive-tutorial content for the refdes browser editor.
// Content only: no imports. The engine (tour.js, engine agent) reads
// HELP_TEXTS and TOUR_STEPS; demos are self-contained DOM built with
// createElement/textContent, styled ONLY by classes in tour-content.css
// (CSP: no style attributes, no innerHTML, no inline handlers).
//
// Demo contract: demo(host) appends its DOM to host and returns a cleanup
// function that removes the DOM it created and clears any timers.
//
// tour-content.css class parity — every class defined in tour-content.css:
//   tour-fake-list tour-fake-row tour-dot tour-dot-bad tour-dot-warn
//   tour-dot-grey tour-fake-id tour-fake-title
//   tour-inherit-line tour-inherit-label tour-inherit-name tour-inherit-value
//   tour-arrow tour-override-btn
//   tour-type-box tour-type-text tour-type-caret
//   tour-calc-col tour-calc-row tour-calc-check tour-calc-name tour-calc-eq
//   tour-calc-value tour-calc-errchip tour-calc-errmsg
//   tour-savebar tour-save-status tour-dirty-dot tour-save-btn tour-discard-btn
//   tour-tabstrip tour-tab tour-tab-on tour-cursor
//
// Selector citations (verified by reading the module sources in the main
// checkout at src/refdes/serve/static/; boards.js read via
// `git show origin/feat/boards-ui:src/refdes/serve/static/boards.js`):
//   index.html: .topbar 23, #project-title 24, nav a[href="#/"] 26,
//     a[href="#/new"] 27, a[href="/preview/"] 28, #git-badge 30, #banner 32,
//     #rail-toggle 36, #sidebar 38, #list 39, #detail 41
//   filters.js: facet .facet 78 / .facet-value 83, textFilter aria-label=label
//     96-103 (labels 335-338), scope-select aria-label "Scope by <level>" 241,
//     .scope-clear 256, .attention-chip 355, .filters-toggle 319,
//     .clear-filters 339, search input aria-label "Search" 372,
//     .active-chip 392, .active-chip-remove 394
//   list.js: .item-row 120, .item-dot(+.bad 132/.warn 133) 131, .item-id 135,
//     .item-draft 136, .item-type 144, .item-title 148
//   item.js: .item-heading 342, .item-chip 347, .link-sum-edit 199,
//     .field-grid 99, .field-cell 44, .inherited-line 63, .field-override 72,
//     .stage-strip 234, .preview-frame 476
//   editor.js: .savebar 112, .edit-status 114, button.save 115,
//     button.discard 120, .conflict 144, textarea.body-edit 297
//   formatbar.js: .format-bar 848, makeButton class "fmt-btn fmt-<op>" 838,
//     BUTTONS 800-813 (bold italic strike code fence heading list numbered
//     quote link table hr), REFDES_BUTTONS 748-756 (reference figure calc
//     value navi image source), aria-labels on the buttons 891/905
//   live-calc.js: .live-calc 96, .live-calc-headline 99, .live-calc-summary
//     105, .live-calc-show 107, .body-box-split 119, .body-box-resize 124,
//     .live-calc-row 392
//   sidepanel.js: .sidepanel 122, .sidepanel-tabs role=tablist 123-124,
//     .sidepanel-tab + data-tab 155-157, .sidepanel-count 169,
//     .sidepanel-toggle 180 (labels "Collapse/Expand the panel" 187)
//   links.js: .links-edit 388, .link-add-btn 212, .link-search 222,
//     .link-chip 167 (+.pending.add 181/.pending.remove 195), .link-remove
//     169, .link-undo 183, .link-incoming-row 56
//   create.js: .create-block 24, .create-type 52, .create-id 89,
//     .id-preview 91, .create-destination 93, .create-save 102
//   review.js: .review-panel 39, .review-load 72, .review-input 81,
//     .review-validate 90, .review-import 92
//   images.js: .images-edit 63, .image-filter 72, .image-drop 92,
//     .image-upload 104, .image-insert 271
//   navis-panel.js: .navis-toggle 152, .navis-panel 160, .navis-archive 96,
//     .navis-restore 77, .navis-mint 119
//   fontsetting.js: .font-setting-toggle 107
//   sourcepicker.js: .source-picker 15
//   boards.js (origin/feat/boards-ui): .boards-panel 23, .boards-add-name 37,
//     .boards-add-btn 49, .boards-row 95, .boards-count 106, .boards-rename
//     117, .boards-remove 125
//
// NOTE for the engine's index.html wiring: include
// <link rel="stylesheet" href="/edit/static/tour-content.css"> next to
// tour.css, or every demo renders unstyled.

export const HELP_TEXTS = [
  // ---- shell (index.html) -------------------------------------------------
  { sel: '.topbar', title: 'The top bar', text: 'This strip is the editor’s front door: the project name, links to the three main views, and the git badge. Everything you do in the editor lives under it.' },
  { sel: '#project-title', title: 'Project name', text: 'The name of the project this server is showing you. If it is not the project you expected, check which folder you ran refdes serve in.' },
  { sel: '.topbar nav a[href="#/"]', title: 'Items view', text: 'Click Items to get back to the browser: the filter sidebar on the left, the item list, and the item you have open. It is the view you will use most.' },
  { sel: '.topbar nav a[href="#/new"]', title: 'New item', text: 'New item opens the create form: pick a type, see the id it would mint, and press Create. Nothing is written until you press it.' },
  { sel: '.topbar nav a[href="/preview/"]', title: 'Rendered site', text: 'Rendered site opens the built pages in a new tab — what your project looks like to everyone else. It needs no JavaScript, so it works even if the editor does not.' },
  { sel: '#git-badge', title: 'Git badge', text: 'This badge shows the git branch and state of the working tree, when the folder is a git repository. It reminds you which checkout your saves land in.' },
  { sel: '#banner', title: 'The banner', text: 'A yellow strip here is the editor talking: a rebuild in progress, a warning, a problem it wants you to see before you keep editing.' },
  { sel: '#rail-toggle', title: 'Hide the list', text: 'This button collapses the whole item list to a slim rail so the item you are editing gets the screen. Press it again to bring the list back.' },
  { sel: '#sidebar', title: 'The filter sidebar', text: 'The sidebar is how you narrow thousands of items down to the dozen you care about. Every choice here is remembered in the URL, so a filtered view can be pasted to a colleague.' },
  { sel: '#list', title: 'The item list', text: 'This is the built project as the server sees it — never a cached guess. Rows are two lines: status dot, id, type, then the title.' },
  { sel: '#detail', title: 'The item pane', text: 'The big pane on the right is where reading and editing happen. It shows one item at a time: its header, fields, body, and a docked side panel.' },

  // ---- filters (filters.js) -------------------------------------------------
  { sel: '#sidebar input[aria-label="Search"]', title: 'Search', text: 'Type an id, a word from a title, or a tag. The list narrows as soon as you leave the box. It is the fastest way to find one known item.' },
  { sel: '#sidebar select[aria-label="Scope by type"]', title: 'Scope: type', text: 'Pick a type here — requirements, modules, logs — to see only that kind of item. The count in each option is what matches right now, not a static total.' },
  { sel: '#sidebar select[aria-label="Scope by board"]', title: 'Scope: board', text: 'Boards slice the project by subsystem. The options narrow with the workspace you picked above, so you never see a board that cannot apply.' },
  { sel: '#sidebar .scope-clear', title: 'Clear the scope', text: 'This small link resets the workspace/board/type choices in one click. Your search and other filters stay put.' },
  { sel: '#sidebar .attention-chip', title: 'Attention chips', text: 'These chips are the project shouting politely: “N failing”, “N open”. Click one to filter the list to exactly the trouble it names; click again to clear.' },
  { sel: '#sidebar .filters-toggle', title: 'More filters', text: 'This disclosure opens the full filter panel: coverage stage, check state, tags, source file, link filters. Your open/closed choice is remembered.' },
  { sel: '#sidebar .facet-value', title: 'A facet value', text: 'One button per value of a facet, with the number of items that have it. Click to filter; click the highlighted one again to turn that filter off.' },
  { sel: '#sidebar input[aria-label="Links to"]', title: 'Links-to filter', text: 'Type an item id here to see only items that link to it. Its siblings filter by the reverse direction, a missing link verb, or an entry number.' },
  { sel: '#sidebar .active-chip-remove', title: 'Remove one filter', text: 'Each filter you set appears as a chip with a × on it. Press the × to drop just that one filter and keep the rest of your view.' },
  { sel: '#sidebar .clear-filters', title: 'Clear all filters', text: 'One press wipes every filter and shows the whole project again. Nothing is lost — filters are a view, never an edit.' },

  // ---- list rows (list.js) ---------------------------------------------------
  { sel: '#list .item-row', title: 'An item row', text: 'The first line is a status dot, the bold id, and the type on the right. Line two: the title. Click anywhere on the row to open the item.' },
  { sel: '#list .item-dot', title: 'The status dot', text: 'Read the dot before you read anything else: red means a check is failing, amber means a coverage stage is still open, grey means quiet. It is the fastest triage in the app.' },
  { sel: '#list .item-id', title: 'The id', text: 'The item’s id, minted by the service from the type’s prefix. It is what you cite in prose and paste into links — the one name that never changes.' },
  { sel: '#list .item-title', title: 'The title', text: 'The item’s own title, clamped to two lines so the list stays scannable. The full title is in the item pane header.' },
  { sel: '#list .item-draft', title: 'Unsaved changes marker', text: 'A small mark on a row means you have an unsaved draft for that item — typed here, not yet saved. It follows the draft, not the server.' },

  // ---- item view (item.js / editor.js) -----------------------------------------
  { sel: '#detail .item-heading', title: 'The item heading', text: 'The id and title of the item you are in. The metadata line under it carries type, board, stage, check, and the source file it lives in.' },
  { sel: '#detail .item-chip', title: 'Metadata chips', text: 'These chips say what the item is: its type, its board, its workspace. Imported and sealed items say so loudly, because sealed means read-only.' },
  { sel: '#detail .link-sum-edit', title: 'Edit links', text: 'This line summarises the item’s links in one row. “edit links” opens the side panel on the Links tab, where you can actually change them.' },
  { sel: '#detail .field-grid', title: 'The field grid', text: 'The item’s fields, two to a row, each with its label. What you can edit comes from the server’s schema — a control appears only where an edit is legal.' },
  { sel: '#detail .field-cell', title: 'One field', text: 'Label on top, value below. An editable field gets an input; a read-only one says “read only” — hover it for the server’s reason.' },
  { sel: '#detail .inherited-line', title: 'Inherited values', text: 'Values the item gets from its file or board, not its own text, are folded into this one quiet line. Nothing is missing — it is just not set here.' },
  { sel: '#detail .field-override', title: 'Override', text: 'Press override and the inherited fields become real inputs on this item. Your value wins over the inherited one, and the save records it on the item.' },
  { sel: '#detail textarea.body-edit', title: 'The body editor', text: 'Markdown for the item’s prose. Every keystroke goes into a browser-side draft — nothing touches disk until you press Save.' },
  { sel: '#detail .stage-strip', title: 'The coverage strip', text: 'Five stages — open, addressed, claimed, satisfied, verified — with the item’s current one highlighted. It is the item’s journey through the project.' },

  // ---- format bar (formatbar.js) -------------------------------------------------
  { sel: '#detail .format-bar', title: 'The format bar', text: 'These buttons write the markdown for you, at the caret or around your selection. They spare your fingers the brackets — and they never post anything by themselves.' },
  { sel: '#detail .fmt-btn.fmt-bold', title: 'Bold', text: 'Wraps the selection in **. The keyboard shortcut Ctrl/Cmd+B does the same thing.' },
  { sel: '#detail .fmt-btn.fmt-italic', title: 'Italic', text: 'Wraps the selection in single stars. Ctrl/Cmd+I works too.' },
  { sel: '#detail .fmt-btn.fmt-strike', title: 'Strikethrough', text: 'Crosses text out with ~~tildes~~ — handy for marking a decision retired without deleting the words.' },
  { sel: '#detail .fmt-btn.fmt-code', title: 'Inline code', text: 'Wraps the selection in backticks for a variable name, a part number, anything literal.' },
  { sel: '#detail .fmt-btn.fmt-fence', title: 'Code block', text: 'Inserts a fenced ``` block for multi-line code. A fence opened with the word calc becomes live-calculated.' },
  { sel: '#detail .fmt-btn.fmt-heading', title: 'Heading', text: 'Adds a # marker to start a heading, and raises the level of a line that already has one.' },
  { sel: '#detail .fmt-btn.fmt-list', title: 'Bulleted list', text: 'Puts “- ” in front of each selected line to make a bullet list. Press it on a bulleted line to take the marker off.' },
  { sel: '#detail .fmt-btn.fmt-numbered', title: 'Numbered list', text: 'Numbered steps in front of each line: 1., 2., 3.. Use it for procedures the reader must follow in order.' },
  { sel: '#detail .fmt-btn.fmt-quote', title: 'Block quote', text: 'Puts > in front of the lines to quote someone — a standard’s sentence, a test report, a customer.' },
  { sel: '#detail .fmt-btn.fmt-link', title: 'Web link', text: 'Turns selected text into a [text](url) link. Ctrl/Cmd+K is the same.' },
  { sel: '#detail .fmt-btn.fmt-table', title: 'Table', text: 'Inserts a small markdown table skeleton with a header row. Add columns and rows as you type.' },
  { sel: '#detail .fmt-btn.fmt-hr', title: 'Horizontal rule', text: 'Drops a --- rule to separate sections of a long body.' },
  { sel: '#detail .fmt-btn.fmt-reference', title: 'Item reference', text: 'Opens a picker over every item; picking one inserts [[ID]] (or [[ID|your words]]) that the build turns into a live cross-reference. This is how items talk to each other in prose.' },
  { sel: '#detail .fmt-btn.fmt-figure', title: 'Figure reference', text: 'Inserts a [[fig:]] reference marker for a numbered figure captioned in this project.' },
  { sel: '#detail .fmt-btn.fmt-calc', title: 'Calc fence', text: 'Inserts a ```calc``` fence skeleton. Fill in a name and an expression — with units — and the column beside the editor computes it as you type.' },
  { sel: '#detail .fmt-btn.fmt-value', title: 'Calc value', text: 'Inserts {{name}}, a placeholder that prints a calc result inline in the prose. Change the calc, and every {{name}} that reads it changes too.' },
  { sel: '#detail .fmt-btn.fmt-navi', title: 'Navi marker', text: 'Inserts a <!--navi: text--> marker: a small note pinned to the rendered site. The Navis panel (the plane button) collects them all.' },
  { sel: '#detail .fmt-btn.fmt-image', title: 'Insert an image', text: 'Jumps you down to the images panel below the editor, where you can pick an existing image, upload a new one, and insert its reference.' },
  { sel: '#detail .fmt-btn.fmt-source', title: 'Insert a source value', text: 'Opens the sources panel: pick a value from a CSV, datasheet, or PDF row and insert it as a calc line, pinned to where it came from.' },
  { sel: '#detail .font-setting-toggle', title: 'Editor font', text: 'Picks the font and size of the body editor — monospace or comfortable reading. It is a browser preference, not a project fact.' },

  // ---- live calc (live-calc.js) ----------------------------------------------------
  { sel: '#detail .live-calc-headline', title: 'Live calc', text: 'The strip that says “Live calc”: results from a ```calc fence in your body, computed on the server, shown beside the exact line that produced them.' },
  { sel: '#detail .live-calc-summary', title: 'Result count', text: 'A quick count: how many rows the column shows, and how many of them are errors. It updates as you type (the request is debounced, so pause a beat).' },
  { sel: '#detail .live-calc-show', title: 'Hide / Show', text: 'Shuts the calc column away when you want the editor to yourself, and brings it back. Your choice is remembered for the next visit.' },
  { sel: '#detail .body-box-split', title: 'The divider', text: 'The line between your text and the calc results. Drag it sideways to widen one at the other’s expense.' },
  { sel: '#detail .body-box-resize', title: 'The grip', text: 'The strip at the bottom of the body box. Drag it down for more editor, up for less. The height you leave it is remembered.' },
  { sel: '#detail .live-calc-row', title: 'A calc result', text: 'One line of your fence, answered: a green row shows name = value with units; a red one carries the server’s exact error. The row rides level with the line it answers.' },

  // ---- side panel (sidepanel.js) -----------------------------------------------------
  { sel: '#detail .sidepanel-tabs', title: 'The panel tabs', text: 'Links, Checks, Coverage and Preview live in this tab strip docked to the right of the item. Your open tab is remembered.' },
  { sel: '#detail .sidepanel-tab[data-tab="links"]', title: 'Links tab', text: 'The outgoing links you can edit, verb by verb, plus the incoming links from the rest of the project. The badge counts links the item will have once your draft is saved.' },
  { sel: '#detail .sidepanel-tab[data-tab="checks"]', title: 'Checks tab', text: 'The item’s declared checks with their pass/fail verdicts, and any diagnostics pointing at it. The badge counts failing checks only.' },
  { sel: '#detail .sidepanel-tab[data-tab="preview"]', title: 'Preview tab', text: 'The item’s own rendered page, live in an iframe. It loads only when you open this tab, and reloads itself when the project rebuilds.' },
  { sel: '#detail .sidepanel-toggle', title: 'Collapse the panel', text: 'Squashes the panel to a slim rail of tab icons. While it is collapsed, the item header shows a one-line link summary so nothing is hidden from you.' },
  { sel: '#detail .sidepanel-count', title: 'Tab badges', text: 'Little counters on the tabs: links on the Links tab, failing checks on the Checks tab. They move with your unsaved draft, not just the saved state.' },

  // ---- links editor (links.js) ---------------------------------------------------------
  { sel: '#detail .links-edit', title: 'The links editor', text: 'One row per link verb the item’s type allows: the verb, the types it points at, its chips, and an add button. Incoming links below are read-only — they belong to other items.' },
  { sel: '#detail .link-add-btn', title: 'Add a link', text: 'Opens a type-ahead over the items this verb is allowed to point at. Pick one and the link is staged as a draft — green, pending, not yet saved.' },
  { sel: '#detail .link-search', title: 'Search link targets', text: 'Type an id or a word from a title. Arrow keys move through the results, Enter picks. Already-linked items are shown dimmed so you do not double-add.' },
  { sel: '#detail .link-chip', title: 'A link chip', text: 'One chip per link. Plain chips are saved links; a green + chip is an add your draft is about to make; a struck-through chip is a removal it is about to make.' },
  { sel: '#detail .link-remove', title: 'Remove a link', text: 'The × strikes the chip through — the removal is a draft op, shown to you, saved only when you press Save.' },
  { sel: '#detail .link-undo', title: 'Undo a link change', text: 'The ↶ on a pending chip cancels that one add or removal. Pending is cheap here: undo is one click, and nothing was ever written.' },
  { sel: '#detail .link-incoming-row', title: 'An incoming link', text: 'Some other item links HERE: the verb, the linking item’s id (click it to jump), and its title. You cannot edit these from here — open the other item.' },

  // ---- save bar (editor.js) -------------------------------------------------------------
  { sel: '#detail .savebar', title: 'The save bar', text: 'It slides up from the bottom only while your draft is dirty, and lists exactly what is unsaved. No draft, no bar — you can never wonder what it is saving.' },
  { sel: '#detail .edit-status', title: 'Unsaved list', text: 'The bar’s words: “Unsaved: 2 fields, body, 1 link change”. It reads the same draft Save will post, so it can never lie to you.' },
  { sel: '#detail .savebar button.save', title: 'Save', text: 'Posts your draft to the server, each part riding the file revision you opened on. If the file moved on disk, you get a conflict screen — never a silent overwrite.' },
  { sel: '#detail .savebar button.discard', title: 'Discard', text: 'Throws the draft away and shows the item as the files really are. Your typed work is gone — the bar never asks twice, so check the status line first.' },
  { sel: '#detail .conflict', title: 'The conflict screen', text: 'Shown when the file changed while you typed: your draft against the new file, then Keep mine, Keep theirs, or copy your draft out by hand. A merge is deliberately never offered.' },

  // ---- create form (create.js) -------------------------------------------------------------
  { sel: '#detail .create-block', title: 'The New item form', text: 'Everything a new item needs, in order: board and workspace, type, id, destination, then the type’s own fields. The server plans the id; this form only shows the plan.' },
  { sel: '#detail .create-type', title: 'Type', text: 'Pick the kind of thing you are creating. The type decides the id prefix, the fields below, and which link verbs the item may use.' },
  { sel: '#detail .create-id', title: 'The id (usually leave it)', text: 'Leave it blank and the service mints the next free id. Type one only when you must pin an exact id — a plan never burns a number, so two people can ask at once and one will be re-planned at save.' },
  { sel: '#detail .id-preview', title: '“would be” badge', text: 'The badge showing the id your choices WOULD mint, refreshed with every change. It is the planner’s live answer, not a reservation.' },
  { sel: '#detail .create-destination', title: 'Destination', text: 'The file the new item will be written into. A sensible path is suggested for the type and scope; edit it only when you know where it belongs.' },
  { sel: '#detail .create-save', title: 'Create', text: 'Press Create and the service writes the item, rebuilds, and drops you on it. Before this button, nothing on this form touches disk.' },

  // ---- LLM review panel (review.js) ----------------------------------------------------------
  { sel: '#detail .review-panel', title: 'LLM Review panel', text: 'A fold-out for bringing an outside LLM’s review into the project: copy a prompt, paste the YAML reply back, import it. Closed by default; nothing runs until you press something.' },
  { sel: '#detail .review-load', title: 'Load the prompt', text: 'Fetches the project’s review prompt and copies it to your clipboard. Paste it into the LLM of your choice.' },
  { sel: '#detail .review-input', title: 'Paste the reply', text: 'Paste the YAML the LLM returned here, fenced block and all. The server parses it — this box only ships the text.' },
  { sel: '#detail .review-validate', title: 'Validate first', text: 'A dry run: the server plans ids and checks everything, tells you what it WOULD create, and writes nothing. Run it before importing.' },
  { sel: '#detail .review-import', title: 'Import review', text: 'For real: creates the review item and its tasks. A link to the fresh item appears in the status line when it lands.' },

  // ---- images (images.js) -----------------------------------------------------------------
  { sel: '#detail .images-edit', title: 'The images panel', text: 'Every image the project has, with thumbnails. Pick one and its markdown reference lands in the body draft — the reference reaches disk on your ordinary Save.' },
  { sel: '#detail .image-filter', title: 'Filter images', text: 'Type to narrow the list by file name. The list is the project’s asset folders, fetched from the server.' },
  { sel: '#detail .image-drop', title: 'Drop an image', text: 'Drag a PNG/JPEG/GIF/WebP file onto this strip, or use the file button. You see a preview of the exact bytes before any request is made.' },
  { sel: '#detail .image-upload', title: 'Upload', text: 'Sends the previewed bytes to the project. Upload writes the file immediately, but nothing links to it until the body carrying its reference is saved.' },
  { sel: '#detail .image-insert', title: 'Insert image', text: 'Puts this image’s line into the body at your caret, with the file stem as default alt text. Edit the alt words after if they can do better.' },

  // ---- Navis task pane (navis-panel.js) ------------------------------------------------------
  { sel: '.navis-toggle', title: 'The Navis button', text: 'The plane button opens the Navis panel: every marker note in the project in one list, with the count on its label. It floats over the pane so it follows you as you scroll.' },
  { sel: '.navis-panel', title: 'The Navis panel', text: 'The live list of Navi markers: key, item, text. Hover a row for a card with the item around it; it refreshes whenever the project rebuilds.' },
  { sel: '.navis-archive', title: 'Archive a Navi', text: 'Retires a marker without deleting it from your files: it drops out of the active list and waits in Show all. The archive writes the marker in place — your open drafts survive it.' },
  { sel: '.navis-mint', title: 'Mint keys', text: 'Writes a stable key into each unkeyed Navi marker in your item files, project-wide, so archived Navis can re-link after a rewrite. Markers whose body the tool will not edit are listed as refused, not forced.' },

  // ---- boards panel (boards.js, branch feat/boards-ui) -----------------------------------------
  { sel: '.boards-panel', title: 'The Boards panel', text: 'The project’s board registry in one list: label, path, item count. The server owns every fact here; this panel is the registry’s hands.' },
  { sel: '.boards-add-name', title: 'New board name', text: 'The registry key for the new board — short, stable, quoted in file paths. A label is optional; the path can be left to the default.' },
  { sel: '.boards-add-btn', title: 'Add board', text: 'Registers the new board with the server. The sidebar’s board scope follows immediately — the panel fires the shell’s rebuild signal.' },
  { sel: '.boards-row', title: 'A board row', text: 'One board: its name and label, where its files live, how many items are on it, and the controls: move, rename, remove.' },
  { sel: '.boards-count', title: 'Item count', text: 'How many items live on this board. It is the server’s count, and removal is refused while it is not zero.' },
  { sel: '.boards-rename', title: 'Rename', text: 'Opens an inline form for a new name (and path). Renaming rewrites the registry entry — filters built on the old name need re-picking.' },
  { sel: '.boards-remove', title: 'Remove', text: 'Asks you to confirm first. A board with items on it is refused, with the count, until you explicitly choose Remove anyway.' },
];

// ---------------------------------------------------------------------------
// The guided tour: 10 steps, one narrative. demo(host) returns a cleanup.

function prefersReducedMotion() {
  try {
    return Boolean(typeof window !== 'undefined' && window.matchMedia
      && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  } catch (_) {
    return false;
  }
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function demoFakeList(host) {
  const list = el('div', 'tour-fake-list');
  host.appendChild(list);
  const rows = [
    ['REQ-014', 'Input decoupling at the 3.3 V rail', 'tour-dot tour-dot-bad'],
    ['REQ-015', 'Add a bleed resistor to the EN pin', 'tour-dot tour-dot-warn'],
    ['REQ-016', 'Thermal pad footprint note', 'tour-dot tour-dot-grey'],
  ];
  const add = (entry) => {
    const row = el('div', 'tour-fake-row');
    row.appendChild(el('span', entry[2]));
    row.appendChild(el('span', 'tour-fake-id', entry[0]));
    row.appendChild(el('span', 'tour-fake-title', entry[1]));
    list.appendChild(row);
  };
  let timer = null;
  if (prefersReducedMotion()) {
    for (const entry of rows) add(entry);
  } else {
    let at = 0;
    timer = setInterval(() => {
      add(rows[at]);
      at += 1;
      if (at >= rows.length) {
        clearInterval(timer);
        timer = null;
      }
    }, 600);
  }
  return () => {
    if (timer) clearInterval(timer);
    list.remove();
  };
}

function demoInheritedArrow(host) {
  const line = el('div', 'tour-inherit-line');
  line.appendChild(el('span', 'tour-inherit-label', 'Inherited: '));
  line.appendChild(el('span', 'tour-inherit-name', 'stage '));
  line.appendChild(el('span', 'tour-inherit-value', 'open'));
  line.appendChild(el('span', 'tour-arrow', '\u25b2'));
  line.appendChild(el('button', 'tour-override-btn', 'override'));
  host.appendChild(line);
  return () => line.remove();
}

function demoTypewriter(host) {
  const box = el('div', 'tour-type-box');
  const text = el('span', 'tour-type-text', '');
  box.appendChild(text);
  box.appendChild(el('span', 'tour-type-caret', ''));
  host.appendChild(box);
  const full = 'R = 100; V = 5; I = V / R';
  let timer = null;
  if (prefersReducedMotion()) {
    let shown = 0;
    timer = setInterval(() => {
      shown += Math.ceil(full.length / 3);
      text.textContent = full.slice(0, shown);
      if (shown >= full.length) {
        clearInterval(timer);
        timer = null;
      }
    }, 700);
  } else {
    let shown = 0;
    timer = setInterval(() => {
      shown += 2;
      text.textContent = full.slice(0, shown);
      if (shown >= full.length) {
        clearInterval(timer);
        timer = null;
      }
    }, 110);
  }
  return () => {
    if (timer) clearInterval(timer);
    box.remove();
  };
}

function demoCalcRows(host) {
  const col = el('div', 'tour-calc-col');
  const okRow = el('div', 'tour-calc-row');
  okRow.appendChild(el('span', 'tour-calc-check', '\u2713'));
  okRow.appendChild(el('span', 'tour-calc-name', 'V_out'));
  okRow.appendChild(el('span', 'tour-calc-eq', '='));
  okRow.appendChild(el('span', 'tour-calc-value', '3.3 V'));
  const errRow = el('div', 'tour-calc-row');
  errRow.appendChild(el('span', 'tour-calc-errchip', 'error'));
  errRow.appendChild(el('span', 'tour-calc-errmsg', 'I: division by zero'));
  let timer = null;
  col.appendChild(okRow);
  host.appendChild(col);
  if (prefersReducedMotion()) {
    col.appendChild(errRow);
  } else {
    timer = setTimeout(() => {
      col.appendChild(errRow);
      timer = null;
    }, 900);
  }
  return () => {
    if (timer) clearTimeout(timer);
    col.remove();
  };
}

function demoSaveBar(host) {
  const bar = el('div', 'tour-savebar');
  bar.appendChild(el('span', 'tour-dirty-dot'));
  bar.appendChild(el('span', 'tour-save-status', 'Unsaved: body'));
  bar.appendChild(el('button', 'tour-save-btn', 'Save'));
  bar.appendChild(el('button', 'tour-discard-btn', 'Discard'));
  host.appendChild(bar);
  return () => bar.remove();
}

function demoTabCursor(host) {
  const strip = el('div', 'tour-tabstrip');
  strip.appendChild(el('span', 'tour-tab tour-tab-on', 'Links'));
  strip.appendChild(el('span', 'tour-tab', 'Checks'));
  strip.appendChild(el('span', 'tour-tab', 'Coverage'));
  strip.appendChild(el('span', 'tour-tab', 'Preview'));
  strip.appendChild(el('span', 'tour-cursor', ''));
  host.appendChild(strip);
  return () => strip.remove();
}

export const TOUR_STEPS = [
  {
    id: 'welcome',
    sel: '.topbar',
    nav: '#/items',
    title: 'Welcome to the editor',
    text: 'This is where a refdes project is read and written. The top bar never moves: Items to browse, New item to create, Rendered site to see the result. Ten steps and you will know the room.',
  },
  {
    id: 'sidebar-search',
    sel: '#sidebar',
    nav: '#/items',
    title: 'Find anything from the sidebar',
    text: 'The sidebar is the whole project, narrowed on demand. Type in Search, pick a scope, tap an attention chip — every choice rides in the URL, so the view you land on is a link you can share.',
  },
  {
    id: 'list-rows',
    sel: '#list',
    nav: '#/items',
    title: 'Read the list at a glance',
    text: 'Each row wears a status dot before its id. Red means a check is failing, amber means work is open, grey is quiet. Triage by dot, read by title.',
    demo: demoFakeList,
  },
  {
    id: 'open-an-item',
    sel: '#list',
    nav: '#/items',
    practice: true,
    done: () => /^#\/items\/[^/?]/.test((typeof location !== 'undefined' && location && location.hash) || ''),
    title: 'Open an item',
    text: 'Click any row in the list. The item opens in the big pane to the right, with its header, fields, and body ready to read. Follow this step by clicking any item you like.',
  },
  {
    id: 'field-grid',
    sel: '.field-grid',
    nav: 'first-item',
    title: 'Fields, inherited and yours',
    text: 'Editable fields sit in the grid; values inherited from the file are folded into the quiet line below it. Press override on that line and the inherited values turn into inputs on this item. Your edit replaces the inheritance, visibly.',
    demo: demoInheritedArrow,
  },
  {
    id: 'format-bar',
    sel: '.format-bar',
    nav: 'first-item',
    title: 'Write the body',
    text: 'The bar above the textarea writes markdown for you: emphasis, lists, fences — and refdes markers like [[ID]] references and calc fences. Watch it type a tiny law of Ohm; it is the same draft your keystrokes go into.',
    demo: demoTypewriter,
  },
  {
    id: 'live-calc',
    sel: '.live-calc',
    nav: 'first-item',
    title: 'The calc column answers as you type',
    text: 'Every ```calc fence line is computed on the server and answered beside you, level with the line it names. A green row is a result with units; a red row is the server’s exact error. The line here is fictional; yours are real.',
    demo: demoCalcRows,
  },
  {
    id: 'save-bar',
    sel: '.savebar',
    nav: 'first-item',
    title: 'Nothing is saved until you say so',
    text: 'Type anything in a field and this bar slides up, listing every unsaved part. Save posts the draft on the revision you opened on; Discard throws it away. If the file moved on disk, you get a conflict screen, never an overwrite.',
    demo: demoSaveBar,
  },
  {
    id: 'side-panel',
    sel: '.sidepanel-tabs',
    nav: 'first-item',
    title: 'The docked side panel',
    text: 'Links, Checks, Coverage and Preview ride in tabs docked to the item pane, so the answers you check while editing are one click away, not one scroll away. The watchful cursor is heading for Preview: the item’s own rendered page, in place.',
    demo: demoTabCursor,
  },
  {
    id: 'finish',
    sel: '#detail',
    nav: '#/items',
    title: 'You know the room',
    text: 'Sidebar to find it, list to judge it, pane to edit it, panel to check it, Save to mean it. Open /preview in a tab any time to see what you built. Press Shift+H whenever you want the hover explanations back on.',
  },
];
