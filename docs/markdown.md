# Markdown reference

Item bodies are markdown. Everything below is verified to render — in a `.md`
file's body, or in a `body:` block in a list file.

## Standard markdown

| You write | You get |
|---|---|
| `# H1` `## H2` `### H3` | Headings |
| `**bold**` | **bold** |
| `*italic*` | *italic* |
| `` `code` `` | inline code |
| `~~struck~~` | strikethrough |
| `[text](url)` | link |
| `![alt](path)` | image — see [images and other local files](#images-and-other-local-files) below for how a local path resolves, and [width and captions](#width-and-captions) for `{width=60% caption="..."}` |
| `- item` | bullet list, nesting by indent |
| `1. item` | numbered list |
| `> quoted` | blockquote |
| `---` | horizontal rule |
| ` ```lang ` | fenced code block |
| `\| a \| b \|` | table (see below) |

A `---` only reads as the start of a new item — see [several items in one
file](authoring.md#several-items-in-one-file) — when a YAML key immediately
follows it and a closing `---` exists later. Anything else, including an ordinary
`---` before a closing paragraph, renders as a horizontal rule.

Tables use the GitHub form:

```markdown
| Pin | Net  | Current |
|-----|------|---------|
| 1   | VIN  | 1.2 A   |
| 2   | GND  | —       |
```

Wide tables scroll inside their own box rather than pushing the page sideways.

## Refdes additions

### Calc blocks

````markdown
```calc id="losses"
P = 3.3 V * 1.2 A | W
```
````

Evaluated at build time and rendered as a results table. See [math](math.md).

The fence info string — everything between ```` ```calc ```` and the newline —
is meaningful: `id="..."` names the block (see [naming a calc
block](math.md#naming-a-calc-block)). Anything else there is a **build error**
at the fence line, not text that is quietly ignored: a bare word, an unquoted
value, an unknown attribute, or a name outside the lowercase grammar each gets
a message naming the fix (see [troubleshooting](troubleshooting.md)).

### Inline values

```markdown
The converter loses {{P_diss}} at full load.
```

Substitutes a calc value from the same item.

### Navis markers

```markdown
<!--navi: Model worst-case copper temperature.-->
```

A **Navi** is one flying note: a single-line HTML comment on the `navi:`
prefix, written by hand inside an item's body. The published page consumes
it — the marker's bytes never appear in the rendered HTML, in the item body
or in any projection of it (list-page title/summary, tree, hover preview) —
while the tool scans every body into one project-wide list you can read with
[`refdes navis ls`](cli-reference.md#refdes-navis-ls-all-show-archive-restore), and the
`index` payload carries it under its top-level `navis` key.

The one place a marker's bytes can appear in the built site is the History
disclosure's captured-snapshot body (see
[baseline snapshot events](lifecycle.md#baseline-snapshot-events)): a
baseline's snapshot event stores the item's body verbatim, and the
disclosure quotes that stored text as written, so a marker the item carried
at stamp time shows in the snapshot's `<pre>` block. That block is the
historical record as captured, deliberately unedited — it is what the item
said, not a projection of what it says now.

The grammar is closed and strict:

- each marker is a closed `<!--navi: … -->` comment confined to one line
  (it never spans lines); the text is single-line and may not contain
  `-->` -- the first `-->` closes the marker, so two closed markers on one
  line are two Navis at the same line. One marker per line is the
  convention the tooling assumes you write; it is not enforced. A marker
  that *closes* on a later line is a warning naming the opening line,
  not a Navi;
- a marker carries its own 11-character key
  (`<!--navi:k7f3q2x8d0f Model worst-case copper temperature.-->`); you
  never write one by hand — the tool mints it into the marker on the next
  writable command, at the marker's exact position in your file, and
  announces it. In a YAML list file the mint reaches a `body:` scalar
  whose bytes it can point at exactly — a literal block (`body: |`, any
  indicator) or a single-line quoted scalar; the shapes where a marker's
  bytes are not file bytes (folded `>`, plain, multi-line quoted, flow
  style, a `body:` supplied by a merge key or `defaults:`, an
  alias-shared body) keep the marker keyless with a warning naming the
  shape, bytes untouched. A declared key that fails key validation is
  reported, never repaired;
- a marker is inert exactly where the page's own Markdown renderer says
  it is literal text: inside a fenced code block, an indented code
  block, an inline code span (however many lines the span covers), or an
  open HTML comment. The scan is driven by that renderer's token stream,
  so fences inside blockquotes, code spans that close on a later line,
  and CRLF sources all classify the same way the published page does.
  A marker written as a continuation line under a list item is *not*
  indented code — it is paragraph text there, and it counts;
- a malformed marker (no text, a key-shaped head outside the key alphabet)
  is a warning naming the fix, never quietly swallowed. Its bytes are
  still consumed from the published page, so the text inside it disappears
  until the fix the warning names is applied;
- removal is structural, not just byte-deletion: a line consisting only
  of markers (plus surrounding whitespace) is dropped whole, line
  terminator with it — a lone marker inside a paragraph never splits it.
  The same applies inside blockquotes: a line left as only its `>`
  prefixes is dropped too, so a marker-only line never breaks the
  quoted paragraph in two. A marker sharing a line with text is removed
  together with the whitespace runs on its sides, collapsed to a single
  space where text remains on both sides (no double space, no
  leading-space line) — except that a run of two or more spaces ending
  the line is a hard break and a marker's removal never eats it: the
  marker's own space collapses, the break's spaces stay. Line numbers in
  the projection always name the ORIGINAL body lines; markers are
  stripped only in the render-local copy of the body.

The comment form is the point: any standard Markdown renderer already
hides the marker, and it cannot trigger an inline calc span under it.
Markers are scanned in **item bodies** only — narrative pages keep the
plain-comment behavior.

A Navi is removable one by one, and **removal is archival**:
[`refdes navis archive`](cli-reference.md#refdes-navis-ls-all-show-archive-restore)
archives the *pointer* — a gzip record of the Navi lands under
`.refdes/navis/`, the Navi leaves the active list (`ls`), and
`all` reveals it labelled `[archived]` — the Show-all row prints the
marker's live text; `show` is what adds the record's snapshot
([`refdes navis restore`](cli-reference.md#refdes-navis-ls-all-show-archive-restore)
brings it back, showing its current text). Archive and restore never
touch your file: the marker stays exactly where you wrote it, and no
body, hash, seal, or history content changes.

The marker grammar above is the authoring side; for reading, archiving,
restoring, and the site panel, see the [Navis guide](navis.md).

### Cross-references

```markdown
The budget in BND-THM-001 drives this.        <- bare ID, autolinked
See [[REQ-PWR-002|the input range]] instead.  <- explicit, custom text
See [[fig:fig-curve]] for the efficiency curve. <- figure reference
See [[CMP-001#part_number]] for the MPN.       <- explicit, one field on that page
See [[cite:tps62913-ds]] for the datasheet.    <- citation reference
```

Item references get hover previews. See [links](links.md). A `fig:`-prefixed
id resolves to a numbered figure instead, and a `cite:`-prefixed id resolves
to a citation — see [width and captions](#width-and-captions) and [citing a
datasheet](#citing-a-datasheet) below.

A `#field` fragment links to **one field's row** on the target item's page. It
is a link, not a substitution: the field's value is never copied into your
prose, so it cannot go stale under you. The link text is `ID#field` unless you
give a `|label`. The field must be declared on the target item's type — one
that isn't is a warning naming the item, the field, and the type, and renders
in red like any other unresolved reference. A field that is declared but empty
on that item links fine — you land on a collapsed empty row where the row would
have been. And a field whose content is shown in its own section rather than a
table row (`options`, `checks`, a citations field) links to **that section**, so
the fragment lands on the content, not on the table.

## Images and other local files

Standard syntax: `![alt text](path/to/image.png)`. A local (non-URL) `src` is
resolved relative to **your source file's own directory** — the same base a
browser would use to open the rendered page next to its markdown source —
copied into `_site/assets/`, and its `src` in the rendered page is rewritten
to point at that copy. `figures/pattern.png` written in
`items/log/dec-001.md` resolves against
`items/log/figures/pattern.png` on disk, and ends up at
`_site/assets/items/log/figures/pattern.<hash>.png` — same directory
structure, a short content hash spliced into the leaf filename. The hash
changes whenever the bytes do, so editing an image and rebuilding can never
serve stale content from a browser or CDN cache under the same URL; you never
write the hashed name yourself, since refdes both resolves the source and
writes the `src=` that points at the copy. This applies to `<img src>` only —
an ordinary `[text](file.pdf)` link to a local file, or a `site.assets:`
directory linked to by hand, is not rewritten; see [`[text](file.pdf)` and
other local links](#text-file-pdf-and-other-local-links) below.

A src is matched by its **authored spelling**: the build decodes the HTML
entities the renderer puts in the attribute (so a name carrying `&` —
`a&b.png` — resolves, is copied under its real name, and the rewritten page
spells it `a&amp;b.<hash>.png`, which a browser decodes back to the file),
but never a percent-escape (a file named `thermal curve.png` renders
`thermal%20curve.png` and stays unreferenceable by any spelling).

An image's bytes are content, not just cache material: since hash format 5 the
file behind every local image an **item body** references contributes its path
and content digest to that item's [content hash](change-tracking.md). Swapping
the bytes of `pattern.png` moves the hash of every item that references it, so
sealed entries and baselines notice an image swap instead of quietly displaying
a different figure. URL images contribute nothing, and an item that references
no image hashes exactly as before.

A `src` that does not resolve is a **build error**, not a warning — unlike a
dangling cross-reference there is no sensible way to render a missing image,
so a broken one stops the build:

```
ERROR items/log/dec-001.md:2 [LOG-001] — image src 'figures/nope.png' does not exist
```

A `src` that resolves to a file the build **cannot read** (its permissions
deny the `refdes` process) is the same kind of build error at the same place,
with its own sentence naming the file and the OS's reason:

```
ERROR items/log/dec-001.md:2 [LOG-001] — image src 'figures/locked.png' exists at 'items/log/figures/locked.png' but cannot be read: Permission denied. Make the file readable, or point the reference at a readable file
```

A mode-000 file inside a `site.assets:` directory is refused by every
build: `refdes check` names the file and the build publishes the rest of
the site, leaving that file out. A file an item's body references **as an
image** gets its error at the reference above — one per reference, like a
missing image — not the removal advice, which an item whose body links
the file must not follow. The gate is image-only: a *hyperlink*
(`[the datasheet](/assets/locked.pdf)`) to an unreadable registered file
gets the removal advice above, and the published page keeps the link —
dangling, to a file the site did not publish.

### A bare filename, found on the search path

A `src` written as a **bare filename** — no `/` in it — that does not resolve
beside its own source file is looked up in the directories your
`site.assets:` list already declares:

```yaml
site:
  assets: [figures, photos/shared]
```

```markdown
![Thermal curve](curve.png)     # found at figures/curve.png
```

The rule is `#include <foo.h>` in C++: only the declared directories are
searched, never the project tree as it happens to be arranged. Three things
follow from that, and all three are deliberate:

- **A path that resolves relative to your source file always wins.** The
  search runs only after that lookup fails, so every image that works today
  keeps working identically — even if the same filename also sits on the
  search path.
- **Only a bare filename is searched.** `figures/curve.png` was written as a
  specific location; if it does not exist you get the plain does-not-exist
  error above, never a leaf-name match on some unrelated file elsewhere.
- **Two matches is a build error, not a tie-break.** A name found in more
  than one declared directory refuses, naming every candidate:

  ```
  ERROR items/log/dec-001.md:4 [LOG-001] — image src 'curve.png' is ambiguous: it exists in more than one site.assets directory (figures/curve.png, photos/shared/curve.png). Write the path relative to items/log/dec-001.md instead of the bare filename, or rename one of them
  ```

  There is no first-declared, newest-file, or alphabetical winner, because
  every such rule is invisible to whoever reads the document. Two same-named
  files that no image actually references are not an error — the refusal
  happens at the reference, not at the collision.

A searched image is copied into `_site/assets/` and rewritten like any other
(see above — including the `site.assets:` rule that a file inside a declared
asset directory is copied verbatim rather than content-hashed), and it takes
`{width=... caption="..."}` attributes exactly as a relative-path image does.
On a writable command, a unique search result is frozen into the source
Markdown: `![Thermal curve](curve.png)` becomes
`![Thermal curve](/figures/curve.png)`. The leading `/` anchors the path to
the project root, so moving the document does not change which image it shows.
`--no-write` leaves the short form untouched and still resolves it in memory;
an ambiguous or missing name is never frozen. After a freeze, adding another
`curve.png` to `site.assets:` cannot change this reference. The image file
itself has no surrogate identity: moving or deleting it breaks the pinned path
and produces a build error.

### Uploading an image from the browser editor

When editing an item with `refdes serve`, the image panel can also upload a
local PNG, JPEG, GIF, or WebP file (the editor's formatting bar and its
**Image** button are in [the browser editor guide](browser-editor.md)). The
editor previews the picked bytes before
uploading. By default, the file is filed into an `assets/` subfolder of the
item's own directory (created on first upload), and the reference the editor
inserts is `assets/<name>`; the
server accepts an explicit existing project directory as an alternate
destination, and otherwise creates no directories. The filename must be a single
safe path segment, the extension must match the file signature, and files are
limited to 8 MiB. SVG and other formats are refused.

Uploading writes only the image bytes. It does not edit the item's Markdown:
after upload, the editor inserts an image reference into the body draft, and
the ordinary **Save** applies that text edit. The new file can remain unused
if you cancel or the body save is refused. A relative reference is pinned to
that file; a bare filename can use the `site.assets:` search described above.

If the destination already contains identical bytes, the upload is a no-op. If
it contains different bytes, the editor reports the current file's size and
hash and offers **Replace** or cancel. Replacing is confirmed by reissuing the
request with that hash; if the file changes again, the editor must resolve the
new conflict. The editor also refuses an upload that would make a bare
`site.assets:` reference ambiguous, redirect an existing bare-name reference,
or change an image referenced by a sealed entry. It reports which items a
confirmed replacement would affect.

Uploaded files are ordinary project files: refdes does not stage or commit
them. An upload into a declared `site.assets:` directory refreshes the preview
immediately; an image beside the item source is not a build input until a
body references it and is saved.

### Width and captions

A Quarto-style attribute suffix directly after the image, on the same line,
wraps it in a real `<figure>`/`<figcaption>`:

```markdown
![TPS62913 efficiency vs. load current, half-load point marked](figures/curve.png){id="fig-curve" width=60% caption="Efficiency vs. load current"}
```

`width` becomes the `<figure>`'s CSS width; `caption` becomes the caption
text, falling back to the `alt` text when omitted. `alt` always stays on the
`<img>` itself, whether or not a caption is given. With no `{...}` suffix, the
image renders exactly as it always has: a bare `<img>`, no `<figure>`
wrapper.

A `<figure>` needs a paragraph of its own. Where the same suffix lands on an
image that is **not** alone in its paragraph — inline with a sentence, in a
list item, in a table cell — there is nothing to wrap, so the suffix is never
left on the page as literal text: `width` is applied to the `<img>` itself,
and `caption`/`id`, which only mean something on a `<figure>`, are dropped
with a warning naming file:line and item id and telling you to put the image
in a paragraph of its own. An unknown attribute name warns the same way.
Braces that aren't an attribute suffix at all — `the set {a, b}` — are
ordinary prose and are never touched.

`id` is optional, exactly like `width`/`caption`. Give a figure one and two
things follow automatically:

- Its caption is prefixed with a number — `Figure 1 — Efficiency vs. load
  current` — computed fresh for **each rendered document it appears on**
  (its own item page, `document.html`, a per-board/per-workspace document, a
  narrative page), in that document's own reading order. The same figure is
  "Figure 1" on its own item's page and might be "Figure 7" in the combined
  `document.html` — there is no single project-wide number, because there is
  no single document.
- `[[fig:fig-curve]]` anywhere in prose resolves to a link reading `Figure N`
  (or `[[fig:fig-curve|custom text]]` for custom link text), using *that
  document's own* number — see [cross-references](#cross-references) above.
  A same-item figure reference always resolves, since an item's own figures
  are always in the same document as its own body. A cross-item reference
  only resolves in a document that contains both items at once
  (`document.html` or a per-board/per-workspace document) — from inside one
  item's own standalone page, referencing another item's figure warns and
  renders as unresolved, naming exactly why.

An `id` must be unique across the whole project — one flat namespace, the
same posture item IDs already have — since a figure can be referenced from
any item or page, not just the one it's embedded in. A duplicate is a build
error naming both locations.

### `[text](file.pdf)` and other local links

Only `<img src>` goes through the resolve-and-copy pipeline above. An ordinary
`[text](file.pdf)` link to a local file is **not** touched — its `href` is
emitted into the output HTML exactly as written, and a missing or mistyped
target gets no warning at build time, at any point.

For a handful of local files linked to by hand (a schematic PDF, a BOM
spreadsheet) rather than embedded as an image, declare an opt-in
`site.assets:` directory in `refdes-project.yaml` and point the link at its
destination under `assets/`:

```yaml
site:
  assets: [figures]     # every file under figures/ is copied to assets/figures/
```

```markdown
[Full schematic (PDF)](assets/figures/schematic.pdf)
```

For a **datasheet** specifically, don't hand-link it at all — see [citing a
datasheet](#citing-a-datasheet) below, which gets you a hash-pinned reference
with an optional local copy instead of a link that can silently rot.

## Citing a datasheet

A structured `citations` field type, declared per item type:

```yaml
types:
  component:
    fields:
      citations: { type: citations, on_change: invalidate }
```

An item declares intent only — a path, and optionally a rev, page,
part_number, id, and kept locally:

```yaml
- id: CMP-PWR-001
  title: TPS62913 synchronous buck converter
  citations:
    - path: https://www.ti.com/lit/ds/symlink/tps62913.pdf
      rev: E
      page: "14"
      part_number: TPS62913
      keep_copy: false
      id: tps62913-ds
```

`path:` is one field dispatched on scheme. `http:`/`https:` means remote —
fetched, hashed, optionally kept, exactly as before. Anything else means
**a file inside the project**, relative to the project root (the directory
holding `refdes-project.yaml`), slash-separated:

```yaml
- id: CMP-MECH-001
  title: Board outline
  citations:
    - path: docs/mech/board-outline.pdf
      rev: "2"
```

The file itself is the artifact: `refdes fetch` reads it from disk (no
network), every build re-hashes it against the pin, and the pinned bytes are
published with the site as `assets/citations/<sha256><ext>` so the rendered
link survives a Linux CI checkout — absolute paths, drive letters,
backslashes, `..` escapes, symlinks pointing out of the project, and
`keep_copy:` on a local path are all refused, never guessed. A local file that
changed since it was pinned is a warning naming every citer (review, then
`refdes fetch --update --path <path>`), an error with
`refdes build --require-citations`;
a cited file that doesn't exist is an error, always.

### Citing a section by name

`page:` is a number you looked up by hand and re-check every revision.
`section:` is the same citation written the way you actually think about it —
the title of a heading in the document:

```yaml
- id: CMP-PWR-001
  title: TPS62913 synchronous buck converter
  citations:
    - path: https://www.ti.com/lit/ds/symlink/tps62913.pdf
      section: Application and Implementation
      keep_copy: true
      id: tps62913-ds
```

`refdes fetch` reads the PDF's own outline (its bookmarks) and records which
page that title points at, in the lockfile alongside the sha256. Builds never
open a PDF — they read the recorded page — so `build` and `check` stay offline
and hermetic exactly as before. The resolved page fills the same two places
`page:` does: the `#page=N` fragment on the link, and the Page column of the
citations table.

Titles are matched exactly and case-sensitively, after whitespace is collapsed
(a heading the outline stored across two lines is one title). Nothing is fuzzy:
a title that isn't in the outline is an error, not a guess. Resolution needs the
bytes, so `section:` is allowed on a local `path:` citation and on a remote one
with `keep_copy: true`; on a hash-only remote citation it is refused at build time,
because those bytes are not guaranteed to be there next time.

Resolving is never silent. `refdes fetch` prints a `FAILED` line and exits
nonzero — naming the path, the section, and every item that cites it — when:

| Situation | What the line says |
|---|---|
| The PDF has no outline at all | `has no outline (bookmarks); section: cannot be resolved` — cite `page:` instead |
| No entry has that title | `no outline entry titled '…'`, plus the closest titles it did find |
| Two entries have that title | every page it is on — the document is ambiguous, and taking the first would be a guess |
| The PDF extra isn't installed | `section: needs the optional PDF extra: pip install refdes[pdf]` |
| pypdf can't parse the file | the file and pypdf's own message, never a traceback |
| `--update`, and the title is gone from the new revision | `the section you cited no longer exists in the new revision (was page N)` |
| the local file moved since it was pinned, and `--update` was not given | `the file on disk changed since it was pinned; run 'refdes fetch --update --path …'` |

The "closest titles" are a hint and nothing else: the closest one is never
resolved for you, and matching stays exact and case-sensitive. They are ranked
by how the mistake is most likely to have been made — the same title in a
different case, then one that is a prefix of the other (`Therma` for `Thermal
Information`, or a citation that omits the outline's `8` numbering), then one
contained in the other, and only then by spelling similarity — so a near-miss
of the same length cannot outrank an exact wording apart from case. At most
five are named.

A failed lookup does not undo the pin — the fetch succeeded, the lookup didn't.
A section that fails to resolve is dropped from the lockfile rather than left
pointing at a page the new bytes may not have.

**A page belongs to the bytes it was read out of.** The lockfile records the
sha256 the pages were resolved against (`sections_sha256`) next to the pages
themselves, and `build` uses a page only while that still matches the sha256 now
pinned. If it does not — a hand-edited lockfile, a record from before a re-pin —
the build warns and links the document with no page, because a page number from
another revision is a wrong link, not a near miss. The same rule is why a
re-pin re-resolves **every** section any item cites for that path, including
sections belonging to items outside the run's `--item`/`--path` scope: scoping a
fetch narrows which paths are re-pinned, it cannot narrow what re-pinning them
means. Carrying an old page across a sha change is the one thing that would let
`refdes fetch --update --item CMP-PWR-001` silently leave some other item's
citation pointing into the wrong page of the file it just replaced. A section
that stopped being cited stops being recorded — it is a derived value, not a
ledger entry.

`page:` and `section:` on one citation are not an error, but they have to agree:
if both are present and the resolved page differs, `build` warns naming both and
**`page:` wins** — an explicit page is a decision, a resolved title is an
inference.

**A hand-read page is checked, too.** `page:` is yours to write and
`section:`'s page is yours to accept, but neither is exempt from being a fact
about a document:

- **The shape is a declaration error.** A `page:` that is not a positive
  integer — `0`, `-1`, `eight`, `xiv`, `1.5`, `2-4` — is refused at load with
  the same severity as a malformed `section:`, and with no file consulted,
  because no document is needed to know that `#page=eight` is not a page. It is
  the same grammar the editor's picker opens pages with, deliberately: one
  grammar, so the browser can never open a page the build would have refused to
  publish. Quote it as the examples here do (`page: "14"`); an unquoted
  `page: 4` is an int in YAML and is read as the number it says, but the schema
  types it as a string.
  **One entry names one page**, so the two shapes the rule is not a remedy for
  on its own each have a shape of their own. A **range** has no representation:
  cite the pages you mean as one entry per page, on the same `path:`, and each
  one gets its own row and its own `#page=` link —

  ```yaml
  - path: docs/ds-main.pdf
    page: "2"
  - path: docs/ds-main.pdf
    page: "3"
  - path: docs/ds-main.pdf
    page: "4"
  ```

  `section:` is *not* the answer for a span: a section title resolves to the one
  page its heading starts on. It is the answer for a heading that moves between
  revisions, which is a different problem. A **printed page number** — a book's
  front matter is numbered in roman numerals, which is where `xiv` usually comes
  from — is not a page number at all: `page:` counts the PDF's own sheets from
  1, the same number the rendered `#page=` fragment opens. See
  [troubleshooting](troubleshooting.md#citations).
- **The range is checked against the pinned document.** `refdes fetch` counts
  the pages of the bytes it is pinning and records that count in the lockfile
  beside the sha256, with `page_count_sha256:` naming exactly the bytes whose
  pages were counted, and it checks every cited `page:` for that path against it
  while it still has the document open — including the pages belonging to items
  outside the run's `--item`/`--path` scope, for the same reason a re-pin
  re-resolves every section. So `page: "6"` pinned against an eight-page
  datasheet and re-pinned against the four-page revision that replaced it is
  reported at the re-pin, naming the page and the count:
  `docs/ds-main.pdf: page 6 is not in this document -- it has 4 page(s)`. Every
  later `check` and `build` reports the same thing from the lockfile, so the
  dead `#page=6` cannot be published quietly. Builds still never open a PDF —
  they read the count the way they read a resolved section, and the check costs
  nothing at all.
- **An unchecked page is not a checked one.** Counting a document's pages needs
  the optional extra, so a citation pinned without `refdes[pdf]` installed gets
  no count, and that is recorded as `page_count_error:` rather than left
  ambiguous. `check` then reports the page numbers as *not checked*, with the
  reason and the command that establishes them. That is the same shape as a
  `section:` fetched without the extra: a soft row that
  `refdes build --require-citations` escalates, never a hard failure of its own.
- **A count is only as good as the bytes it counted.** `page_count_sha256:` is
  the provenance marker that ties `page_count:` or `page_count_error:` to the
  record's `sha256:`. If the provenance is missing or mismatched where a plain
  fetch can still read the pinned bytes — a local file or a kept copy — `check`
  reports the cited page numbers as *not checked* rather than trusting a count a
  merge may have paired with the wrong document, and the next plain `refdes
  fetch` recounts from those bytes and repairs the record. A remote hash-only pin
  has no bytes here to recount, so only `refdes fetch --update` can establish a
  count for it; a count recorded there without provenance is not trusted either,
  and until `--update` runs `check` reports its page numbers as not checked too.
- **A lockfile that claims no count is left alone.** A hand-written record, or
  one written before any of this, has no `page_count:` and no
  `page_count_error:` — it says nothing about its pages, so nothing is checked
  against it. Every project has to run `refdes fetch` before `check` can pass
  it, and that run records the count: a plain fetch — which re-pins nothing —
  counts from the bytes the record already vouches for, a local file or a kept
  copy. The exception is a remote pin kept hash-only, whose bytes are not on
  this machine: plain fetch does not download them, so only `refdes fetch
  --update` establishes that count, and until it runs `check` reports the
  citation's page numbers as *not checked*, in the same shape (and with the
  same `--require-citations` escalation) as the unreadable-extra case above.

`page:` means the page of the *PDF*, counted from 1 — the same number the
rendered `#page=` fragment opens. A datasheet's own printed page number is a
different number, and citing it is what an off-by-one here looks like; if it
moves between revisions, `section:` is the citation that survives that.

`id` is optional, exactly like a figure's `id=` — give a citation one and
`[[cite:tps62913-ds]]` anywhere in prose (or `[[cite:tps62913-ds|the
datasheet]]` for custom text) links straight to **that citation's row** on
`CMP-PWR-001`'s own page, the item that declared it — never to
`references.html`, which groups by path across every citer instead of naming
one entry. It must be unique across the whole project — one flat namespace,
the same posture figure ids and item ids already have — since it can be
referenced from any item or page, not just the one that declared it. A
duplicate is a build error naming both locations; an id outside
letters/digits/`-`/`_` is rejected at declaration, since it could never be
addressed by `[[cite:...]]` anyway; an unresolved `[[cite:...]]` is a warning
and renders in red, same as any other unresolved reference.

That is all authoring requires. Everything else — the sha256, when it was
fetched, whether it was kept — is computed by `refdes fetch`, never
written by hand:

```bash
refdes fetch                     # every citation in the project
refdes fetch --item CMP-PWR-001  # just this item's
refdes fetch --path docs/sch.pdf   # just this one cited path
refdes fetch --update            # re-fetch even if already pinned
```

`refdes fetch` is the **only** command that pulls, and `build` and `check`
read only the committed lockfile (`.refdes/citations.yaml`) and the local
copies, so they stay completely offline. The one opt-in exception is
[`check --refresh`](cli-reference.md#refdes-check): it re-fetches every
pinned citation to compare hashes, so it touches the network and writes
nothing.

**Pinning vs. keeping a copy.** Every fetched citation is pinned: its sha256 and
fetch time are recorded in `.refdes/citations.yaml`, keyed by path, and
committed. `keep_copy: true` additionally keeps a local copy of the bytes,
content-addressed at `.refdes/copies/<sha256><ext>` — gitignored (`refdes init`
writes the `.refdes/copies/` line into the project's `.gitignore`; add it by
hand if your project predates that), not git LFS, not committed. `keep_copy:` defaults to `false` on purpose: manufacturer
datasheets are generally copyrighted, so "pinned but not kept" (hash-only)
is a complete mode on its own, not a fallback. Citing the same remote path with
inconsistent `keep_copy:` flags across items is a warning.

**Verification**, checked at every `build` and `check`, offline. Both commands report
the same severities; only `build` can escalate them, so the soft rows below stay
warnings at `check` and never fail it:

| Situation | Severity |
|---|---|
| No lockfile entry for a cited path | info (error with `refdes build --require-citations`) — routine until `refdes fetch` runs, so it's hidden unless `-v`/`--verbose` |
| `keep_copy: true`, but the local blob is missing | warning (error with `refdes build --require-citations`) |
| The local blob's hash no longer matches its recorded sha256 | **error, always** |
| A cited local file doesn't exist | **error, always** |
| A cited local file changed since it was pinned | warning naming every citer (error with `refdes build --require-citations`) |
| A `section:` with no resolved page in the lockfile — never fetched, or fetched without `refdes[pdf]` installed | warning naming every citer (error with `refdes build --require-citations`) |
| A `page:` the pinned document does not have — `page: "99"` on an eight-page datasheet, or a page that stopped existing when a revision got shorter | warning naming the citer (error with `refdes build --require-citations`) |
| A `page:` that was never checked against the document — pinned without `refdes[pdf]` installed, so no page count was recorded | warning naming the citer (error with `refdes build --require-citations`) |
| A `page:` whose lockfile count/error is not tied to the pinned `sha256` by `page_count_sha256:` | warning naming the citer (error with `refdes build --require-citations`) |
| A `page:` that is not a positive integer — `0`, `-1`, `eight`, `xiv`, `1.5`, `2-4` | **error, always** — a declaration error, and no file is needed to see it |

The hash-mismatch case is never soft-failed — a corrupted or tampered local
cache is not something `--require-citations` or its absence should decide.
`refdes check --refresh` is the read-only drift scanner: it re-fetches every
pinned citation to a scratch buffer, compares hashes, and reports which items
cite anything that drifted upstream — writing nothing, exiting nonzero on
drift.

It also exits nonzero when a pinned citation **could not be re-fetched** — no
network, DNS failure, connection refused, a timeout, or an HTTP error status from
the origin. That is not drift (no bytes arrived, so there is nothing to compare
the pin against) but it is a check that did not happen, and a drift guard that
passes through an outage, or through a datasheet the vendor has deleted, is not
guarding anything. The run says which citations went unverified and why;
`--allow-unreachable` downgrades those to warnings when you would rather know
without failing (a laptop on a train), and drift findings still exit nonzero.
See [`check --refresh`](cli-reference.md#refdes-check).

An item's citations get their own table on its page instead of showing up in
the generic field table, and every citation in the project is listed once,
grouped by path, on `references.html` (and `references-<board>.html` per
[board](multi-board.md)). See [CLI reference](cli-reference.md#refdes-fetch)
and [output formats](output.md).

## Picking a source value in the browser editor

With `refdes serve`, an item's page shows an **Insert source value** panel
below the body textarea (reached from the bar's **Source** button — see
[the browser editor guide](browser-editor.md)). It reads the files that
*this* item cites (see [Citing a datasheet](#citing-a-datasheet)) and composes
`name = source("path", "key") | unit` lines for a ` ```calc``` ` fence, so
you never type a path, a key, or a number by hand — the line's semantics are
in [math](math.md#reading-a-value-from-a-source-file).

The panel lists only the files the open item cites; a citation on a
*different* item authorizes nothing. CSV files open as key/value lists (the
file must be `key,value` shaped, as above); XLSX files open as a list of
their defined names — workbook-scope names bare, sheet-scope names qualified
(`Sheet1!name`, spelled exactly as a `source()` call must spell them), with
hidden sheets included and marked — and a name `refdes fetch` would refuse
(a range, a blank, text, an uncached formula) is shown with its problem
named, not selectable; PDFs open as page text and need
the optional extra (`pip install refdes[pdf]`). A citation the panel cannot
offer — a remote URL with no kept copy, a type with no reader, a
missing file — is listed with the reason, and the fix, under the list.

The panel is the browser over four `serve` API reads — loopback-only and
token-gated like every other call
([`refdes serve`](cli-reference.md#refdes-serve)):
`GET /api/item/<ref>/sources` lists the item's own citations with each file's
`reader` (`csv`, `xlsx`, `pdf`) and `browse: "rows"`;
`GET /api/item/<ref>/sources/entries?path=&q=` lists one file's entries — a
CSV's rows, a workbook's defined names, a PDF's pages — and is the list behind
the XLSX picker above; `GET /api/item/<ref>/sources/propose?path=&key=&unit=&name=`
composes the calc line; and accepting saves through
`POST /api/item/<ref>/edit` (`op: "set_body"`, plus `pin`), the one write that
lands body and pin together. A real `…/sources/entries` response, fetched from
`refdes serve --no-open --port 8757` against an item citing
`analysis/power-budget.csv`:

```json
{
  "path": "analysis/power-budget.csv",
  "reader": "csv",
  "entries": [
    {
      "key": "rail_3v3_power",
      "raw": "1.85",
      "value": "1.85",
      "line": 2,
      "context": [],
      "selectable": true,
      "problem": "",
      "pinned": "1.85",
      "changed": false
    },
    {
      "key": "rail_5v_power",
      "raw": "3.3",
      "value": "3.3",
      "line": 3,
      "context": [],
      "selectable": true,
      "problem": "",
      "pinned": null,
      "changed": false
    }
  ],
  "truncated": false,
  "rows": 2,
  "problems": [],
  "query": "",
  "limits": { "max_rows": 5000, "max_bytes": 1048576 }
}
```

Each entry carries the raw cell text (`raw`), the canonical decimal
(`value`), the row number, the lockfile pin and a `changed` flag; a row
`refdes fetch` would refuse (text, blank, a range, an uncached formula) is
`selectable: false` with the reader's words in `problem`; `q` filters, and
`limits` with `truncated` report the 5000-row / 1 MiB caps. The same shape
carries XLSX defined names and PDF pages.

For a CSV, click a file and its keys load into a filterable list; a row
whose value does not read as a plain decimal is shown, with its problem
named, and is not selectable. **Review** opens the confirmation panel: the
key, the raw cell text, the canonical decimal, the row and its other
columns, the pinned value if the lockfile has one (flagging
*changed since the pinned value*), and the composed calc line. For a PDF,
click **Previous page** / **Next page** — it opens at the page the citation
names, `page:` or a resolved `section:` — click a row, then one of the
numbers listed for it (nothing is preselected, even a page with one
candidate; a column-header guess is labelled as the guess it is). The
confirm step shows the whole row with your number highlighted and the exact
row text that will be recorded, so `refdes fetch --update` can find the
value again in a revised datasheet.

The **Unit** field starts empty and **Accept and save** stays disabled
until you fill it: the file carries no unit and the panel will not guess
one, not even dimensionless `1`. Suggestions (units the item already uses,
plus `1`) are clickable; a unit refdes does not know is refused in the
panel. The **Variable name** is proposed from the key and is editable; a
name the item already assigns is refused. On a PDF pick the **Source key**
is editable too, and a key that already names a different confirmed
candidate is refused.

Accept inserts the line at the caret's line boundary when the caret sits
inside a ` ```calc``` ` fence, and otherwise at the end of the last one —
with no fence in the body, the panel says to add one. It saves through the
ordinary **Save**: one save writes the body *and* the key's pin into
`.refdes/citations.yaml`, so `refdes build` resolves the new line with no
`refdes fetch` in between. The pinned number is the one the server's reader
read from the file — not the number the browser sent.

The panel reads everywhere the editor reads: a sealed or imported item, and
a server started with `refdes --no-write serve`, can browse every file and
preview every proposal, but accepting is refused with the editor's usual
reason. Accepting a key whose file has changed since its pin is refused,
with `refdes fetch --update --path …` in the message — run it, review the
change, and pick again.

## Not supported

**Raw HTML is disabled**, deliberately. A document cannot inject markup, so a
malicious or careless source file cannot break the page or the build. There is no
option to turn this on.

**Definition lists** and **footnotes** do not render — they need
`mdit-py-plugins`, which is not currently a dependency.

**Callouts** (`::: {.warning}`) are not implemented.

## Where markdown is *not* used

Field values are plain text, not markdown. A requirement's `title`, a bound's
`rationale`, and an option's `because` all render literally. If you need
formatting, put it in the body.
