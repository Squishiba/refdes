# IDs

An ID is the one thing in Refdes that is genuinely permanent. Links, coverage,
content hashes, and every future baseline are keyed on it.

## Allocation

Write items without an `id:`, then run:

```bash
refdes id
```

```
allocated REQ-PWR-005  (items/requirements/power.yaml:36) The unit shall tolerate...
allocated 1 id(s)
```

The ID is written back into your source file, preserving comments and
indentation (the `key:` line is the item's surrogate key, minted on the same
load — see [Surrogate keys](#surrogate-keys)):

```yaml
  # No id yet — refdes id will allocate one here.
  - id: REQ-PWR-005
    key: k7f3m2q9x4a
    body: The unit shall tolerate a sustained 40 V input transient for 100 ms.
```

Use `--dry-run` to see what would be allocated without writing.

## Continuations are allocated by the load

An entry that declares a non-empty `follows:` and has no `id:` — a
continuation of a log thread — is allocated by the next **writable command**,
not by `refdes id` (which allocates for heads: items with no `id:` and no
`follows:`). The load mints the id through the same ledger, so numbers follow
the narrative (oldest entry in the thread first) and nothing is ever reused.
The load-write notice counts it (`minted 1 id(s) while loading`), the blank
ID column in `refdes ls` fills, and `refdes id --dry-run` previews the mint
alongside the head allocations. Under `--no-write` nothing is minted: the
entries are reported as the expected state and stay addressed by key
(see [Surrogate keys](#surrogate-keys)). See
[design/log-entry-ids.md](design/log-entry-ids.md) for the whole rule.

## Choosing your own number

Leave `id:` blank and `refdes id` picks the next free number. If you have a
real reason to pick the number yourself instead — matching a legacy scheme,
a schematic reference, a deliberate sequence — write it as a **quoted
string**, with no prefix:

```yaml
defaults:
  prefix: CAN
items:
  - id: "042"
    body: Bit-timing tolerance, matching the CAN transceiver datasheet's own
          numbering.
```

`refdes id` expands it once, in the file, the moment it sees a prefix to
attach:

```yaml
items:
  - key: m9q4t2w7c1e
    id: CAN-042
    body: Bit-timing tolerance, matching the CAN transceiver datasheet's own
          numbering.
```

That's the whole mechanism — nothing is ever resolved live. The moment the
number is expanded, the stored id is exactly as self-contained and move-safe
as one you typed by hand in full; there is no ongoing lookup for `check` or
`build` to perform, because by the time either runs, the shorthand no longer
exists in the file. A hint left unexpanded is not a live reference either:
`refdes check` reports the item as an error —
`id: 042 has no prefix yet -- run 'refdes id' to expand it into a full id` —
and fails until `refdes id` has run.

**The value must be quoted, always** — even without a leading zero. YAML
reads an unquoted leading zero as octal (`id: 042` parses to the number 34,
not 42), and there is no way to tell, after the fact, whether an unquoted
number like `id: 42` was ever going to be mangled or not — so every unquoted
number is refused with an error, not just the ones that would actually be
wrong, rather than risking a silently incorrect id permanently burned into
the ledger.

A number that's already used, or was burned by an earlier item under the
same prefix (even one since deleted), is refused the same way a duplicate
full id is — pick a higher number, or leave `id:` blank and let the
allocator choose.

## Numbers are never derived from position

This is the rule everything else depends on. If IDs came from an item's position in
a file, inserting a requirement at the top would shift every ID below it — silently
repointing every link, invalidating every hash, and orphaning all history.

So allocation happens once, at author time, and the result is written into the
file. Inserting an item later gives it the next free number wherever it sits:

```yaml
items:
  - id: REQ-TMP-001
    body: First.
  - id: REQ-TMP-003     # inserted later, keeps its own number
    body: Inserted in the middle.
  - id: REQ-TMP-002
    body: Second.
```

Out of order in the file, stable forever. Position in the file is not the
display order either: `refdes ls` and the site's item lists sort by id (log
entries by date), so the item inserted in the middle above lists after
`REQ-TMP-002`, wherever its number puts it.

## Numbers are never reused

Deleting `REQ-PWR-003` does not free `003`. The ledger at `.refdes/ids.yaml`
records the high-water mark per prefix:

```yaml
allocated:
- REQ-PWR-005
burned:
  BND-THM: 2
  LOG-PWR: 1
  REQ-PWR: 5
```

Someone reading revision B in two years must find that ID meaning what it meant
then. **Commit this file** — if two branches allocate from different ledgers, they
will hand out the same number.

**This guarantee is enforced for numbers `refdes id` assigns, and for a
quoted numeric hint it expands** ([choosing your own
number](#choosing-your-own-number) above) — both are checked against the
ledger before being written. It is **not** enforced for a fully hand-typed
id: nothing stops `id: REQ-PWR-003` from being typed by hand after the item
that originally held it was deleted, and `refdes check` accepts it silently.
This is a known, investigated gap (issue #6, finding 10 part 2), not an
oversight left unexamined — every check considered (comparing the new id's
number against the ledger's high-water mark, or against the `allocated`
list, in any combination) either false-positives on an ordinary project
(most projects have hand-typed ids sitting below some other id's number
under the same prefix, which is completely normal) or fails to catch a
same-id reuse, because "the same item, never touched" and "a different item,
hand-typed with the exact former id" produce byte-identical project state —
nothing left over anywhere says which one happened. `refdes audit` reports
`allocated` entries with no live item and no `former_ids:` explaining them,
which catches the moment right after a deletion, before any retyping — but
not a delete-and-retype done in the same edit, which closes that window
before anything ever looks. Closing this fully needs identity that survives
an id being retyped, which is what surrogate keys provide — with one
condition, described under [Surrogate keys](#surrogate-keys): a reference
that is still *bare* resolves by display id, so a reused id captures the
project's bare references until the first writable load expands them.

## Surrogate keys

A **surrogate key** is an opaque, immutable 11-character identifier (e.g. `k7f3m2q9x4a`) that the tool mints once per item and never changes. It is written into the item's source file as `key: k7f3m2q9x4a` and stays there forever — unlike the display `id:`, which can be renamed.

Surrogate keys close that gap:

- **Structured links and `checks: against:`** resolve by key once the reference carries one: in a `DISPLAY-ID@key` composite the key half decides the target, and only the label is refreshed. When a target is renamed, the link still points at the same item because the key hasn't changed. The tool rewrites bare references to `DISPLAY-ID@key` composites and refreshes the display half automatically on the next writable load; a reference that is still bare resolves by display id.

  "Still bare" is a real state, not a theoretical one: it is every reference in a project that has never had a **writable** load, because `--no-write` suppresses both minting and expansion. A bare reference therefore does *not* survive an id being reused — delete `REQ-PWR-003` and create an unrelated item under that id on a never-writable-loaded project and every bare reference to it re-attaches to the new item, silently (`0 errors`, exit 0). Once a writable load has run, references carry keys and a reused id captures nothing: each one reports `points at key '...' which no item declares` instead. One `refdes check` is enough to reach that state.
- **Baselines and seals** are keyed by surrogate key after adoption (before it, by display id, with a baseline entry carrying its own key inside). A renamed item is recognised as the same item across baselines either way — reported as `relabelled`, not `removed` + `added`.
- **Board/workspace membership** follows the key, so moving and renaming an item in the same change still warns correctly.
- **Duplicate and corruption detection** — the tool validates key format (Crockford base32 with a Damm check character) and uniqueness on every build.

Keys are minted automatically as a side effect of loading the project — every command that loads and builds it, plus the own-transaction passes of `refdes rename`, `refdes standard upgrade`, and `refdes keys adopt` — gated by `--no-write`. A project that has never run `refdes keys adopt` uses the **legacy** scheme: baselines, seals, and the membership manifest are keyed by display id (a baseline entry additionally carries its surrogate key inside). Running `refdes keys adopt` converts the project to the **adopted** scheme: those files are re-keyed by surrogate key, the adoption marker `.refdes/keys-adopted.yaml` is written, and future stamps/seals/manifests use key-keyed storage.

You don't need to run `keys adopt` to benefit from keys — minting, link expansion, and the corruption lint work immediately. Adoption is a one-time explicit step that rebases history (baselines, seals, membership) so the immutable identity is the primary key everywhere. See [`refdes keys adopt`](cli-reference.md#refdes-keys-adopt) and [`refdes audit`](cli-reference.md#refdes-audit) for the commands.

## Prefixes

The prefix comes from, in order:

1. `prefix:` on the item itself (a list entry, or one item in a multi-item
   markdown file — see [authoring](authoring.md#prefix-per-item))
2. `defaults.prefix` in a list file or a markdown file's leading `defaults:`
   block (`REQ-PWR`)
3. the type's own `prefix` — declared by the standard, in
   `refdes-schema.yaml` for a type you define yourself (`REQ`)

Prefixes may contain hyphens, which is how you get `REQ-PWR-001` and `BND-THM-001`
from the same `requirement`/`bound` types.

Whatever mints an id follows that list, `refdes id` and the
[browser editor's New Item form](cli-reference.md#refdes-serve) alike: an item
created into a file whose `defaults.prefix` is `REQ-PWR` gets a `REQ-PWR-*` id,
the same one `refdes id` would have given it. A brand-new file has no
`defaults:` block to inherit, so the first item in one numbers from the type's
own prefix.

**A hand-typed id should start with this prefix.** Declaring `prefix: CAN`
and then typing `id: CNA-001` — usually a typo, not a deliberate choice —
is shown by `refdes check` as a nonblocking warning and is never silently
rewritten:

```
WARNING items/can.yaml:6 [CNA-001] — id 'CNA-001' does not match this item's prefix 'CAN' (from defaults:)
```

This is a pure comparison of two values the project already knows — no
resolution, nothing ambient. Surrogate keys now carry structured-link,
backlink, baseline, and seal identity, so a display-prefix mismatch does not
make the project invalid. The warning remains useful because prefixes carry
human meaning and the display id still appears in external citations. Fix
whichever value is wrong; only you change it. A free-form suffix typed
directly into the id (see below) is not a mismatch — the check only requires
the id to *start with* the declared prefix, not equal it exactly. A type's
`legacy_prefixes:` — the retired prefix a merged type inherits, hardware@3's
`log` carrying `DEC` — count as declared here too, so ids migrated under the
old prefix are not flagged, as long as the file declares no `prefix:` of its
own.

## Width

`id.width` in `refdes-project.yaml` sets zero-padding:

```yaml
id:
  width: 3      # REQ-PWR-004
```

Set this generously at the start. Going from `-004` to `-0004` later means either
breaking existing IDs or living with permanent inconsistency. Three digits suits
most boards; use four if you expect more than a thousand of any one prefix.

## Merge collisions

Two branches can both be allocated `REQ-PWR-004`. Merging puts them side by side
and `refdes check` fails:

```
ERROR items/requirements/power.yaml:22 [REQ-PWR-004] — duplicate id 'REQ-PWR-004'
      (also defined at items/requirements/thermal.yaml:9)
```

Renumber whichever is younger. This is safe **only before the ID has appeared in a
baseline**, which gives the rule to remember:

> An ID is provisional until it is baselined. After that it is frozen forever.

Sequential numbering plus detection is a better trade than collision-proof random
suffixes, which nobody wants to read or type.

## Renumbering: `former_ids:`

Migrating into Refdes, or renumbering to adopt a [board
token](multi-board.md), leaves external references -- schematics, review
notes, commit messages -- citing an id that no longer exists. `former_ids:`
records what an item used to be called, so those references still resolve:

```yaml
- id: REQ-CAN-001
  body: The bus shall recover from a bit error within one frame.
  former_ids: [CAN_00]
```

`[[CAN_00]]` and a bare `CAN_00` in prose now resolve to `REQ-CAN-001`,
rendered with a visible "(formerly CAN_00)" marker rather than a silent
redirect -- a reader following the old id needs to see it landed somewhere
else. Bare (bracket-free) autolinking only reaches an id shaped like
`PREFIX-NNN`, the same pattern any live id already needs; a former id from an
external scheme that doesn't fit that shape -- `CAN_00` above, underscore-
joined rather than hyphenated -- still resolves, but only written explicitly
as `[[CAN_00]]`. `refdes check` warns when a declared `former_ids:` entry
can't bare-autolink, so the gap is visible instead of a silent no-op.

A `former_ids:` entry naming a still-live id -- another item's, or its own --
is a build error: `former_ids` may only retire ids, never claim one still in
use. So is a former id declared by two different items, since a reference to
it has to resolve to exactly one. Every retired number is also burned into
the ledger's high-water mark, the same as an allocated one, so the allocator
can never reissue it. `refdes audit` lists the full former-id mapping.

Writing `former_ids:` by hand for every item a renumbering touches is easy to
skip, which is exactly how the mapping gets lost in the first place.
`refdes former-ids propose` infers candidates by comparing the most recent
[baseline](lifecycle.md) to the live project -- see [CLI
reference](cli-reference.md#refdes-former-ids-propose) -- and writes nothing
until you confirm which ones to accept.

## Looking an item up by a retired id

The retired id is what the world outside this project keeps using, so every
place that answers "what is REQ-PWR-001?" answers it:

```bash
refdes ls REQ-PWR-001
NEED-PWR-001  requirement  The 3V3 rail shall supply 1.2 A continuous. (formerly REQ-PWR-001)
```

`ls`'s free text reaches `former_ids:` under the same substring and case rules
as ids, titles and `tags:`, and the row says where the old id went rather than
leaving you to infer it. See [`refdes ls`](cli-reference.md#refdes-ls). In the
built site the item's own page lists its former ids under the title, and every
hover preview card for it carries a *formerly known as* row
([links](links.md#hover-previews)); the VS Code hover says the same.

If a retired id has since been reused by a different item, the live item wins
the id outright -- `refdes ls` lists *it*, and names the item still recording
the old one under the table, because that combination is a build error
(`refdes check` reports it) and the two cannot both be right.

## Planning ahead for multiple boards

If there is any chance of a second board, put a board token in the prefix now:

```yaml
defaults:
  prefix: REQ-A-PWR      # not REQ-PWR
```

It costs nothing today and it is the difference between splitting boards into
separate projects later and being unable to. See
[multiple boards](multi-board.md).

## A recommended shape: `<TYPE>-<BOARD>-<CATEGORY>-<NNN>`

Everything above composes into one convention worth naming, not a new
mechanism:

```
REQ   -   PWR   -   AI   - 004
TYPE      BOARD      CATEGORY  NNN
```

- **Type** is the type's own prefix (`REQ`), declared by the standard — in
  `refdes-schema.yaml` for a type the project defines itself.
- **Board** is a token folded into `prefix:` — `REQ-PWR` — exactly as
  described above. It is expressed through `prefix:`, not derived from
  anything: there is no board- or workspace-aware id segment, and this is
  deliberate. Baking a board name into the id *once, at allocation, and
  never re-resolving it* is the only safe form a derived segment could
  take — which makes it behave exactly like the prefix you already declare
  once per file. `.refdes/boards.yaml` already treats a board move as a
  normal, expected event (`refdes build --accept-board-move`); a live id
  segment tracking board membership would put this convention at war with
  that. Nothing stops a board segment being added as a real mechanism
  later — but it is easy to add and hard to unpick once ids in the wild
  depend on it, so this project does that deliberately, not by omission.
- **Category** is free-form and author-chosen — `AI`, `PWR`, `IO`, whatever
  groups this project's own items usefully (`REQ-PWR-IO-004`,
  `CMP-PWR-EXP-PCIE-002`). There is no scheme change here either: it is
  just more of `prefix:`, or typed straight into the id and left there,
  whichever reads better for a given board. `refdes check` only requires
  the id to *start with* the declared prefix (see above), so a category
  segment typed into the id and not mirrored in `prefix:` is never flagged.
- **Number** is [chosen or allocated](#choosing-your-own-number) as
  described above.

Nothing enforces this exact shape — it is a naming convention this project
follows, not a schema Refdes validates beyond "starts with the declared
prefix." Adopt as much or as little of it as makes ids in your own project
easy to read at a glance.
