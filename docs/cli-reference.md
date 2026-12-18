# CLI reference

```
usage: refdes [-h] [-V] [-c CONFIG] [--no-write]
              {serve,build,check,revision,release,index,ls,thread,navis,work,id,fetch,audit,recover,init,new,schema,standard,keys,rename,calc-rewrite,stub-tests,former-ids,history} ...
```

| Global option | Effect |
|---|---|
| `-V`, `--version` | Print one line, `refdes <version>`, naming the `refdes` you are actually holding, and exit `0`. Needs no project, no config, and no subcommand. The number is read from the installed package's own metadata, so it cannot disagree with what `pip show refdes` reports; run from a raw checkout with nothing installed, it prints `refdes (version unknown -- not installed as a package)` rather than raising. |
| `-c`, `--config PATH` | Use this `refdes-project.yaml`. Default: search upward from the current directory. |
| `--no-write` | Never modify anything under `items/` or `.refdes/`. Suppresses: key minting, continuation id minting (entries declaring `follows:` with no `id:`; see [IDs](ids.md#continuations-are-allocated-by-the-load)), link/check expansion to composite form, `.refdes/schema.json` regeneration, seal recording, board/workspace membership manifest, baseline stamping, and the ID ledger. Explicit write commands behave differently: commands with `--dry-run` (`id`, `rename`, `calc-rewrite`, `stub-tests`, `standard upgrade`) report what would change and write nothing; `revision`/`release` report "would stamp" and write nothing; `keys adopt` and `keys restore` report the full plan and write nothing; commands that fundamentally write (`fetch`, `init`, `standard add-preset`, `standard remove-preset`, `former-ids propose --confirm`, `history capture`, `history redact`, `history migrate-seals`, `navis archive`, `navis restore`, and `recover` while an editor transaction journal is pending) **refuse to run** under `--no-write` and exit 2 (`recover` on a project with no journal reports "nothing to recover" and exits 0). `refdes build --no-write` still writes the site — that is the command's own output, not a side effect. |

Exit codes: `0` success, `1` errors found, `2` configuration error (including `--no-write` refusal).

One case the two non-zero codes do not divide cleanly, worth knowing before you
branch on it: **an argument naming something that does not exist** — an item id,
a baseline, a preset, a type, a file. Each command decides for itself, and its
section above or below is the authority; today the split is:

| You named | Command | Exit |
|---|---|---|
| an item that is not in the project, or one on no thread | `history capture`, `history redact`, `thread` | `2` |
| a preset the pinned standard lacks, or one not selected | `standard add-preset`, `standard remove-preset` | `2` |
| a mapping file that is not on disk | `rename` | `2` |
| a revision name that is not a usable name | `revision`, `release` | `2` |
| a base standard or preset that does not exist | `init` | `2` |
| an item that is not in the project, or one with no `citations:` field; a path nothing cites | `fetch --item`, `fetch --path` | `1` |
| a baseline that was never stamped | `former-ids propose --baseline` | `1` |
| a type the merged schema does not declare | `new`, `schema --graph` | `1` |
| a board or workspace that is not declared | `check --board`, `check --workspace`, `build --reseal` | `1` |

The `1` rows are not one rule applied consistently: the last of them reports
through the ordinary `ERROR <project> — …` diagnostic channel, where `1` is the
only code a diagnostic gets. Treat any non-zero as failure unless you have
read the specific command's section. `refdes ls --board nosuchboard` is the one
command that reports a name nobody declared as `no items match` and exits `0`.

One case is about the outside world rather than the project, and a script
branching on `1` should know it exists: `check --refresh` exits `1` both when it
found drift **and** when a pinned citation could not be re-fetched, so on a
network outage a drift guard fails rather than passing unchecked. The two are
told apart by the diagnostics — `could not refresh …` and `could not be
refreshed, so upstream drift was NOT verified` mean nothing was checked, while
`N citation(s) drifted` means everything that answered was compared and differs —
and `--allow-unreachable` puts the first kind on the exit-code-0 side
deliberately. See [`check`](#refdes-check).

One more case the table above does not cover, because it is about a
*destination* rather than a name: a file or directory the filesystem will not
accept. That is a condition of the filesystem, not of the project, so no
command in that state prints a Python traceback — each either degrades and says
what it could not write, or refuses:

| What is not writable | Command | What it does |
|---|---|---|
| `.refdes/` (seal file, membership manifest, `schema.json`) | `build`, `revision`, `release` | An error naming the file and what was therefore not recorded, and **exit 1**. The site is still rendered if its own directory is writable. |
| `.refdes/` (the save journal) | an editor save (`refdes serve`) | The save is refused: `the save journal could not be written: …; the write landed nowhere`, no journal directory is created and no item file is touched. An unarmed save is the kill-with-no-recovery the journal exists to end, so the journal's own write failure outranks the save. |
| the `site.out` directory | `build` | Refuses: `error: cannot write the site to <dir> …`, **exit 2**. There is no partial "site written to" to print. |
| `.refdes/baselines/<name>.yaml` | `revision`, `release` | Refuses: `error: cannot write .refdes/baselines/<name>.yaml (read-only tree?) …`, **exit 2** — with the operating system's own reason in the parenthetical when the reported failure cannot be a read-only tree, as with `id` below. A stamp that did not happen is never reported as one that did. |
| a baseline's stored-hash format rewrite | `audit`, `former-ids propose` | Names the file and carries on, **exit 0**. A baseline already on disk holds correct content; only its format lags the current hash definition, and the diff is computed in memory either way. |
| the `.refdes/history/` store | `history capture`, `history redact`, `history migrate-seals` | Refuses: `error: cannot write .refdes/history/… (read-only tree?) -- nothing was captured`, **exit 1**. A snapshot that was not taken is never announced as one that was. |
| a seal hash or baseline entry carried forward, or an item file rewritten | `rename`, `calc-rewrite`, `standard upgrade` | `refused:` naming the file — a carried baseline entry's refusal naming the operating system's own reason where the failure cannot be a read-only tree, as with `id` below; the seal-carry refusal carrying the marker for every failure, its writer reporting a plain yes/no with no OS error in hand — **exit 1**, and the whole operation is rolled back. The carried hash is the only record that the rename was not an edit to a sealed entry or a stamped baseline, and a rename that lands in some item files and not others is not a rename. |
| an id written back into its source file, or `.refdes/ids.yaml` | `id` | `cannot write <file> (read-only tree?) -- …`, **exit 1**; when the reported errno shows the cause is not a permission, the parenthetical is the operating system's own reason instead — `cannot write .refdes/ids.yaml (No space left on device) -- …` on a full disk. An id that never reached its source file is not allocated and its number stays free; the ledger is what stops a deleted item's number being reused, so a refusal to record it is reported too. |
| a `stub-tests.md` | `stub-tests` | `refused:` naming the file, **exit 1**. The files are independent (one per workspace/board, holding only their own scope's stubs) and a written stub is the author's, so what landed stays and what was refused is named; re-running picks up exactly the missed ones. |
| `refdes-project.yaml` | `standard add-preset`, `standard remove-preset` | `error: cannot write refdes-project.yaml (read-only tree?) -- …`, **exit 2** — the code these two already use for "your config is not what you asked for it to be". |
| an explicit write through `keys adopt` / `keys restore` | `keys adopt`, `keys restore` | `refused:` naming the operating system's own errno, **exit 1**, no traceback. Deliberately the family of explicit writes that *never* carries `(read-only tree?)` (`id`'s refusals carry it only when the failure could be one), so a filter written on that marker will miss them. |

`--no-write` needs none of this: it never attempts the write, so it is
unaffected by whether the tree would have taken it.

### Matching a read-only refusal in a log

**Match on `(read-only tree?)`.** It is the string almost every read-only
refusal above carries, whichever of the two shapes it arrives in, and it is
the part of the message that never varies (the exceptions are called out
below):

```
# commands that print diagnostics of their own: one line per refused file
WARNING items/bounds/thermal.yaml:1 — could not write this file (read-only tree?); run with --no-write to silence this

# commands that print none: one summary line naming the files
(load could not write this file (read-only tree?) -- .refdes/schema.json, items/bounds/thermal.yaml, items/log/entry.md, items/log.yaml (+3 more); run with --no-write to silence this)
```

The split is deliberate, and worth knowing which side of it a command is on
before writing a filter. A command that reports (`check`, `build`, `index`,
`revision`/`release`) prints one line per refused file and no summary. A
command that prints only its own output (`ls`, `id`, `fetch`, `audit`,
`former-ids propose`, and the `history` commands) has nowhere to put a
per-file diagnostic, so it names the files once in a parenthesised summary
instead. A filter should therefore not assume *which* shape it will see —
match on the shared sentence, not on the prefix — because a command can be on
either side, and `stub-tests`, which reports its own `build` diagnostics
*after* announcing the load, currently prints both.

Both shapes are the same sentence, `could not write this file (read-only
tree?)`, followed by what the refusal cost and how to silence it — so a filter
written for the longer `could not write this file (read-only tree?)` catches
both shapes too, and is the more precise choice if you only care about the
load-time writes (key minting, link expansion, `.refdes/schema.json`). The
refusals in the table that name a *specific destination* the user asked for
(`error: cannot write .refdes/baselines/rev-b.yaml (read-only tree?) -- …`)
put the path first and so do not contain that longer string; they carry
`(read-only tree?)` for every failure a read-only tree could produce (a
permission denial, a read-only filesystem), which is why that is the substring
to write against. Three exceptions. The destination refusals of `id`, and of
`revision`/`release` stamping `.refdes/baselines/` (the stamp refusal and the
revision engine's carried-baseline refusal both report the cause the operating
system gave, not a read-only guess), report the operating system's own reason
for failures that cannot be a read-only
tree — a full disk is refused as `(No space left on device)`, not as a
permission — so a filter on the marker sees the tree-write refusals of those
commands when the tree is read-only and not when the disk is full; the rule is
the same one this section states for the two commands named next: the marker is
a claim refdes only makes where a read-only tree could be the cause. `build`'s
refusal for the site directory reports the operating system's own reason,
because that write can be refused for reasons that have nothing to do with a
read-only tree (a file sitting at the `site.out` path is refused as
`File exists`), so the marker would be a claim refdes cannot make there; and
`keys adopt` / `keys restore` report the `OSError`'s own errno for the same
kind of reason — their write is deliberately left outside the refusal
machinery — so a filter on the marker will miss those two commands. The
seal-carry refusal of `rename`/`calc-rewrite`/`standard upgrade` keeps the
marker for every failure: the seal writer reports a plain yes/no, with no
operating-system error in hand to read a cause from, and the rule above is
the rule for refusals that carry one.

The full rationale, and what an explicit write (`rename`, `keys adopt`)
does instead, is in [keys §2](design/keys.md#a-tree-that-will-not-take-the-write).

---

## `refdes build`

Validate, evaluate, and render the site plus `items.json`.

| Option | Effect |
|---|---|
| `-o`, `--out DIR` | Output directory, overriding `site.out` |
| `--keep-going` | Exit 0 even when there are errors |
| `--reseal [BOARD]` | Accept edits to sealed append-only entries. Bare, accepts every board's; name one board to scope it, e.g. `--reseal power`. A `sealing: history` type has nothing to reseal: the flag is accepted, warns `sealing no longer applies to the '<type>' type; nothing was rewritten`, and rewrites nothing |
| `--accept-board-move` | Accept a recorded [board](multi-board.md) or [workspace](workspaces.md) change for an item |
| `--require-citations` | Promote citation pin-state diagnostics to an error: unpinned citation, missing cache blob, a local citation changed since pinned, a `SOURCE FILE CHANGED` source pin, and an unresolvable `section:`/`page:`. Citation warnings outside that list stay warnings — `inconsistent keep_copy:`, a case-mismatched citation path, a `page:` that disagrees with its resolved `section:` — and a corrupt blob or missing cited file is already an error everywhere. Full table: [citation severities](markdown.md#citing-a-datasheet) |
| `--dry-run` | Render the site without sealing |
| `-v`, `--verbose` | Also show info-level diagnostics (routine states hidden by default) |

```bash
refdes build
refdes build -o public --keep-going
refdes build --reseal power
refdes build --dry-run
```

Build also **seals** any new entry of a `sealing: build` append-only type it
finds — not the bundled `hardware@3` `log`, which is
[history-backed](design-log.md#history-backed-types-sealing-history) and never
sealed (`--reseal` then says it has nothing to do). Seals are
stored per board — `.refdes/log-seal-<board>.yaml` for a registered board's own
entries, `.refdes/log-seal.yaml` for entries with no board (the only file used
at all when the project has no `boards:` registry). `--reseal <board>` only
accepts edits to that board's own entries; every other board's still fail as a
normal violation.

`--dry-run` skips only that seal-recording side effect — the site is still
rendered for real, to the same output directory, watermarked with a "Draft
build" banner on every page. This is different from `id`/`rename`/
`stub-tests`'s own `--dry-run`, which print a preview and write nothing: the
whole point of running `build` is the rendered site, so a dry-run that wrote
no HTML would be useless for "let me see what this looks like without
committing to it yet."
`--keep-going` is for local iteration when you want to look at the site despite
a failing check. Do not use it in CI — it defeats the point.

On a read-only checkout, `build` still renders the site and still runs every
check; what it cannot do is record anything under `.refdes/`. Each refused
write is named, and the run exits `1` rather than reporting a clean build over
entries it did not seal:

```
ERROR   .refdes/log-seal.yaml — could not write this file (read-only tree?) -- the entries in it are NOT sealed, so they have no append-only protection until a build can write this file; run with --no-write to silence this
```

If the site's own output directory is the thing that will not take the write,
`build` refuses instead — there is no partial site worth printing — and exits
`2` naming the directory. Point `-o/--out` somewhere writable, or make the tree
writable.

A log filter for either shape is in
[matching a read-only refusal](#matching-a-read-only-refusal-in-a-log) above.


---

## `refdes check`

Validate without rendering. Faster, and verifies existing seals without creating
new ones — which makes it the right command for CI and pre-commit hooks. No
rendered output, no new seal, no board or citation manifest, and no baseline is
written. Loading the project can still write back surrogate `key:` fields and
expand resolvable link and `check` targets to composite form, and
`.refdes/schema.json` (the gitignored editor-completion schema) is refreshed by
most commands that load the project, this one included. Run
`refdes --no-write check` for a run that writes none of those either.

```bash
refdes check
```

```
ERROR   items/log/log-pwr-001-regulator.md:2 [LOG-PWR-001] — P_dens violates BND-THM-001: worst case 0.2366 W/in² vs <= 0.15 W/in^2
WARNING <project> — 1 item(s) with no coverage — see coverage.html
20 items, 1 errors, 8 warnings
```

(Wrapped here for the page; the tool prints each diagnostic on one line.)

Errors go to stderr, warnings to stdout. Every diagnostic leads with
`file:line`, so editors and CI annotations can link straight to the source.

| Option | Effect |
|---|---|
| `--refresh` | Also re-fetch every pinned remote [citation](markdown.md#citing-a-datasheet) and report drift (network; writes nothing). A pinned citation whose bytes cannot be obtained **fails the run** — see below |
| `--allow-unreachable` | With `--refresh`, report a citation that could not be re-fetched as a warning instead, so the exit code reflects only real findings |
| `--board NAME` | Only report diagnostics for one [board](multi-board.md)'s own items |
| `--workspace NAME` | Only report diagnostics for one [workspace](workspaces.md)'s own items |
| `-v`, `--verbose` | Also show info-level diagnostics |

`--board`/`--workspace` are report filters, not a smaller build: the whole
project is still parsed and every link still resolved, so a log entry on one
board that `satisfies` a requirement on another still checks correctly. Only
what gets *printed* — and the item count in the summary line — is narrowed to
that scope's own items. A diagnostic that isn't attributable to any one item
(a project-level warning, for instance) is never hidden by either flag. The
two are combinable.

```bash
refdes check --board power
refdes check --workspace product-a
```

`--refresh` is the only thing that ever makes `check` touch the network, and
even then it writes nothing — it re-fetches each pinned remote citation to a
scratch buffer, compares hashes, and reports which items cite anything that
drifted (a local citation is already re-hashed against its pin on every run,
so there is no second upstream to ask):

```bash
refdes check --refresh
```

```
1 citation(s) drifted from their pinned hash:
  https://www.ti.com/lit/ds/symlink/tps62913.pdf
    pinned    a1b2c3...
    upstream  d4e5f6...
    cited by  CMP-PWR-001
```

Exits non-zero on drift, same as on any other error — **and** on a pinned
citation that could not be re-fetched at all. Drift means the bytes changed; an
unreachable source means no bytes arrived, so there is nothing to compare the pin
against, and a scan that checked nothing must not report success. That covers the
network being down and the vendor having deleted the datasheet, which are
indistinguishable from `check`'s side:

```
ERROR   <project> — could not refresh https://www.ti.com/lit/ds/symlink/tps62913.pdf: <urlopen error [Errno 111] Connection refused> -- upstream drift was NOT verified for this citation (no bytes arrived, so there is nothing to compare the pin against) -- the run cannot claim to have checked it. Fix the network or the urls, or pass --allow-unreachable to treat an unreachable source as a warning and let the exit code reflect only real findings (you then get no guarantee that every pinned source was checked at all)
```

One line per unreachable url, each carrying its own reason and its own remedy.
With more than one there is a second line as well, the count — the one thing a
per-url line cannot say — and with one there is not, because a line naming the
url and a line saying that one citation could not be refreshed are the same
fact twice.

A partially reachable project is not an exception: every url is attempted, the
ones that answered are compared and reported as usual, and the unreachable ones
fail the run on their own count. Drift in a reachable citation still exits
non-zero regardless.

`--allow-unreachable` is the deliberate way to give that up — for a laptop on a
train, where the network failing is not information about the design:

```bash
refdes check --refresh --allow-unreachable
```

```
WARNING <project> — could not refresh https://www.ti.com/lit/ds/symlink/tps62913.pdf: <urlopen error [Errno 111] Connection refused> -- upstream drift was NOT verified for it -- drop --allow-unreachable to fail the run on this instead
2 items, 0 errors, 1 warnings
```

What you give up is the guarantee that `--refresh` reached every pinned source:
whatever could not be fetched stays unverified, and a datasheet deleted at the
vendor passes exactly as a dead network does. Drift findings and real project
errors still exit non-zero — the flag changes the severity of "could not check",
never the verdict on "checked, and it differs". Without `--refresh` it does
nothing and says so.

---

## `refdes revision <name>`

Cut an internal checkpoint. Stamps `.refdes/baselines/<name>.yaml`
unconditionally, past the always-on error floor — no readiness gate by
default. No flags; the name is the only argument.

```bash
refdes revision rev-c
```

```
41 items, 0 errors, 0 warnings

revision 'rev-c' stamped: 41 items.
  .refdes/baselines/rev-c.yaml
```

Re-running the same name with identical content is a no-op (exit 0, file
untouched); with different content it's an error (nothing written) — a
name is a permanent label once stamped. If the existing baseline carries
older-format entries whose stored hashes can't be checked against the current
definition, the conflict output names them on an `uncomparable N` line first —
part of the mismatch may be the hash definition having moved, not content.
See [lifecycle](lifecycle.md#edge-cases).

---

## `refdes release <name>`

Run the full readiness gate (`release_gate:` in `refdes-project.yaml`) and
stamp `.refdes/baselines/<name>.yaml` only if every enabled rule passes. On
failure, nothing is written and the blocking rules are printed. No flags —
running this when the project isn't ready *is* the check; there is no
`--dry-run`.

```bash
refdes release rev-b
```

```
41 items, 0 errors, 0 warnings

release 'rev-b' blocked -- not stamped:
  FAIL     draft_items            REQ-PWR-004, REQ-PWR-005
  pass     unpinned_citations
  pass     missing_kept_copies
  FAIL     uncovered_requirements BND-THM-002
  skipped  unverified_requirements
  skipped  info_check_failures
  pass     unaccepted_board_moves
  pass     unaccepted_workspace_moves
  skipped  open_tasks
  skipped  captured_edits
```

The list is always all ten rules, printed in the order above;
`release_gate:` in `refdes-project.yaml` (see
[lifecycle](lifecycle.md#the-readiness-gate)) decides which run and which
print `skipped`. Fix what's listed and run it again. On success, a nudge to
record the release in the [design log](design-log.md#after-a-release), with a
starter entry — printed, never auto-written. See [lifecycle](lifecycle.md) for
the full readiness gate, the baseline file's shape, `stamped_by`, and the diff
`refdes audit` surfaces against it.

`revision` and `release` both exist to write one file, so if the filesystem
will not take it they refuse rather than degrade: the run exits `2` naming
the path, and never prints the word "stamped".

```
error: cannot write .refdes/baselines/rev-b.yaml (read-only tree?) -- revision 'rev-b' was not stamped. Make the tree writable and run it again, or run it with --no-write to see what it would stamp.
```

Nothing is written in that case, so re-running against a writable tree stamps
for real — a refused stamp is not a partial one. Every other check still ran
and is still reported: the refusal is about the destination, not the project.

---

## `refdes index`

Print the project's machine-readable payload — items with their fields, links,
calcs, checks and `file:line`, beside the `coverage`, `types`, `next_ids` and
`diagnostics` that always go with them (`threads` too, when the project has any
`follows:`-chained entries, `navis` too when it has Navis markers, and
`boards`/`workspaces` when those registries are declared) — as JSON on
stdout, which is what the VS Code extension and other editor tooling read,
without rendering the site. Does everything `check` does,
and emits the export instead of a report.

| Option | Effect |
|---|---|
| `--compact` | Minified output, for tooling |

```bash
refdes index | jq '.coverage'
refdes index --compact
```

This exists for editor tooling and scripts that need the index on every save —
rendering hundreds of HTML files each time would make that unusable. Diagnostics
come back as structured JSON under `diagnostics`, so nothing has to parse console
output.

An items file that fails to parse is printed to stderr — but `index` still emits
the JSON for everything that did load, and still **exits 0**. It is the one
command whose exit code is deliberately left alone: the VS Code extension
discards the whole index on a non-zero exit, so a half-typed YAML file mid-edit
would blank the editor on every save.

---

## `refdes ls`

List existing items as aligned text: id, type, workspace, board, title —
`index`'s CLI-native counterpart, the same underlying data, filterable and
readable without piping it through something else. For anyone not using the
VS Code extension: a quick check over SSH, a scripted query, or deciding what
to reference while reviewing a PR diff. The workspace column appears only on a
project that declares `workspaces:`, so a project without one gets the columns
it has always got.

The listing comes from the same writable load `build` does, so on a cold project
the files can be edited before the first row prints: the load mints the
[surrogate keys](ids.md#surrogate-keys) the items are missing and expands bare
link references to composite `ID@key` form, and `ls` names what it wrote on the
line above the listing — `(rewrote 1 reference(s) while loading)` on a project
whose items already carry keys, `(minted 2 key(s) and rewrote 1 reference(s)
while loading)` on one that started with none. The global `--no-write` keeps
the listing from touching anything.

| Option | Effect |
|---|---|
| `--type TYPE` | Only items of this type |
| `--board BOARD` | Only items on this board |
| `--workspace WORKSPACE` | Only items in this [workspace](workspaces.md) |
| `--file PATH` | Only items declared in this source file |
| `--tag TEXT` | Only items with a tag containing this text |
| `--keys` | Add the surrogate-key column: each item's key exactly as `refdes index` reports it (`items[].key`), blank for an item with none — the key half of a composite `ID@key` pin (see [links](links.md#structured-link-targets-composite-form-and-automatic-refresh)). Opt-in: without the flag the listing is byte-identical to the one people and scripts parse |
| `QUERY ...` (positional, optional) | Free text, matched against the item's id, its title, `tags:` and `former_ids:`, case-insensitive. Zero or more words; the whole quoted string is the query, as in `refdes ls "current limit"` or `refdes ls req-sys-0` |

```bash
refdes ls
refdes ls --type bound --board platform
refdes ls --workspace product-a
refdes ls --file items/common/power.yaml
refdes ls "current limit"
refdes ls --tag "current limit"
refdes ls REQ-PWR-001
refdes ls --keys
```

An items file that fails to parse is printed to stderr and `ls` exits 1 — the
listing of what did load is unchanged, it simply no longer passes for a
complete answer.

The board column is omitted entirely when the project has no `boards:`
registry, matching every other place board is conditionally shown.

`--keys` puts the surrogate key in its own column, between the id and the
type — the value `index` prints as `items[].key`, read straight from the
same field, never recomputed:

```console
$ refdes ls --keys
REQ-PWR-001  k7f3m2q9x4a  requirement  The 3V3 rail shall supply 1.2 A continuous.
DEC-PWR-002  t2m9w3x1r7s  decision     Run the rail from the buck, not the LDO.
```

It is the cheap way to get the key half of a composite `ID@key` pin when a
merge needs one by hand (a bare id anchors on the tip and collides) — see
[links](links.md#structured-link-targets-composite-form-and-automatic-refresh).
An item whose key has not been minted (a `--no-write` load of a cold
project) pads the column blank, the same way an item with no workspace pads
the workspace column; a project where *no* row has a key gets no column at
all, and the plain listing never pays for the flag — without it the bytes
are the ones people and scripts already parse.

The workspace column is the same arrangement, one level up: `workspaces:` is
opt-in, and with no registry no item has a workspace at all
(`workspaces.resolve()` is a no-op without one), so the column would be a
column of blanks. Where it does appear it sits *before* the board column,
mirroring the relationship between the two — a workspace groups boards.

```console
$ refdes ls            # a project that declares workspaces:, some rows
BND-A-001     bound        product-b  board-b  Product A input current.
BND-CAN-001   bound                            CAN bitrate.
REQ-PLAT-001  requirement  platform            The platform shall run from 9 V to 36 V.
```

An item in **no** workspace — here `BND-CAN-001`, sitting directly in
`items/`, outside every workspace folder — leaves that column blank rather than
naming its absence, exactly as an item with no board leaves the board column
blank, and that is also what `--workspace` does with it: every real name
excludes it, and there is no name to type for "no workspace" (`--workspace ''`
is refused — blank is not a name, and the command that takes it errors with
`--workspace '' is not a workspace declared …` and exit 1 rather than silently
listing everything). If a filter narrows the listing to rows that all have no
workspace, the column is dropped for the same reason the board column is.

Every filter here combines as a plain AND, and `--workspace` is no exception —
boards and workspaces are independent groupings (one level apart, per
[workspaces](workspaces.md)), so `--workspace product-a --board board-a` is a
meaningful narrowing rather than a contradiction. On a project with no
`workspaces:` registry no item has a workspace, so `--workspace <name>` is
"no items match" — and, like `--board`, an unknown name is answered that way
rather than with `check`'s registry error.

Free text matches `tags:` as well as the title — deliberately, since the
real recall pattern is usually "I remember it was something about a current
limit," not the exact wording or the id. `tags:` is `on_change: ignore`, so
retagging never invalidates anything downstream; that asymmetry is what
makes it the right place to invest in findability, and what makes searching
it (not just the title) worth having. `--tag` narrows to tag-only matching,
for when that's specifically what's meant.

The id is in the same haystack: `refdes ls REQ-SYS-001` finds that item, and
so does a partial or lowercased id (`refdes ls req-sys-0`). Substring and
case rules are identical to the title and tag matching — there is no
exact-id-only mode. The query someone types immediately after `refdes id`
prints a fresh id is that id, and before this `ls` answered it with
"no items match".

So is `former_ids:`, under the same substring and case rules, because a
retired id is exactly as real as a live one to whoever still has it — a
schematic, a review note, a commit message. The row leads with the current id
and names the retired one, so the listing says where the old id went instead
of leaving it to be inferred:

```bash
refdes ls REQ-PWR-001
NEED-PWR-001  need  The 3V3 rail shall supply 1.2 A continuous. (formerly REQ-PWR-001)
```

The marker appears only where the query actually met one of the item's former
ids, so `refdes ls` and `refdes ls NEED-PWR-001` print the same rows they
always did. See [renumbering](ids.md#looking-an-item-up-by-a-retired-id).

If a retired id has been reused by a different live item, the live item wins
it — it is the item that id names today — so it is the row `ls` prints, and
the item still recording the old one is named in a note under the table. That
combination is a build error (`refdes check` says so: `former_ids:` may only
name retired ids), so the note points at the command that reports it rather
than pretending both rows are fine.

**`lint_own_tags: true`** in `refdes-project.yaml` (default off) warns on an
item whose `tags:` are entirely inherited from its file's `defaults:` — as
hard to find later as having none, since a file-level tag set is identical
across every item in the file and just re-encodes which file it's already
in — and, on the same switch, on an item with no `tags:` at all. Off by
default: `tags:` is optional, and plenty of projects won't want the noise. Worth turning on once `refdes ls --tag`/free-text search is
actually part of how the project finds things — flagging under-tagged items
is only useful once something can act on the flag.

---

## `refdes thread <ref>`

The thread view of [living-notes.md §6](design/living-notes.md) as a command:
the tip, what the history store captured, the authors' own tasks with their
age, and the self-closing derived block. The answer is
`refdes.threads.threads_projection` — the same projection the index payload
carries under `threads` — rendered for one thread; the command computes no
fold of its own, so it cannot disagree with `refdes index`. Any entry on the
thread names it: `LOG-001`, `LOG-002`, a continuation's surrogate key (the
writable load mints continuations their display ids, so the id spelling is
the normal one; the key keeps resolving — see [IDs](ids.md#continuations-are-allocated-by-the-load))
— they all resolve to the same thread.

```console
$ refdes thread LOG-003
Thread: LOG-001  (forked: tips LOG-002, LOG-003)
Snapshot Captured: LOG-001 (followed by later entry)

Tip: LOG-002  2026-09-02  Thermal modelling accepted.
Verdict: accepted (LOG-002, 2026-09-02), 1 open task remaining below
Tasks at LOG-002:
  1. [ ] T-thermal-model  Model worst-case copper temperature.  (open since LOG-001, 2026-08-30)
  2. [x] T-input-range  Check the 36 V input case.

Tip: LOG-003  2026-09-03  Decoupling fork.
Tasks at LOG-003:
  1. [ ] T-decoupling  Recheck decoupling near U14.  (open since LOG-003, 2026-09-03)

Derived (auto clears when fixed):
  Coverage:
    REQ-001  unverified
  Citations:
    LOG-002  unpinned
```

The structure is the design (§5's binding rules), not styling: the authored
tasks and the derived rows are **two separate blocks with separate
numbering** — derived rows carry no number and no checkbox, they exist only
while their gap does, and nothing here is ever written back into `tasks:`.
Inside the derived block each kind with rows gets a small heading
(`Coverage:`, `Blocked:`, `Failing checks:`, `Citations:` — in that one
shared order; the `Verdicts:` and `Forks:` kinds exist only in `refdes
work`'s whole-project block and can never head a per-thread block), and
its rows print without a kind column because the heading names them; a
kind with no rows prints nothing, and a block with no rows at all prints
`(none)`.
Every open task prints **the entry that declared it and that entry's date**;
a folded verdict prints **with** its tip's open tasks (the `1 open task
remaining below` line above is a verdict never alone), and a fork prints one
labelled block per tip — every tip, even one whose list is settled (unlike
`refdes work`, `thread` is the thread's view, not a worklist) — and never a
single current status.
A fold that *refused*
(two entries at the same distance declaring different statuses) prints
`Verdict: conflicting …` rather than pretending nothing concluded; a task fold
that refused prints `task reconciliation required`.

| Flag | Meaning |
| --- | --- |
| `--json` | Print the thread's projection entry as JSON — the object `index` carries in its `threads` array (plus a `diagnostics` entry, shaped like the index payload's, when the history store refused to be read and the capture lines are therefore not shown), with one addition at this door: each entry of `entries` is an `{"entry": label, "key": …}` object carrying that entry's surrogate key (`null` when it has none), exactly as `index` reports it as `items[].key` — the key half of a composite `ID@key` pin, readable from the thread itself. The shared projection the index payload carries keeps its plain string labels |
| `--keys` | Print the header line's labels in composite `ID@key` form — the whole thread's merge pins on one line (`Thread: LOG-001@k7f3m2q9x4a -> LOG-002@t2m9w3x1r7s  (one tip)`). An entry with no minted key prints plain, as does an id-less entry whose label already *is* its key. Text view only — under `--json` every entry carries its `key` regardless, so the flag changes nothing there |
| `--as-of DATE` | Print open-task ages as a relative span measured against DATE. Without it the output prints the absolute declaring date and no span, so the bytes never depend on the wall clock. A task declared *after* DATE prints `declared after --as-of` in place of a span. Not combinable with `--json` (exit 2): the projection is clock-free by design. A DATE that does not parse is an argument error, **exit 2** |

```console
$ refdes thread LOG-002 --as-of 2026-09-12
Thread: LOG-001 -> LOG-002  (one tip)
Snapshot Captured: LOG-001 (followed by later entry)

Tip: LOG-002  2026-09-02  Thermal modelling accepted.
Verdict: accepted (LOG-002, 2026-09-02), 1 open task remaining below
Tasks at tip:
  1. [ ] T-thermal-model  Model worst-case copper temperature.  (open since LOG-001, 2026-08-30 -- 13 days)
  2. [x] T-input-range  Check the 36 V input case.

Derived (auto clears when fixed):
  Coverage:
    REQ-001  unverified
  Citations:
    LOG-002  unpinned
```

The capture line prints what the store actually holds, in plain words: a
followed edge — and its corrected form, "(followed by later entry,
correcting an earlier link)" — deliberately carries no timestamp (§2 — a
wall-clock stamp would give one fact different bytes in two checkouts), so
its line says why the snapshot exists and nothing about time; an explicit
`refdes history capture` event does carry one, and its line —
"(captured by hand, <that time>)" — prints it inside the parentheses.

A ref that is not an item, or an item on no thread (no `follows:` edge either
way), is an error with **exit 2**:

```console
$ refdes thread LOG-999
error: no item 'LOG-999' in this project (looked up by display id, then surrogate key)
```

An items file that fails to parse is reported on stderr, the thread's own
answer still prints on stdout, and the command **exits 1** (like `ls`). Like
`ls`, the command itself writes nothing beyond the load's own key
minting/expansions — which, like `index` (and unlike `ls`), it announces on
**stderr**, so the thread's answer is the only thing on stdout even on a
never-opened project. Its build never writes a seal.

---

## `refdes navis ls` / `all` / `show` / `archive` / `restore`

The face of [Navis — flying notes](markdown.md#navis-markers): one
hand-authored `<!--navi: text-->` comment in an item body is scanned into
one project-wide list, and this command reads that list and moves a Navi
between its two states. The rows are the same `navis.projection` the
`index` payload carries under its top-level `navis` key (active first,
ordered by file then line; the archived rows appended after, each
labelled) — the CLI renders one projection and computes no second answer
of its own, the `thread` precedent. For the user-facing tour (selectors,
archive/restore states, the site panel, the serve API), see the
[Navis guide](navis.md).

```console
$ refdes navis ls
navis: minted key 39k8cw (39k8cwx1g6k) into NOTE-001 (items/note-a.md)
navis: minted key 0nmwt7 (0nmwt7tacwr) into NOTE-002 (items/note-b.md)
(minted 2 key(s) and minted 2 navi key(s) while loading)
2 Navis:
  1. 39k8cw Model worst-case copper temperature.  NOTE-001 (items/note-a.md:8)
  2. 0nmwt7 Recheck decoupling near U14.  NOTE-002 (items/note-b.md:7)

$ refdes navis archive 1
navis archive: archived Navi 39k8cw (39k8cwx1g6k): 'Model worst-case copper temperature.'  NOTE-001 (items/note-a.md:8)

$ refdes navis ls
1 Navis:
  1. 0nmwt7 Recheck decoupling near U14.  NOTE-002 (items/note-b.md:7)

$ refdes navis all
1 Navis (active), 1 archived:
  1. 0nmwt7 Recheck decoupling near U14.  NOTE-002 (items/note-b.md:7)
  2. 39k8cw Model worst-case copper temperature.  NOTE-001 (items/note-a.md:8) [archived]

$ refdes navis show 39k8cw
Navi: Model worst-case copper temperature.
  key: 39k8cwx1g6k
  source: NOTE-001 (items/note-a.md:8)
  archived: yes -- restore with `refdes navis restore`
  archived: snapshot: Model worst-case copper temperature.  (at 2026-10-30T22:38:51Z)

$ refdes navis restore 39k8cw
navis restore: restored Navi 39k8cw (39k8cwx1g6k) -- the marker at items/note-a.md:8 is active again, showing its current text
```

A writable run mints a key into every keyless marker as part of its load —
the same posture as item-key minting — writes it into the marker in the
author's file (`<!--navi:39k8cwx1g6k text-->`), and announces each mint on
**stderr**; `--no-write` keeps markers keyless. Every verb resolves a
selector the same way: the full key (matched first, so an all-digit key is
a selector, not an ordinal), a 6-to-10-character key **prefix** (a unique
match selects; an ambiguous one names its candidates and exits 2), or the
ordinal in the `all` listing (active first). `ls` lists the active Navis
with those same numbers; an ordinal addresses the list as it is *now*, so
`archive`ing row 1 renumbers — the key is the stable name.

| Verb | Meaning |
| --- | --- |
| `ls` | The active Navis — markers with no archive record — as `N. key6 text  DISPLAY-ID (file:line)` (no key column under `--no-write`). Malformed markers print as warnings on stderr with their `file:line` — the listing never hides the reason a marker it does not list is missing |
| `all` | The Show-all: the active rows, then the archived rows labelled `[archived]`; with none archived, an explicit `archived: none` line |
| `show <selector>` | One Navi in full: text, key, source — plus, when it is archived, the record's snapshot (and a `marker text has changed since archived` note when the marker's live text differs from it: the snapshot is the archive, the live text is what a restore shows). A keyless marker's key line says so |
| `archive <selector>` | Writes the Navi's gzip record under `.refdes/navis/<navi-key>.yaml.gz` (format, keys, the source and text snapshot, `archived_at`) and the pointer stops linking: the Navi leaves the active list. The marker stays in the body — **no item byte, hash, seal, or history content changes**. Archiving an archived Navi says so and writes nothing |
| `restore <selector>` | Removes the record: the marker, if the scan still finds it, is active again showing its **current** text. A Navi that is not archived is exit 2 (nothing to restore); an archived Navi whose marker was hand-deleted is `navis.archived_orphan` and **exit 1** — restore refuses, because writing a marker back would edit a body (hand-restore the marker and the pair re-links by key) |

The two write verbs write **only** under `.refdes/navis/` (the design's
hard invariant): `--no-write` refuses them outright
(`--no-write: archive writes the .refdes/navis/ archive store; …`, exit
2), and both refuse while an editor transaction is in flight
(`.refdes/editor-transaction/`, exit 2). Each store write takes the
project's own write lock and lands atomically (temp file + rename), so a
concurrent archiver sees one whole record or none, and an interrupted
write leaves the previous state intact.

A project with no Navis is a clean **exit 0** (`ls` and `all` print
`no Navis: …`); a selector that names nothing is a naming error, **exit
2**. An items file that fails to parse is reported on stderr and the
command exits 1 (like `ls`). The read verbs write nothing of their own:
like `thread`, the load's own key minting/expansions are announced on
**stderr**, and the build runs with no seal write.

Keys are minted by the writable load: the mint writes at the marker's exact
source position and never rewrites a declared key. In a markdown body it
writes at the marker's line; in a YAML list file it can mint in a `body:`
scalar whose bytes it can point at exactly — a literal block (`body: |`, with
any chomping or indentation indicator) or a single-line quoted scalar
(`body: "..."` / `body: '...'`). Legacy body fields a standard renames to
`body:` (`text:` on a requirement or bound, `method:` on a test) also mint.
Mint refuses, with a warning and bytes untouched, folded (`>`) scalars, plain
scalars, multi-line quoted scalars, flow style, a `body:` supplied by a merge
key (`<<:`) or the file's `defaults:`, and a body scalar shared by an alias;
a marker in any of these refused shapes stays keyless and lists keyless. A
declared key that fails key validation is reported on stderr as corrupt
input, never repaired. A keyless marker cannot be archived because the record
is named by its key; the refusal points to the next writable command and the
mint warnings. A marker in a refused `body:` shape is the one mint refuses;
literal-block and single-line-quoted markers do mint. A record the tool
cannot read (not gzip, not YAML, a foreign `archive_format`, or a key that is
not its own file's name) produces a `navis.archive_corrupt` warning naming
the file; it is skipped, not deleted, and the rest of the store loads.

---

## `refdes work`

The project-wide worklist of
[living-notes.md §5](design/living-notes.md) as a command: every thread tip's
**open** authored tasks, then one labelled block of every derived gap that can
be computed offline. It is the whole-project sibling of `refdes thread` and
reads the same `threads_projection` — the authored-task, tip, verdict, and fork
data is the exact answer the index payload carries and `refdes thread` renders;
the derived block is `refdes.threads.project_derived`, the same per-item rows
the per-thread derived block reads, computed once over the whole project. The
command computes no fold, coverage stage, or check of its own, and it never
touches the network. Labels are the entries' display ids — a continuation
carries one (the writable load mints it; see
[IDs](ids.md#continuations-are-allocated-by-the-load)), so a row names every
entry by id.

```console
$ refdes work
Worklist:

Thread: LOG-001 -> LOG-002  (one tip)
Verdict: accepted (LOG-002, 2026-09-02), 1 open task remaining below
Tasks at tip:
  1. [ ] T-thermal-model  Model worst-case copper temperature.  (open since LOG-001, 2026-08-30)

Derived (auto clears when fixed):
  Coverage:
    REQ-001  unverified
  Citations:
    LOG-002  unpinned
```

The **two groups are structurally separate** (§5's binding rules, not styling):
the authored open tasks print first, numbered per tip with a checkbox and their
declaring age (`open since LOG-001, 2026-08-30`); the derived block prints
after, **unnumbered and with no checkbox** — a derived row has nothing to tick,
it exists exactly while its gap does and disappears when the gap closes, and
nothing here is ever written back into `tasks:`. A tip with nothing open
contributes no authored block, so the listing stays honest about what is
actually left to do. A **concluding** verdict (a status in the type's
`satisfying_statuses:`) with open tasks at its tip prints **with** those tasks
(the `1 open task remaining below` line above), never alone; a
**proposed/on-hold** verdict is not settled and prints as a `verdict` derived
row instead. A fold that **refused** (entries at the same distance declaring
different statuses) is a `verdict` derived row too — listed once per tip as
`conflicting`, so something needing reconciliation is never missing even when
its tip has no open task; when that tip does have open work, its
`Verdict: conflicting …` line prints there as well.

The derived block groups the offline kinds under small headings, one per
kind that has rows, in this one order (shared with `refdes thread`, and the
order §5's table lists):

| Row | Producer |
| --- | --- |
| `coverage` uncovered / unverified active requirements | `lifecycle._rule_uncovered_requirements` / `_rule_unverified_requirements` |
| `verdict` proposed / on-hold / conflicting thread verdicts | `threads_projection` branch verdict (the `chains.fold_field_at_tip` status fold) |
| `blocked` blocked-by cascades and stale blockers | `blocked.resolve` / `blocked.by_item` |
| `check` failing checks | `build.run_checks` (`item.checks`) |
| `citation` unpinned citations / missing kept copies | `citations.verify` (the `_rule_unpinned_citations` / `_rule_missing_kept_copies` states) |
| `fork` forked threads | `threads_projection` forked views (`chains.thread_tips`) |

**Remote citation drift is deliberately absent.** It is the one row in §5's
table that is networked — `citations.refresh`, reachable only under `refdes
check --refresh` — and `refdes work` never touches the network, so it reports
`unpinned` / `cache_missing` (offline facts) and not drift.

A fork names every tip in its header and prints the open tips each with
their own `Tasks at <tip>:` block, no single current status anywhere; the
fork itself is a derived row:

```console
$ refdes work
Worklist:

Thread: LOG-001  (forked: tips LOG-002, LOG-003)
Tasks at LOG-002:
  1. [ ] T-thermal-model  Model worst-case copper temperature.  (open since LOG-001, 2026-08-30)
Tasks at LOG-003:
  1. [ ] T-decoupling  Recheck decoupling near U14.  (open since LOG-003, 2026-09-03)

Derived (auto clears when fixed):
  Verdicts:
    LOG-002  proposed
  Forks:
    LOG-001  tips LOG-002, LOG-003
```

A fork tip whose own task list is settled prints **no** empty
`Tasks at <tip>:` block — a worklist lists open work — while the forked
header and the `fork` row above still name every tip, so nothing is lost;
`refdes thread`, being the thread's view rather than a worklist, still
prints every tip's block.

| Flag | Meaning |
| --- | --- |
| `--json` | Print the worklist projection as JSON — `{"threads": [...], "derived": [...]}`, the `threads` array being exactly what `index` carries under `threads` (the object gains a `diagnostics` entry, shaped like the index payload's, only when the history store refused to be read and the threads' capture data is therefore missing) |
| `--as-of DATE` | Print open-task ages as a relative span measured against DATE. Without it the output prints the absolute declaring date and no span, so the bytes never depend on the wall clock. A task declared *after* DATE prints `declared after --as-of` in place of a span. Not combinable with `--json` (exit 2): the projection is clock-free by design. A DATE that does not parse is an argument error, **exit 2** |

```console
$ refdes work --as-of 2026-09-12
Worklist:

Thread: LOG-001 -> LOG-002  (one tip)
Verdict: accepted (LOG-002, 2026-09-02), 1 open task remaining below
Tasks at tip:
  1. [ ] T-thermal-model  Model worst-case copper temperature.  (open since LOG-001, 2026-08-30 -- 13 days)

Derived (auto clears when fixed):
  Coverage:
    REQ-001  unverified
  Citations:
    LOG-002  unpinned
```

`refdes work` is a **read/list command, not a gate** (the release gate is a
later phase), so a non-empty worklist — every gap in the project — still exits
**0**; a file that failed to parse is reported on stderr with the rest of the
listing intact and exits **1** (like `ls`/`thread`). Like `thread` (and unlike
`ls`), the load's own key-minting/expansion notice is announced on **stderr**
even in text mode, so the worklist is the only thing on stdout and `--json`
parses even on a never-opened project. The command itself writes nothing
beyond that load — on a project opened for the first time, the load mints keys
and expands references in `items/`, captures each thread's first `follows:`
edge under `.refdes/history/`, and regenerates `.refdes/schema.json` — and its
build never writes a seal.

---

## `refdes id`

Allocate IDs for items that have none, writing them into the source files.
Also expands a quoted bare number (`id: "042"`) into a full id against its
prefix, freezing the author's own chosen number rather than picking the next
free one — see [choosing your own number](ids.md#choosing-your-own-number).
The expansion replaces the hint line wherever in the item's front matter or
list entry it sits, so the file never ends up holding two `id:` keys.

| Option | Effect |
|---|---|
| `--dry-run` | Show what would be allocated and write nothing at all — no `id:` write-back, and no incidental load-time write either, so every source file is left byte-identical. |

```bash
refdes id --dry-run
refdes --no-write id --dry-run
refdes id
```

A `--dry-run` is a write promise for the whole run, not just for the
allocation it reports: loading the project mints missing surrogate `key:`
fields and expands bare link references into `DISPLAY-ID@key` composites
(surrogate [keys](design/keys.md)), so a dry run that only suppressed its own
`id:` write-back would still have edited the item files on the way in. It does
not — put the global `--no-write` first only when you want the run refused or
re-reported in `--no-write` terms as well.

```
allocated REQ-PWR-005  (items/requirements/power.yaml:36) The unit shall tolerate a reversed input without damage.
allocated 1 id(s)
```

Exits non-zero and prints the reason if a bare-numeric hint collides with an
id already used or burned — nothing is written for that item, but every
other pending item in the same run still allocates normally.

An item in a file that failed to parse is not pending either, so when there
are load errors `id` prints them and exits 1 instead of reporting "no items
are missing an id" about files it never read.

Continuations — entries declaring `follows:` with no `id:` — are not pending
and `refdes id` does not allocate them by name: the next writable command's
load mints them (see [IDs](ids.md#continuations-are-allocated-by-the-load)).
A `refdes id --dry-run` on a project that has them prints the mint first —
one `would mint LOG-002  (items/log.yaml:5) …` line per entry, closed by
`would mint 2 continuation id(s)` — and the allocation lines number above
those ids, the way a writable run numbers them.

Updates `.refdes/ids.yaml`. See [IDs](ids.md).

---

## `refdes fetch`

The command dedicated to fetching and pinning citations — the editor's
accept can write the same lockfile records too — and it touches the network
only for remote (`http`/`https`) citations. Fetches every path a `citations:`
field declares, records its sha256 and fetch time in the
`.refdes/citations.yaml` lockfile, and keeps the bytes in `.refdes/copies/`
for any remote citation that declares `keep_copy: true`. A local path is read
from disk instead, so pinning one works with the network down. `build` and `check` never do this themselves
— see [citing a datasheet](markdown.md#citing-a-datasheet).

| Option | Effect |
|---|---|
| `--item ID` | Fetch only this item's citations |
| `--path PATH` | Fetch only this cited path (url or project-relative file) |
| `--update` | Re-fetch even if already pinned |

**Size and timeouts.** A datasheet is allowed to be enormous, so there is no
size cap here: nothing refuses a download for being large, and a fetch over
**100 MB** prints one `WARNING` line naming the citation, the size it turned out
to be, and where the bytes went (the kept copy's `.refdes/copies/<sha256><ext>`
path, or that no copy was kept). The pin still lands, the summary still says
`0 failed`, and the exit code is the one a small fetch would have produced.

```
WARNING  https://example.com/ds.pdf: fetched 120000000 bytes (114.4 MB), over the 100.0 MB a fetch is warned at -- pinned anyway, kept at .refdes/copies/9f2c1a4b8e0d5f6a.pdf
```

That size is measured on the bytes actually received, never on the
`Content-Length` header, because the received length is the length of the *pin* —
what was hashed, what `bytes:` records, and what a kept copy was written from. A
header is not that number: a chunked response carries no `Content-Length` at
all, and a server chooses that freely, so a header-driven warning would go
silent for exactly the streaming transfer a large datasheet tends to be. The
other consequence is worth stating plainly: there is no pre-download cap either,
so a large body is read into memory before the warning appears. The point is
that you are told, not that your disk is protected. There is also no
content-type check: what a citation's bytes *are* is your decision, since a
citation may legitimately point at something that is not a PDF.

Each request has a 30-second socket timeout (`fetch_bytes`'s default), which
bounds each blocking operation — the connection attempt, and each read — rather
than the transfer as a whole, so a very slow transfer can take longer than 30
seconds in total. This is a `refdes fetch` behaviour: `refdes check --refresh`
downloads too, but it pins nothing and keeps no copy, so it has no size warning
to give.

A citation's `section:` is resolved here and nowhere else: the PDF's own
outline is read once, at fetch time, and the page it points at is recorded in
the lockfile. This is the only part of refdes that reads a PDF, and it needs
the optional extra — `pip install refdes[pdf]`.

An authored `page:` is checked here too, because this is where the bytes are:
the document's page count is recorded in the lockfile (`page_count:`, or
`page_count_error:` when the pages could not be counted) beside
`page_count_sha256:`, the pinned digest those pages were counted from, and every
cited `page:` for the path is compared against it, so a re-pin that shortened the
document cannot carry a page that stopped existing into the next build. A page
that is not in the document is a `WARNING` line here and a warning at every later
`check`/`build` — the pin still lands, and the pin is not what is wrong.

A local file cited by a calc [`source("path", "key")`](math.md#reading-a-value-from-a-source-file)
line also has each used key extracted and pinned under its lockfile record
(`values:`), atomically with the file hash: if any key cannot be read, the old
record is left exactly as it was. Without `--update`, missing keys are
extracted only while the file still matches its pin; a changed file is skipped
(its locked values are kept) or, when a key was never extracted, refused --
`--update` accepts the change and prints each moved value as `old -> new`.
A key of the record that no `source()` span references any more is removed by
both halves, and each removal is named on its own line --
`source: dropped datasheet.csv: Q (no source() span references it any more)`
-- on a run that still exits 0.

```bash
refdes fetch
refdes fetch --item CMP-PWR-001
refdes fetch --path https://www.ti.com/lit/ds/symlink/tps62913.pdf --update
```

```
fetched  https://www.ti.com/lit/ds/symlink/tps62913.pdf  sha256=a1b2c3d4e5f6...  hash-only
         section 'Application and Implementation' -> page 14
1 citation(s) processed, 0 failed
```

Already-pinned paths are skipped (reported as `skipped`) unless `--update` is
given, so a routine re-run does not re-download anything — but a `section:`
added since the last run is still resolved then, from the bytes already on
disk, and only if those bytes are still the pinned ones: a local file that has
moved since it was pinned is not resolved against, and says to run `--update`
instead. A page count is refreshed the same way: if a cited path's recorded
count/error is missing or cannot be trusted as belonging to the pinned digest,
plain fetch recounts from the local file or kept copy and writes the matching
`page_count_sha256:`. Resolution covers every section any item in the project
cites for the path being pinned, not just the ones inside `--item`/`--path`
scope — a page number is a fact about the bytes being pinned, so re-pinning a
file under one item cannot leave another item's section pointing at the bytes it
replaced.
The kept column describes the bytes on disk now, not only what the lockfile
claims: any row whose record keeps a copy — `skipped` or freshly `fetched` —
reads `no copy` instead of `kept` when those bytes are not on disk, the same
fact `refdes audit`'s pin column reports for that path. A `skipped` row is the
usual way to see it: a skip downloads nothing and puts nothing back, so a
deleted blob stays missing — while a real fetch rewrites the copy it lands.
Updates `.refdes/citations.yaml`, and `.refdes/copies/` for any citation that
opted into keeping a local copy.

A `section:` that cannot be resolved is reported as its own `FAILED` line and
makes the exit code nonzero, even though the pin itself succeeded — see
[citing a section by name](markdown.md#citing-a-section-by-name) for the six
things that can go wrong and what each one says.

An `--item`/`--path` that names nothing is not a failed fetch: nothing is
requested, nothing is pinned, and the refusal is a single line rather than a
`FAILED` entry. It exits `1`.

```bash
refdes fetch --item NOPE-1
error: no item 'NOPE-1' in this project
```

The three refusals are `--item` naming no item in the project, `--item` naming
an item that declares no `citations:` field, and `--path` no citation in the
project cites. `refdes history capture` answers the same-looking mistake with
exit `2` instead; the table under exit codes at the top of this file lists which
commands do which, because a script that branches on the difference cannot
derive it from `1`/`2` alone.

A fourth refusal is a `.refdes/citations.yaml` that cannot be read as a
lockfile — unresolved merge markers, invalid YAML, a `citations:` that is not a
mapping, a key that appears twice, a record that is not a pin record, a `sha256`
that is not a 64-character hex digest, a `page_count:` that is not a number, a
`page_count:` that is negative, a `page_count_sha256:` that is not a
64-character hex digest, or a record carrying
both `page_count:` and `page_count_error:` (they are opposites:
a count, and the reason there is none). The file is committed and
hand-mergeable, so the realistic way to get one is two branches both running
`refdes fetch` and the merge being resolved badly. `refdes fetch` refuses and
**leaves the file byte-identical**: it writes this file whole, from the records
it fetched, so a lockfile it could not read is one it must not overwrite — every
pin it cannot see would be replaced by a fresh one, with nothing left in the tree
to say so. The refusal names the file, the line where the shape gives one, and
the way out; it exits `1`, the code this command's other refusals use.

Every field `refdes fetch` writes is accepted, and only fields it writes are
checked: `page_count:` may be `0`, because that is what a document pypdf opens
and finds no pages in is recorded as, and a record carrying neither
`page_count:` nor `page_count_error:` is sound — it claims nothing about its
pages, and `refdes fetch` establishes the count, even in its plain form (which
re-pins nothing) for a record whose bytes are on this machine: a local file or
a kept copy. A negative `page_count:` is the one range refusal, because
`fetch`'s count is `len(reader.pages)` — never negative — so a negative is a
line the tool never wrote, and reading it as a count warned of `-3 page(s)` on
one command while the next command read it as no count and said nothing.
A remote pin kept hash-only has no bytes here to count, so only
`--update` establishes its count, and until then `check` reports the
citation's page numbers as not checked. A count or error that is present is also
sound in shape when `page_count_sha256:` is a valid digest or absent; the digest
does not have to match `sha256:` for the lockfile to parse, because an old record
may predate that provenance. What a missing or mismatched `page_count_sha256:`
means is that `check` does not trust the recorded count as checked against these
bytes — plain `fetch` repairs it offline where the bytes are available, while a
remote hash-only record reports it and waits for `--update`.

Every other command reports the same problem as an ordinary project error.
`check` and `build` exit `1` for it like any other error (`build --keep-going`
keeps its documented "Exit 0 even when there are errors", and still prints the
error); `revision` and `release` exit `1`; `audit` prints it on stderr and
exits `1`, because the report's own "Citations:" section cannot be produced
without the file and a silently missing section is what an audit exists to
prevent; `index` keeps its documented exit `0` and carries the message in the
JSON's `diagnostics` array, which is where the VS Code extension reads it. See
[troubleshooting](troubleshooting.md#citations).

---

## `refdes audit`

Report everything that has been made less visible: fields excluded from
invalidation, item-level overrides and their stated reasons, resealed log entries,
orphaned ledger allocations, what's changed since the last [revision and
release](lifecycle.md), baseline keys no current item declares, [board](multi-board.md)
and [workspace](workspaces.md) moves, [blocked_by
chains](links.md#blocked-by-and-the-cascade-report), imported projects,
[citations](markdown.md#citing-a-datasheet), [parts](parts.md), and
[former ids](ids.md#renumbering-former-ids).

```bash
refdes audit
```

An items file that fails to parse is printed to stderr and `audit` exits 1 — an
audit that quietly omits a whole file is exactly the invisible suppression this
command exists to catch. The report itself is unchanged.

The same rule covers any diagnostic with no item id — one about a project-wide
file rather than an item, which no section of the report can speak for. An
unreadable [`.refdes/citations.yaml`](troubleshooting.md#citations) is the case
that reaches it today: this report's sections speak by omission, so with the
lockfile unreadable the "Citations:" section below cannot be produced at all, and
printing nothing for it would be the silent omission this paragraph exists to
prevent. `audit` prints the error to stderr and exits 1; item-level errors are
left to `refdes check`, which reports those.

```
Schema fields not tracked as 'invalidate':
  bound
    last_reviewed    ignore
    owner            timeline

Item-level overrides:
  REQ-PWR-004    owner -> ignore  — Owner rotates weekly during bring-up.

Append-only entries edited after sealing:
  (none)

Entries edited after captured:
  (none)

Accepted append-only reseals (durable history):
  (none)

Ledger entries with no live item and no former_ids: explaining them:
  (none)

Baselines:
  most recent stamp:   rev-c (revision, 2026-08-10T09:12:00Z)
  most recent release: rev-b (2026-07-02T16:40:00Z)

Since last revision (rev-c, 2026-08-10T09:12:00Z):
  changed   3   LOG-PWR-002, CMP-PWR-001, REQ-PWR-003
  added     1   TST-PWR-004
  removed   0
  relabelled 1
    REQ-PWR-009 -> REQ-PWR-012   (k7f3m2q9x4a)
  (12 unchanged)

Since last release (rev-b, 2026-07-02T16:40:00Z):
  changed   9   CMP-PWR-001, LOG-PWR-001, LOG-PWR-002, REQ-PWR-002, ...
  added     4   TST-PWR-003, TST-PWR-004, LOG-PWR-003, CMP-PWR-005
  removed   0
  relabelled 2
    REQ-PWR-009 -> REQ-PWR-012   (k7f3m2q9x4a)
    BND-THM-001 -> BND-THM-004   (m9n2b5v8c1w)
  (7 unchanged)

Older baseline keys no current item declares:
  (none)

Board moves since the manifest was last written:
  (none)

Workspace moves since the manifest was last written:
  (none)

Blocked chains:
  LOG-PWR-005 <- LOG-PWR-001 (on_hold, root)

Imported projects (read-only):
  platform       1 items pinned to 2026.3  <- ../platform/_site/items.json

Citations:
  https://www.ti.com/lit/ds/symlink/tps62913.pdf
    unpinned        no pin     cited by CMP-PWR-001

Parts:
  TPS62913       used by CMP-PWR-001 (component) — board: power

Former IDs:
  CAN_00         -> REQ-CAN-001

16 items audited (15 local)
```

The "Board moves" section only appears for a project that has declared a
`boards:` registry, and "Workspace moves" only for one that has declared
`workspaces:`. "Baselines" always appears — a project that has never run
`refdes revision`/`refdes release` (still in **draft**) shows `(none stamped
yet -- project is in draft)` there instead, and each "Since last..." section
shows `(no revision/release stamped yet)`. A project that has stamped a
revision but no release still gets the section, with `most recent release:
(none stamped yet)` under the stamp line.

"Older baseline keys no current item declares:" is printed unconditionally, so
it shows `(none)` on a project that has never stamped a baseline at all.

**`relabelled`** — items that have the same surrogate key but a new display ID.
This happens when an item is renamed (its `id:` changed) after a baseline was
stamped: the key is the immutable identity, so the baseline diff recognises it
as the same item and reports it as `relabelled` rather than `removed` + `added`.
Each one is listed on its own line under the count, with the surrogate key in
parentheses.

**`uncomparable`** — baseline entries in an older hash format whose stored hash
no longer checks out under that format's own definition (see
[hash format versioning](lifecycle.md#hash-format-versioning)). refdes cannot
tell whether the content moved or only the hash definition did, so these are
listed on their own `uncomparable N` line instead of under `changed`, and are
not counted as unchanged either. The line only appears when the count is
nonzero. What to do: review the item's content, then stamp a new baseline once
it has been reviewed. `refdes revision`/`refdes release` name the same entries
when re-stamping an existing name conflicts.

The "Citations" section only
appears for a project that declares a `citations`-typed field somewhere and
has at least one item using it; "Parts" only for one that has at least one
`part_number`, from either source — see [parts](parts.md). Each part gets
its own `— board(s):` line and, for a project with a `workspaces:`
registry, a `— workspace(s):` line the same way — a flat-layout project
never populates an item's workspace in the first place, so that line simply
never appears there rather than showing up empty.

Each citation line is `<state>  <pin>  cited by <items>`. **`state`** is what
verification found — `ok`, `unpinned`, `cache_missing`, `hash_mismatch` or
`missing` (see [citing a datasheet](markdown.md#citing-a-datasheet) for what
each costs). On a `hash-only` row, `ok` means the pin is recorded and there are
no bytes here that could contradict it: a wrong sha256 for one is found by
`refdes check --refresh` and by nothing offline. **`pin`** says how that path is
pinned *and* whether its bytes are here now: `no pin` (never fetched, so
nothing is pinned), `hash-only` (pinned by `sha256`, no local copy — the
default, since datasheets are generally copyrighted), `kept` (pinned, with the
bytes kept at `.refdes/copies/<sha256><ext>`) or `no copy` (the lockfile says
`kept_copy: true`, but the kept bytes are gone from `.refdes/copies/` — the
same fact the state column reports as `cache_missing`; re-run
`refdes fetch --path <path> --update` to put them back: without `--update` an
already-pinned path is skipped and no bytes are downloaded). The two columns are
independent facts about the same pin, so they never contradict each other: an
unpinned citation has no hash to be `hash-only` about and says `no pin`, and a
citation whose kept copy is gone says `no copy` rather than claiming `kept`.

A `hash_mismatch` row reads `kept`: the blob is there, and the state column is
what says its bytes are wrong.

A row whose document's pages could not be counted, or whose recorded count/error
is not trusted as belonging to the pinned bytes, **and which cites a `page:` of
that document**, reads `pages unchecked` instead of `ok`, with the reason the
lockfile supplies on the line below it. The pin is fine — a
cited `page:` simply has nothing trustworthy to be compared against, and an `ok`
that meant "recorded" was read as "checked". The three reasons name their own
repair: a failed or untrusted count is replaced by
`refdes fetch --update --path <path>`, a PDF with no count on record yet is
counted by a plain `refdes fetch --path <path>`, and a document that is not a
PDF has no page count for any command to record — its cited `page:` is checked
by nothing, and the row says so. `refdes check` warns about the same facts
among the same citations — a citation citing no page has no unchecked page
number, even when the lockfile still records a failed count for the path from
before the `page:` was deleted — with one silence, for the one state its own
next fetch repairs: a PDF whose bytes are on this machine with no count on
record yet, which is counted by the plain fetch the audit row names. The two
states no fetch can fill — the remote pin kept hash-only, and the document
that is not a PDF — are warned about, in `check`'s own words.
`page_count:`, `page_count_error:` and `page_count_sha256:` in
`.refdes/citations.yaml` are where both read it.

An import declared with a `version:` reads `pinned to 2026.3`; one declared
without one reads `unpinned`, and its items still count toward the
`N items audited (M local)` trailer even though only `M` are local.

---

## `refdes recover`

Restore the project after an interrupted editor save. Every save through
`refdes serve`'s editor journals the exact bytes it is about to replace in
`.refdes/editor-transaction/` before touching the file, and clears the
journal once the save has landed. A process killed between those two points
leaves the journal behind, and the project may be half-applied: some
journaled replacements landed, some did not.

While the journal is present, every project-loading command — `check`,
`build`, `index`, `ls`, `id`, `fetch`, `audit`, `schema`, `rename`, …, and
`refdes serve` itself (it refuses to open its editor over a half-applied
project) — writes to stderr

```
editor transaction 20261026T120000Z-a1b2c3d4e5f60718 is pending: the project may be half-applied. Run 'refdes recover' to restore it before running any other command.
```

and exits `2` without loading or writing anything. `init` and `recover`
are the exceptions: `init` creates a project rather than loading one, and
`recover` is the command that clears the journal.

`refdes recover` restores every journaled file to the bytes the save
recorded for it before it touched anything — deleting files the save
created, restoring files it rewrote — verifying each replacement it rolls
back against the sha256 the manifest recorded (a live file that matches
neither the recorded original nor the recorded replacement is the
corruption the hash check exists for), and then clears the journal:

```
recovered editor transaction 20261026T120000Z-a1b2c3d4e5f60718
  restored items/reqs.yaml
the journal is cleared; the project can be loaded again
```

A project with no journal exits `0` and writes nothing ("nothing to
recover"). `--no-write` with a journal pending exits `2` (there is no
read-only recovery). A journal whose manifest is corrupt is refused with
exit `2` and kept exactly as found, and so is a journal whose live file
matches neither recorded hash, or has gone missing from disk: recover
changes nothing when the live state is one the transaction does not
describe. A journal directory with no manifest at all recorded no
transaction — the journal is published in one unit with its manifest, and
`recover` removes the directory with exit `0` ("removed the journal
directory left by a save that died before it recorded anything").

Journal scope is the item files. The two `.refdes/` control files a save
can also write — `.refdes/citations.yaml` (an accept's pin) and
`.refdes/ids.yaml` (a create's reservation) — are not journaled: a kill
between the accept pair's two writes leaves the pin inert and
`recover` restores the item half to its complete old state, and a create
whose ledger write fails rolls its file back without the journal.

---

## `refdes init`

Write a minimal `refdes-project.yaml` in the current directory, plus
`.vscode/settings.json` and a `.gitignore`. See [the standard
library](standard-library.md#refdes-init).

The `.gitignore` covers `.vscode/settings.json`, `.refdes/copies/`,
`.refdes/schema.json`, `.refdes/sealing-optin.json` and
`.refdes-write.lock` — appended to whatever
was already there, never rewritten, and skipped for a path an existing
pattern already covers.

| Option | Effect |
|---|---|
| `--standard NAME` | Base standard to pin (default: `hardware`), or `none` for the fully self-declared escape hatch |
| `--preset NAME` | Layer a preset on top of the base (repeatable). Combined with `--standard none` is a load-time error. |

```bash
refdes init
refdes init --standard none
```

Presets ship with `hardware@1` and `hardware@2`; the `hardware@3` that `init`
pins today (released in 0.6.0) declares
no presets of its own, so `refdes init --preset design-debate` is a
configuration error there: stderr prints `configuration error: preset
'design-debate' does not exist for hardware@3 (available: []).`, exit 2,
nothing written. Add a preset to a project
after the fact with [`refdes standard add-preset`](#refdes-standard-add-preset-remove-preset).

Refuses to run if `refdes-project.yaml` already exists in the current
directory. It writes to the current directory and ignores the global `-c`.
The name checks — an unknown `--standard`, an unknown `--preset`, a preset
combined with `--standard none`, an existing config — are all configuration
errors: exit 2, nothing written.

---

## `refdes new <type>`

Print a starter item's front matter — plus a one-line body stub — for `TYPE`
to stdout, generated from the same resolved schema `refdes schema --json`
emits: any type in the merged schema, standard or project-defined. See [the
standard library](standard-library.md#refdes-new-lt-type-gt).

| Option | Effect |
|---|---|
| `--list` | Print a list-file skeleton (a `defaults:` block and an `items:` list holding one empty entry) instead of a single item. |

```bash
refdes new log > items/power/log-005.md
refdes new component --list > items/power/candidates.yaml
```

`decision` was retired in `hardware@3` — a verdict is a `log` entry now, so
`refdes new decision` answers `unknown type 'decision'.` on stderr and exits 1
(no did-you-mean — no type is close to it).

An unknown type exits 1, with a did-you-mean suggestion when the name is
close to a real one (`refdes new requiremen` → `Did you mean 'requirement'?`);
`decision` gets none because no current type is close to it. Outside a
project it still works, falling back to the bundled standard. `refdes new`
writes nothing itself — most commands that load a project refresh
`.refdes/schema.json` (the list is in the `refdes schema --json` section
below), and this one deliberately does not.

---

## `refdes schema --json`

Print the project's merged JSON Schema to stdout. `--json` is the default, so
a bare `refdes schema` prints the same document. The same document is written,
byte for byte, to `.refdes/schema.json` by most commands that load the
project in a writable tree — `build`, `check`, `index`, `ls`, `id`, `fetch`,
`audit`, `thread`, `work`, `navis`, `revision`, `release`, `stub-tests`,
`former-ids`, and the `history` subcommands (`capture`, `redact`,
`migrate-seals`); this is the explicit, standalone form, for piping into
something else or inspecting directly. See [editor
support](standard-library.md#editor-support-json-schema-emission).

`refdes schema` itself is read-only: it writes nothing, not even the schema
file it prints. `refdes new` is the other project-aware command that stays
out of that list.

```bash
refdes schema --json > schema.json
refdes schema --json | jq '."$defs".log__bare.properties'
```

---

## `refdes schema --graph [type]`

Print the project's actual type/link graph to stdout — the same resolved
schema `--json` emits, walked with a different renderer. Generated, not
hand-drawn, so a preset or project overlay changing a verb can't leave it
silently stale.

Without `TYPE`, this is **one SVG document per type, plus the coverage spine
at the top**, each a standalone document, all concatenated to stdout. That is
not a single valid SVG file, so don't redirect the bare form into one:

```bash
refdes schema --graph requirement > graph.svg   # one type -- a valid file
refdes schema --graph                           # every type, plus the spine
```

With `TYPE`, only that type's diagram is drawn:

```bash
refdes schema --graph log > log.svg
```

Each one is byte-for-byte the drawing the built site puts on the matching
[vocabulary](vocabulary.md) page.

Plain SVG with no script in it: open the file in a browser, embed it in a
page, commit it beside a README. Its colours are the site's CSS custom
properties with literal fallbacks, so it follows a theme when it is inside
one and still renders standalone. (This output used to be Mermaid source,
which needed a renderer of someone else's choosing — and went stale in the
docs page that embedded it anyway.)

An unknown `TYPE` exits 1 and names the types the project has.

---

## `refdes standard add-preset` / `remove-preset`

Change `standard.presets:` with validation and reporting. See [the standard
library](standard-library.md#presets).

```bash
refdes standard add-preset design-debate
refdes standard remove-preset design-debate
```

`add-preset` validates the name exists at the project's pinned version
before adding it. `remove-preset` reports what the removal breaks — as
ordinary diagnostics, printed the same way `check`'s are — **before**
writing the config change, then writes it regardless; the command's job is
to surface the consequence, not to block an author who already decided to
accept it. Exits 1 if the report contains any error, 0 otherwise; either
way, the removal is applied. When the report has errors, a closing
`N error(s) above -- fix these, or add the preset back with 'refdes
standard add-preset'` names the way back.

Both exit 2 without touching the config on a name that isn't a usable
change: `add-preset` on a preset already selected, `remove-preset` on one
that isn't, and either on a name that doesn't exist at the pinned version.
`remove-preset` also exits 2 when `standard.presets:` is written in
block-list style (one item per line) rather than `presets: [...]`: the edit
is a text substitution on the flow list, and the tool refuses to guess at
block structure — `configuration error: could not find a 'presets: [...]'
list to edit in refdes-project.yaml -- if standard.presets: is written in
block-list style, edit it by hand`. `add-preset` checks the name first (the
two name-check messages above), and with the bundled standards — one preset
per version, none at `hardware@3` — every add on a block-list project is
stopped by a name check before the list edit is ever attempted.

---

## `refdes standard upgrade --to N`

Move a project's pinned `standard.version:` forward, rewriting every item
file to match.

```bash
refdes standard upgrade --to 3
refdes standard upgrade --to 3 --dry-run
```

Each bundled standard version ships its own `migration.yaml` — the delta
from the version immediately before it (`hardware@2`'s renames
`constraint.title` to `constraint.text` and the `constraint` type to
`bound`, its `CON` prefix along with it; `hardware@3`'s renames
`requirement.text`/`bound.text`/`test.method` to `body:`, merges the
retired `decision` type into `log` under `merge_types:`, and rewrites
every `records:` edge to `follows:` under `links:`). See [the
versions bundled so far](standard-library.md#the-versions-bundled-so-far).
Upgrading across several versions chains each intervening one's own
migration, in order — `v1→v2`, then `v2→v3`, and so on — never merged into
one combined rename, so a name a later version reuses (freed up by an
earlier step) is never mistaken for a collision. Each step rewrites item
files, bumps `standard.version:` in `refdes-project.yaml`, and carries the affected
items' content hashes forward in every stamped baseline and seal file, the
same way `refdes rename` does (below) — see there for what that buys you.
A baseline stamped before it recorded which standard version it started at
(or stamped under `standard: none`) is left alone during a chained
upgrade, reported rather than guessed at, since there's nowhere recorded
to say where in the chain its hashes began.

Stops at the first version step that fails, leaving the project fully
valid at whatever version it reached — never partway through a single
step's own rewrite. Exits 1 on failure, 0 once every step to `--to N` has
applied.

Forward-only, and it checks its target before touching anything: a project
already at or past `--to N`, and a non-integer `--to`, both exit 2 without
writing. A `--to` past the newest bundled version is not caught that way —
the chain attempts the step and the rewritten project fails to load, which is
also an exit 1 with the config left at the version it had.

| Flag | Meaning |
| --- | --- |
| `--to N` | (required) target `standard.version:` to upgrade to |
| `--dry-run` | Print the whole plan — per version step: the item files that would be rewritten, the `standard.version:` bump, and the baselines and seals whose hashes would be carried forward — and write nothing: no item file, no `refdes-project.yaml`, nothing under `.refdes/`, not one minted key. A refusal the real run would raise (already at the target, a project that doesn't validate, a step whose rewrite fails to load) refuses the same way here. Exits 0 when the plan is clean, 1 on a step the real run would refuse. |

```bash
refdes standard upgrade --to 3 --dry-run
```

`--dry-run` previews the chain on a throwaway copy of the project: the plan
is the real engine's own output for the real run, so it cannot drift from
what the real run would do. Global `--no-write` selects it too, as it does
for every command that has a `--dry-run`.

> **The project must validate first — but a failing check is not that.**
> Both this and `refdes rename` refuse if the project doesn't validate: an
> item that doesn't parse, a missing required field, a link pointing at
> nothing, a schema the data no longer satisfies. The rule is that a hash
> change caused by the rename must not be able to hide behind an
> already-broken document.
>
> A failing `checks:` result is explicitly **not** a blocker. It means the
> arithmetic ran and the design does not currently meet a bound — the tool
> working, and a state a board sits in for weeks at a time. A rename moves
> the arithmetic and the limit together, so it cannot change a check's
> verdict, and blocking on one would make these commands unusable on
> exactly the projects most likely to need them.

---

## `refdes rename <mapping-file>`

`revise` is this command's deprecated name: `refdes revise …` still works, with
identical behaviour and exit codes, and prints one line to stderr saying so. It
is hidden from `refdes --help` and will be removed in the next minor release —
this is the rename formerly proposed as P12, because `revise` and `revision`
are two letters apart and do unrelated things.

Rename project-local vocabulary — type names, type merges into an
existing type, field names (scoped per type), link verb names, id prefixes,
citation-entry key names — across every item file in one operation, from a
hand-written mapping:

```yaml
# rename.yaml
types:
  constraint: bound
merge_types:       # like types:, but the destination already exists: the
  decision: log    # merged type's items keep their ids, only the type
                   # spelling changes
fields:
  constraint:      # keyed by the OLD type name
    title: text
links:
  refines: narrows
prefixes:
  CON: BND
citation_keys:     # renamed inside every citations-typed field's entries
  url: path
```

Those six sections are the whole vocabulary. **Any other top-level section is
refused**, not ignored — see below.

A mapping file carrying `citation_links:` is refused by name, like any other
unknown section. That section once turned an authored link's targets into
`citations: - item:` entries; nothing used it (no bundled migration ever did),
and the conversion it existed for is better done as a link rename. When a new
standard declares a maintained link that fits, rename the verb under `links:`;
`refdes standard upgrade` does exactly that for `records:` → `follows:`.

For a bundled standard's own version upgrade, use `refdes standard upgrade
--to N` instead (above) — it needs no hand-written mapping. `rename` is
for your own project-local renames: something not part of the standard,
or a hand-rolled schema with no `standard:` pin at all.

Every rewrite is line-level surgical text editing — the same `id:`
write-back approach `refdes id` already uses — never a full YAML
re-serialization, which would silently destroy comments and formatting a
real item file relies on. The whole operation is computed and verified in
memory before anything touches disk: an ambiguous mapping (two old names
targeting the same new one, or a target name already in use) is refused
up front; a rename the rewrite can't locate, or that leaves the rewritten
project invalid, is refused and rolled back completely, never partially
applied. A project that already has build errors is also refused up front,
so a hash change caused by a rename can't hide behind an already-broken build.

| Option | Effect |
|---|---|
| `--dry-run` | Show which files would change and nothing more; write nothing |

```bash
refdes rename rename.yaml --dry-run
refdes rename rename.yaml
```

The dry run also names the minting and link expansion the real run performs
*first*, before the rename itself, so you can see the whole effect in one
pass:

```
would change 2 file(s):
  items/board-a/log.yaml
  items/board-a/requirements.yaml

6 line(s) the real run would first mint/expand to composite form (keys + references), before the rename itself:
  items/board-a/log.yaml:11  addresses: [REQ-PWR-001@9cp6y36m2ht] -> addresses: [NEED-PWR-001@9cp6y36m2ht]
  items/board-a/requirements.yaml:3  prefix: REQ-PWR -> prefix: NEED-PWR
  items/board-a/requirements.yaml:10  id: REQ-PWR-001 -> id: NEED-PWR-001
```

A mapping file that cannot be read is refused before anything is touched —
no project load, no minting, no dry-run report — with a one-line `error:` and
exit 2, like any other configuration error:

```
$ refdes rename nope.yaml
error: no such mapping file: nope.yaml
```

A mapping file that exists but doesn't parse gets the same treatment, with
PyYAML's own mark-and-caret detail collapsed onto the one line:

```
$ refdes rename broken.yaml
error: mapping file could not be parsed: broken.yaml: while parsing a flow sequence in "<unicode string>", line 2, column 16: requirement: [unclosed ^ expected ',' or ']', but got '<stream end>'
```

A mapping that doesn't apply to this project at all is not an error — it
prints `nothing to do -- mapping doesn't apply to this project` and exits 0.
On success, a rename that moved a stamped baseline's entries forward says so
on a `baselines carried forward: rev-a` line.

A mapping file with an **unrecognised top-level section** is a different thing
from one that doesn't apply, and is refused before any project load, with the
accepted sections listed and exit 2 — the same treatment as an unreadable file
above. Ignoring it instead used to make `ids:` a silent no-op:

```
$ refdes rename rename.yaml
error: rename.yaml: unknown top-level section 'ids'. A mapping file may have types:, merge_types:, fields:, links:, prefixes: or citation_keys:, and an unrecognised section is refused rather than ignored. To rename a single item, edit its `id:` by hand instead, after a writable `refdes check` has expanded references to composite form so they follow the rename -- see https://squishiba.github.io/refdes/troubleshooting.html#links.
```

`rename` has no single-item rename — it renames ids only as part of a
`prefixes:` rename — and a file whose only section was `ids:` used to print
`nothing to do -- mapping doesn't apply to this project` and exit 0 having
renamed nothing. A file mixing a recognised section with an unrecognised one
was worse: the recognised half was applied and the rest dropped without a word.
Both now stop. `--dry-run` refuses identically.

**A type or required-field rename cannot be done with `refdes rename` alone.**
The rename only touches item files, never `refdes-schema.yaml`'s own
`types:`/`link_types:` — but the project is validated both before and after,
and neither state is valid on its own: with the data renamed and the schema
not, the build reports `unknown type 'spec2'. Did you mean 'spec'?`; with the
schema renamed and the data not, it reports `unknown type 'spec'. Did you mean
'spec2'?`. `rename` refuses on a project that already has build errors and
refuses one the rewrite would break, so both orders are refused and both leave
the project exactly as it was. A *required*-field rename is the same story
(`missing required field 'title'` one way, `missing required field 'label'` the
other).

So on a hand-rolled schema, a type or required-field rename is a **hand edit
to both files, made together**: rename the key in `refdes-schema.yaml` and the
`type:`/`prefix:` and `id:` lines in the item files in one editing pass, then
run `refdes check` to confirm the two agree. The renames `refdes rename` *can*
do alone on such a project are the prefix, id, **optional**-field, and
**link-verb** renames — an optional field rename lands as an
`unknown field 'label' on spec` warning until you add the field to the schema
yourself, and a link-verb rename has to name a verb the project already knows.

**A link rename onto a verb the project does not have is refused up front,
before anything is written.** A `links:` entry renaming `refines` to `narrows`
on a project that declares no `narrows` is a hand edit to both files, made
together, exactly like a type rename:

```
$ refdes rename rename.yaml
refused:
  link rename 'refines' -> 'narrows': 'narrows' is not a link type this project knows, and `refdes rename` only rewrites item files -- the data would be renamed into a verb no schema declares, and an unknown link verb is a warning rather than an error, so every edge this rename touched would silently stop being one. Add the verb to refdes-schema.yaml's `link_types:` (and to the renaming type's own `links:`) and re-run.
```

The refusal is deliberately early rather than left to the after-rewrite
validation, because a renamed-into-nothing verb is only a *warning* — nothing
downstream would have rolled it back. Renaming a verb the project *does* have
is fine, from either end of the edge: `refines: refined_by` is accepted, since
a link is spelled from whichever side the item is on. Renaming onto a verb that
is already in use is a different refusal, the collision one
(`'narrows' already names an existing link type`).

For a bundled standard's own version bump there is no such problem: the
schema moves with the data inside one verified operation, because
`refdes standard upgrade` (above) supplies the schema edit itself. That is why
it exists and why `rename` defers to it. A standard's own migration is allowed
to rename a verb the *current* version has never heard of — hardware v2's
`equivalent` becomes v3's `drop_in`, and `drop_in` is not a v2 verb at all —
so the new version's vocabulary arrives with the same step.

**Structured references move; prose does not.** A link's own target list —
in either YAML spelling, `key: [A, B]` or a block sequence of `- A` entries
under a bare key — and a `checks:` entry's `against:` are rewritten along
with the ids themselves. An id written into a rationale, a log entry's body,
or a narrative page is deliberately left alone: rewriting prose means editing
a sentence, including sealed ones that are not supposed to change. What it
does instead is tell you, so the difference is never silent:

```
2 prose mention(s) of a renamed id left behind -- these no longer resolve,
and were not rewritten (a rename never edits prose):
  items/log/log-pwr-001.md:36  CON-THM-001 -> BND-THM-001
  pages/overview.md:5  CON-THM-001 -> BND-THM-001
```

Fix each one by hand, or — usually better — record the old id once as a
[`former_ids:`](ids.md#renumbering-former-ids) entry on the renamed item, and
every mention of it resolves again, marked "(formerly CON-THM-001)", with no
historical sentence edited at all. The recorded id also becomes findable on
purpose: [`refdes ls`](#refdes-ls) takes it, the item's own page lists it, and
its hover preview card carries it — see [looking an item up by a retired
id](ids.md#looking-an-item-up-by-a-retired-id).

Every affected item's content hash is carried forward, id by id, in every
stamped baseline **and** every seal file (`.refdes/log-seal*.yaml`) — not
just baselines. The same hash drives both: a baseline that doesn't carry
it forward reports a purely cosmetic rename as a changed item; a seal that
doesn't is worse, since a seal mismatch on a sealed `log` entry is a build
**error**, not a diff — carrying it forward is what keeps a cosmetic
rename from turning a clean build into a failing one.

---

## `refdes calc-rewrite`

Rewrite every retired `name : unit = expression` calc line to the pipe
form `name = expression | unit`, in place:

| Option | Effect |
|---|---|
| `--dry-run` | Show every line that would change; write nothing |

```bash
refdes calc-rewrite --dry-run   # show every line that would change
refdes calc-rewrite             # rewrite them
```

Running it on a project with nothing to change prints
`nothing to rewrite -- no old-spelling calc lines found` and exits 0.

Only lines inside ```calc fences in item bodies are touched — prose and
`{{name}}` references are never rewritten, and a fence outside any item's own
text is not this command's to rewrite either. Indentation, trailing comments
and the equals-column alignment are preserved:

```
  items/board-a/log.yaml:18  P : W = V * I -> P = V * I | W
  items/board-a/log.yaml:19  Q   : mW   = P * 1000    # aligned block -> Q          = P * 1000 | mW    # aligned block
```

The operation is transactional like `refdes rename`: the rewritten project
is reloaded and fully validated, and every calc's evaluated result and unit
are compared against the before picture — any calc that would compute
differently rolls every file back. Content hashes and calc hashes are
carried forward across stamped baselines **and** seal files, because a
spelling-only rewrite is not a content change.

A tolerance that sat in the old annotation (`P : W ± 10% = V * I`) is rewritten
like any other line, to exactly the form the build error names:

```
  items/board-a/log.yaml:18  P : W +/- 10% = V * I -> P = V * I ± 10% | W
```

That line never computed under the old spelling — a tolerance next to the
unit cannot parse — so it had no before-picture to compare against, and the
transactional guard has nothing to protect. The post-rewrite validation is
what stands behind it: if the line still does not compute after the rewrite,
the run refuses and rolls everything back, exactly as for any other line.

Sealed append-only entries are never rewritten: their lines are listed on
stdout and left exactly as written. That is why the retired spelling still
*evaluates* — a sealed entry renders its numbers — even though anywhere
else in a project it is a build error naming the exact fix. That listing is
printed on its own even when nothing else changed:

```
1 old-spelling calc line(s) in sealed append-only entries left as written -- seals are historical records and are never rewritten; these stay on the old spelling (which still evaluates) until history-backed resealing lands or they are deliberately resealed:
  items/board-a/log.yaml:18 [LOG-A-001] P : W = V * I
```

---

## `refdes stub-tests`

Generate a starter test item for every coverable item that has no
verifying test yet, so a wall of coverage warnings becomes a checklist
instead of a blank page. See [coverage](coverage.md#stub-tests).

| Option | Effect |
|---|---|
| `--type NAME` | Which type to generate (only needed when more than one type declares a `verifies` link) |
| `--dry-run` | Show what would be written without writing |

```bash
refdes stub-tests
refdes stub-tests --dry-run
```

Writes one multi-item markdown file per board (or workspace), each holding
one stub per still-uncovered item in that scope — `verifies:` already
pointing at it, the type's own default `status:` (`planned` in the bundled
standard), and an empty `method:` if the type declares one. Refuses to run
if the project has any build error, the same posture `refdes id` and
`refdes revision`/`release` already take. Run `refdes id` afterward to
allocate the new items' ids.

```
$ refdes stub-tests
wrote 3 stub(s) to items/power/stub-tests.md: BND-PWR-002, REQ-PWR-004, REQ-PWR-005
wrote 3 stub test(s) across 1 file(s)
Run 'refdes id' to allocate ids for the new items.
```

Ids are listed sorted, and each file only ever holds stubs for items in its
own (workspace, board) scope.

The generated items carry the verifier type's own default prefix (`TST`),
not one derived from the board they land in — so in a project whose boards
declare `token:`, each stub trips the token lint until its `prefix:` is
edited. Do that before `refdes id`, since an id is frozen once allocated.

**Deduplicates by declared links, never text.** An item that already has a
verifying test — even one still `planned`, even one that hasn't been
allocated an id yet — is skipped, so running this twice in a row is safe
and never doubles up. Deleting a stub (or its whole file) makes its target
eligible again on the next run, automatically. **Refdes does not own test
items after they're written** — one test often verifies several
requirements and one requirement often needs several tests at different
corners, so restructure freely; the generated file is a starting point,
never something the tool goes on maintaining. A prior run's file is
appended to, never overwritten, so nothing already there is ever touched.

---

## `refdes former-ids propose`

Infer old-to-new id mappings after a renumbering, and write `former_ids:`
only for the ones you confirm. See [renumbering](ids.md#renumbering-former-ids).

| Option | Effect |
|---|---|
| `--baseline NAME` | Compare against this baseline instead of the most recently stamped one |
| `--confirm OLD_ID[,OLD_ID...]` | Write `former_ids:` for these candidates, and only these |

```bash
refdes former-ids propose
refdes former-ids propose --confirm CAN_00,CAN_01
```

Compares the most recent [baseline](lifecycle.md) snapshot to the live
project: an id that was there at baseline time but is gone now, matched
against a same-type id that's new since, is a candidate, shown with how the
match was made.

Against a **legacy baseline with no surrogate keys** — the pre-keys shape
this command was written for — the pairing comes from title similarity and
is scored:

```
$ refdes former-ids propose
1 candidate former-id mapping(s):
  CAN_00 (requirement 'The bus shall recover...') -> REQ-CAN-001 ('The bus shall recover...')  confidence 94%

Nothing written. Re-run with --confirm OLD_ID[,OLD_ID...] to record the ones you accept as former_ids:.
```

Against a **baseline stamped today**, which carries surrogate keys, a display
rename needs no inference at all: the key proves the two ids are the same
item, so those candidates come back exact and the line says so instead of
printing a score. This is the form you will normally see, since keys are
minted automatically:

```
$ refdes former-ids propose
2 candidate former-id mapping(s):
  CAN_00 (requirement 'The bus shall recover...') -> REQ-CAN-001 ('The bus shall recover...')  exact match (surrogate key)
  TST-CAN-00 (test 'Verify CAN_00') -> TST-CAN-004 ('Verify CAN_00')  exact match (surrogate key)
```

`--confirm` names the candidates to accept, and each one is written in the
order you listed them:

```
$ refdes former-ids propose --confirm CAN_00
wrote former_ids: [CAN_00] to REQ-CAN-001 (items/can/requirements.yaml)
```

**Nothing is ever written without `--confirm`, and only for the ids it
names.** This mirrors how a schematic annotation tool works: it proposes a
renumbering, a person reviews it, and only the accepted mappings become
real. A wrong link in a traceability tool is worse than a missing one, so
inference only ever drafts a suggestion here — the `former_ids:` entry
`--confirm` writes is what build actually reads afterward, never a fuzzy
match recomputed on the fly. When the proposal is non-empty, an id passed to
`--confirm` that isn't among the candidates is refused, not guessed at —
re-run `propose` without `--confirm` first if the project has changed since.
The candidate list is printed either way, then the refusal:

```
$ refdes former-ids propose --confirm NOPE-999
1 candidate former-id mapping(s):
  CAN_00 (requirement 'The bus shall recover...') -> REQ-CAN-001 ('The bus shall recover...')  exact match (surrogate key)
error: not a currently proposed candidate: NOPE-999 -- run 'refdes former-ids propose' again to see current candidates
```

With no candidates at all, a clean project prints `no candidate former-id
mappings found` and exits 0 — there is nothing for `--confirm` to write, so
a name passed to it is not reported as a refusal.

Picking the baseline is the other way this fails, and both cases exit 1
without proposing anything:

- no baseline at all — `error: no baseline stamped yet -- nothing to compare
  against. Run 'refdes revision <name>' first.`
- `--baseline NAME` that names nothing — `error: no baseline named 'NAME'`

An items file that fails to parse is printed to stderr, and on the path where
nothing matched it says so and exits 1: those files were never searched, so
"no candidate former-id mappings found" would be a claim about them too.

```
$ refdes former-ids propose
ERROR   items/power/broken.md:1 — no YAML front-matter (file must start with '---')
no candidate former-id mappings found -- 1 load error(s); files that failed to load were not searched
```

---

## `refdes keys adopt`

Explicitly adopt surrogate keys for an existing project. This is a
one-time, transactional operation that:

- Mints a surrogate key for every item that doesn't have one yet (written as
  `key: <11-char>` in the source file)
- Expands structured link targets and `checks: against:` references that
  resolve to a keyed item to the composite `DISPLAY-ID@key` form
- Anchors bare `follows:` references at their thread tips (of the bundled
  standards, only `hardware@3` declares
  `follows:`; earlier standards need it declared in the project's own
  `refdes-schema.yaml`)
- Rebases every baseline (`.refdes/baselines/*.yaml`) and seal file
  (`.refdes/log-seal*.yaml`) to key-keyed storage, carrying forward entries
  whose content is provably unchanged (older hashes migrate automatically;
  entries that genuinely changed since the stamp are reported as
  `uncomparable` and left in the legacy display-id-keyed form)
- Converts the board/workspace membership manifest (`.refdes/boards.yaml`) to
  key-keyed storage, dropping entries for items that no longer exist
- Writes the adoption marker `.refdes/keys-adopted.yaml` (commit this file;
  future stamps, seals, and manifests use key-keyed storage)

| Option | Effect |
|---|---|
| `--dry-run` | Show the complete plan (keys to mint, links to expand, baselines/seals/manifests to rebase, files that would change) without writing anything |

```bash
refdes keys adopt --dry-run
refdes keys adopt
```

**Report lines** (on success, without `--dry-run`):

```
minted 42 key(s)
expanded 128 link reference(s) to composite form
expanded 7 check reference(s) to composite form
anchored 3 follows reference(s) at their thread tips
baselines rebased:
  rev-c (41/41 entries carried)
  rev-b (41/41 entries carried)
seals rebased:
  .refdes/log-seal.yaml (12/12 entries carried)
  .refdes/log-seal-power.yaml (8/8 entries carried)
membership manifests rebased:
  .refdes/boards.yaml (35/35 entries carried)
changed files:
  items/power/requirements.yaml
  items/thermal/log.md
  .refdes/baselines/rev-c.yaml
  .refdes/baselines/rev-b.yaml
  .refdes/log-seal.yaml
  .refdes/log-seal-power.yaml
  .refdes/boards.yaml
  .refdes/keys-adopted.yaml
Review the diff before committing.
```

The four count lines are always printed, including at zero, and the
`baselines`/`seals`/`membership manifests` sections appear only for the
storage files that actually exist. Under `--dry-run` the same plan is printed
with `would mint`/`would expand`/`would anchor` wording and
`would be rebased:` headings, plus a `files that would change:` list.

`uncomparable` entries (baseline or seal entries that genuinely changed since
the stamp, so their old-format hash no longer matches the current content)
are listed individually:

```
  uncomparable baseline entry rev-a: REQ-OLD-002
  uncomparable seal entry .refdes/log-seal.yaml: LOG-A-005
```

Membership entries get their own lines: an entry that cannot be matched to a
live item's key is left keyed by display id and printed as
`unidentified membership entry boards: REQ-PWR-004`, and entries for items that
no longer exist are dropped with a summary line —
`dropped 2 stale membership entries: boards: REQ-OLD-001, workspaces: REQ-OLD-004`
(`would drop ...` under `--dry-run`).

The operation is **transactional and idempotent**: if any write fails, all
changes are rolled back; running it again on an already-adopted project prints
`nothing to do -- project already adopted` and exits 0. The project must
validate cleanly (no build errors) before adoption runs — `keys adopt` refuses
on a broken project.

---

## `refdes keys restore`

Restore explicitly supplied original surrogate keys after accidental loss or
regeneration. Check git history first: a matching display id alone cannot
prove that a live item is the original item.

```bash
refdes keys restore REQ-PWR-002@k7f3m2q9x4a --dry-run
refdes keys restore REQ-PWR-002@k7f3m2q9x4a
```

Replace the example with your item's display id and original key. Supply
multiple `DISPLAY-ID@ORIGINAL-KEY` arguments to repair several items together.

| Flag | Meaning |
|---|---|
| `--dry-run` | Fully validate the proposed restoration and report the key changes and files without writing |
| `--force` | Restore even when the most recent baseline recording the key shows different content than the item it is being moved onto — for the same item, edited since that baseline was stamped |

Global `--no-write` also selects the dry run. Successful restoration exits 0;
a refused restoration exits 1. A repeat with already-restored keys reports
`nothing to do -- original keys already declared`.

The command changes only the supplied items' `key:` fields, preserving other
source text. It leaves references, baselines, seals, and membership records
intact. It loads without minting keys, validates an in-memory source overlay,
writes the planned files, then reloads and validates again. A write or reload
failure restores the original file bytes.

It refuses malformed keys, keys owned by another local or imported item,
unknown or imported target items, ambiguous source edits, and a **current**
key recorded in any baseline, seal, membership manifest, or captured-history
event. Moving the item off a key its history records would orphan that
history. It also refuses a restore whose target the recorded history does not
describe: when the
most recent baseline recording the key shows a **different title or a different
content hash** than the item the key is being moved onto, the move would hand
every reference that names the key to an unrelated item while leaving a clean
build, so it is refused and names both sides —

```text
refused:
  refusing to move key 'k7f3m2q9x4a' onto REQ-PWR-002: baseline 'rev-a' records
  that key under 'REQ-PWR-002' with different content -- title: baseline 'Rail
  current', now 'Enclosure drop'; content hash: baseline 'c7926b17234d6180',
  now 'edaa81a32f696859'. Restoring it would re-point every reference that names
  the key at this item and leave a passing build. If this really is the item that
  key belonged to -- the same item, edited since that baseline was stamped --
  pass --force. If it is not, give the item a new display id so it is not
  mistaken for the old one; a fresh key is minted for it then.
```

The comparison uses the same hashing the baseline was stamped with, and an
item's own key and display id are not part of its content hash, so restoring
the *same* item's key never trips it. `--force` overrides this one refusal —
it overrides nothing else the command refuses. Where no baseline records the
key at all (no baselines, a pre-keys entry with no identity evidence, or a
baseline that never filed it), there is nothing to compare and the restore
behaves as it always has.

The proposed project must have no structural build errors: include all lost keys
in one command and fix
unrelated errors first. An evaluated check that violates a bound is allowed,
following the existing transaction policy. This recovery is implemented by
`src/refdes/key_restore.py`; adoption retains its existing build-error gate.

---

## `refdes history capture` / `redact` / `migrate-seals`

Direct author-facing access to the captured-history store
(`.refdes/history/`): a manual capture for notes a `follows:` edge will
never supply a successor for, redaction, and the documented legacy-seal
migration. Every subcommand **refuses under `--no-write`** (exit 2)
rather than pretending it wrote something.

### `refdes history capture <item>`

Capture ITEM's (display id or surrogate key) current semantic snapshot
as a manual `captured` event, and announce it:

```bash
refdes history capture LOG-A-011
# captured LOG-A-011: manual capture
```

Says "captured", never "final": the item stays editable, and a later
edit is the same `edited after captured` warning any other capture gives
— a diagnostic, never a failure. Idempotent: one capture event per item;
the second run prints `... is already captured; nothing was written`,
creates no files, and announces nothing. Unlike the automatic `follows:`
capture (deliberately clockless so an old-branch replay is
byte-identical), an explicit capture carries `occurred_at` — it is the
author moment §2 names as allowed to stamp a clock, and it cannot replay
without running this exact command.

An ITEM that is neither a display id nor a surrogate key in this project is
refused with exit 2 and nothing written:

```
$ refdes history capture NOPE-999
error: no item 'NOPE-999' in this project (looked up by display id, then surrogate key)
```

### `refdes history redact <item-or-object> --confirm`

Remove matching history objects and events from `.refdes/history/` and
write one auditable `redaction` event naming what was removed — by
digest and event id only, **without repeating any of its content**.
TARGET is an item (display id or surrogate key: every capture event of
it, plus the snapshots no surviving event still references) or a full
64-hex object digest.

```bash
refdes history redact LOG-A-011 --confirm
# redacted 1 object(s) and 1 event(s)
# wrote redaction event 82a35309-... naming what was removed (by digest and event id only -- its content is not repeated anywhere in this output)
# Redaction reaches this history store only. It cannot remove data already committed to Git, present in clones, or published in built sites: rewrite Git history and republish (and revoke anything secret) the way you would for any leaked file.
```

Without `--confirm` the command refuses (exit 2) and writes nothing. The
warning above is printed by every successful redaction too: this command
cannot un-publish a leak, only clear the working store. Redaction events
themselves are never redaction targets — removing the audit trail of a
prior redaction would make the second leak indistinguishable from no
leak. An object shared by two identical items is deleted only when the
last event referencing it goes: redacting one of two byte-identical
requirements reports `redacted 0 object(s) and 1 event(s)` and leaves the
shared snapshot in place. The removal is transactional: any failure
restores every file it had deleted.

Two outcomes that are not failures:

- A TARGET that names no item and is not a 64-hex digest is refused with
  exit 2: `error: no item or history object 'NOPE-999' in this project (an
  item is addressed by display id or surrogate key; an object by its full
  64-hex digest)`.
- A TARGET that resolves but has nothing captured yet exits 0 and says so
  — and does *not* print the Git warning, since nothing was redacted:
  `no history objects or events matched LOG-A-011; nothing was redacted`.

### `refdes history migrate-seals [--capture-current]`

Read the legacy append-only seal files (`.refdes/log-seal*.yaml`) and
write one `legacy-seal` marker event per seal record: **recorded hash
only; original content was not captured.** The seal files themselves are
read, never modified, and stay on disk until a later phase retires them
(the migration must have run before legacy seal support ever goes away).
Idempotent via the derived event ids, so a second run reports each record
rather than rewriting it:

```bash
refdes history migrate-seals
# legacy-seal marker for LOG-A-001 (.refdes/log-seal-board-a.yaml)
#   recorded hash only; original content was not captured; the seal file is left untouched
# 1 legacy-seal marker(s) written, 0 already present

$ refdes history migrate-seals
# LOG-A-001: already migrated (.refdes/log-seal-board-a.yaml)
# 0 legacy-seal marker(s) written, 1 already present
```

A project with no seal files at all yet is not an error — it prints
`no legacy seal files found; nothing to migrate` and exits 0.

A marker carries no snapshot object — its reason names the seal file and
the recorded hash, and nothing about it may imply the original text is
recoverable. `--capture-current` additionally captures the *current*
snapshot of each sealed item whose live content still matches its
recorded hash, as a clearly dated `migrated-current` event — never
labelled seal-time text, which is the specific misrepresentation the
design forbids. Each record then reports one of three outcomes on its own
line:

```
#   captured current content of LOG-A-001 as a migrated-current event -- clearly dated, not seal-time text
#   LOG-A-001: live content differs from the recorded hash; no migrated-current snapshot was taken
#   LOG-A-001: no live item for this seal record; no migrated-current snapshot was taken
```

`--capture-current` is safe to re-run: the marker ids are derived, so
repeating it never duplicates a capture.

---

## `refdes serve`

Serve the project on your own machine: the ordinary rendered site as a preview,
and a browser editor. Loads exactly one project and prints a launch URL.

| Option | Effect |
|---|---|
| `--no-open` | Print the launch URL but do not open a browser |
| `--port PORT` | Bind this exact `127.0.0.1` port instead of an ephemeral one. A port something else already holds is a refusal — `error: cannot listen on 127.0.0.1:<port>: Address already in use …`, exit `2` — never a silent fallback to some other port. On Linux and Windows a port held by any other listener is refused; on macOS/BSD a listener on the wildcard address does not block a loopback bind (standard BSD `SO_REUSEADDR` semantics, the same as Python's own `HTTPServer` default). `PORT` is 1–65535; anything else is a usage error and exit `2`. Below 1024 it needs elevated privileges |
| `--token-file PATH` | Write this launch's URL — which carries the launch token — to `PATH`, so a script reads the credential from a file instead of scraping stdout. Written atomically, owner-only (`0600`), never written through a symlink, and only ever over a previous launch file of its own — anything else at that path is a refusal and exit `2`. Removed when `serve` stops cleanly — on Ctrl+C or on a `SIGTERM` (`kill $pid`); only a hard kill (`kill -9`) leaves it behind |

```bash
refdes serve
refdes serve --no-open
refdes serve --no-open --port 8731 --token-file /tmp/refdes-launch.txt
```

- **Loopback only.** It binds `127.0.0.1` — there is no `--host` and no remote
  mode — on an ephemeral port, or the one `--port` names. A request whose `Host`
  is anything but `127.0.0.1:<port>` or `localhost:<port>` is refused.
- **A launch token gates everything.** The printed URL carries a random,
  per-launch token. Opening it sets a `SameSite=Strict` session cookie and
  redirects to the token-free `/preview/`; every `/api/` call — reads too —
  must send the token in an `X-Refdes-Token` header, and every write must also
  come from the server's own `Origin`. Keep the URL out of screenshots and
  shared terminals.
- **Driving it from a script: `--port` and `--token-file`.** Both exist so
  nothing has to parse the line `serve` prints.

  ```bash
  refdes serve --no-open --port 8731 --token-file /tmp/refdes-launch.txt &
  until [ -s /tmp/refdes-launch.txt ]; do sleep 0.1; done
  token=$(sed 's/.*token=//' /tmp/refdes-launch.txt)
  curl -H "X-Refdes-Token: $token" http://127.0.0.1:8731/api/revision
  ```

  The file holds exactly the launch URL — one line, newline-terminated, the same
  string the stdout line carries — not the bare token. The URL carries the port
  too, so it is enough on its own even when you did not pass `--port`, and it is
  the one shape the VS Code adapter's launch-URL parser already reads. Take the
  token from its `?token=` part; it is urlsafe base64, 43 characters from
  `A-Za-z0-9-_`. The `-` and `_` are the reason to read the file rather than
  pattern-match a terminal: a `[0-9a-zA-Z-]+` scrape silently truncates at the
  first `_`, and the 403 that follows looks like an auth bug.

  The file is a **bearer credential** — whoever can read it can read and edit
  the project for as long as this launch lives — so it lands `0600` whatever it
  is written over. The bytes go to a temp file in the same directory, created
  `0600`, and are renamed onto `PATH` in one step: a script polling for the file
  never catches it empty or half-written, and a pre-existing world-readable file
  is tightened rather than left that way. On Windows the mode bits are advisory
  and the file inherits the directory's ACLs, so put it somewhere only your own
  account can read.

  Two things at that path are refused — one line on stderr, exit `2`, no launch,
  and the path left exactly as it was. A **symlink**: never followed, and since
  the bytes arrive by rename, even a race can only replace the link itself, never
  write through it into its target. And **any file that is not already a refdes
  launch file**: a file holding exactly one launch URL is this tool's own and may
  be rewritten; anything else — a project file, an empty file, a directory — is
  not, and `--token-file refdes-project.yaml` should cost you a launch, not a
  project file. That rule is also what makes re-launching cheap after a hard
  kill: the file is still there holding a token that authenticates nothing, and
  the next launch recognises it as its own and rewrites it rather than refusing
  to start.

  Choose a path outside the project tree: a token file in the repo is a secret
  waiting to be committed, and `--no-write` does not gate this write because it
  is not project state.

  `serve` removes the file when it stops cleanly, and there are two clean stops:
  Ctrl+C, and a `SIGTERM` — which is what `kill $pid` sends, and therefore what
  the script above needs. The `SIGTERM` handler is installed for that launch only
  and takes the same path a Ctrl+C does, so a scripted stop exits `0` and leaves
  no credential behind. `kill -9` cannot be caught and cannot remove it, which is
  the stale file above.

  On Windows there is no such thing as a catchable `SIGTERM` to send: `terminate()`
  in Python, `taskkill`, and anything else that stops a process there end in
  `TerminateProcess`, which no handler intercepts. So a Windows `serve` stopped
  that way leaves the file behind, exactly like a hard kill, and the next launch
  rewrites it.

  Persisting the launch token is a deliberate exception, granted per launch to
  the person who asked for the flag: `serve` writes the token nowhere unless
  `--token-file` is given.
- **The preview never touches `_site/`.** It is rendered into a directory under
  your OS temp directory, removed on a clean stop (Ctrl+C or `SIGTERM`) and pruned
  on a later launch if a crash left it behind. An "Editor" / "Edit this item"
  toolbar is added to the *HTTP response* only; a `_site/` you publish never
  contains it.
- **The preview is a workbench (thread workbench, `docs/design/thread-workbench.md`).**
  Served item pages carry author decorations the published site never shows —
  the item's own build diagnostics in a panel, image provenance (resolved
  source path and content hash, or a marker where an image did not resolve),
  and inline calc-value attributions: each `{{name}}` reference the build
  rendered as a bare value gains its name (and owning calc block's name) as a
  hover title and a small label, with a **values** toggle on each calc table
  to hide them. Every decoration is response-only like the toolbar, and every
  value on it is a string the build already computed — nothing is evaluated
  in the browser.
- **Item pages of a threaded log carry the task pane** — and here the preview
  and the published site show the *same* pane (it is rendered in the shared
  item template, not added to the response). A floating **Tasks** button
  (bottom-right; invisible unless JavaScript runs) opens it:
  the thread's open tips as tabs when a fork is open (a fork is
  never merged into one list), the tip's task list — with
  `viewing LOG-007 · tasks as of tip LOG-012` when
  the page is an older entry — the verdict line, and a collapsed *Derived
  (auto clears when fixed)* section of coverage, blocked, check and citation
  rows (a thread's derived block never carries verdict or fork rows — those
  kinds belong to `refdes work`). Every task, verdict and derived line is
  `refdes thread`'s own wording and every fact comes from the same headless
  projection that command reads; the `viewing …` note just quoted is the
  pane's own text, which `refdes thread` never prints.
  **The controls are preview-only, on a writable server.** On the preview of
  a `refdes serve` *not* started with `--no-write`, the tip's task rows
  carry tick checkboxes and the pane module `taskpane-ticks.js` loads beside
  them — a response-only decoration like the toolbar. The pane says what
  the control is: "Preview: ticking a row changes this page only -- nothing
  is saved." A tick changes only the page's visible state and lives on as a
  per-tab draft (an unsaved-tick count, a **Discard** button, and a
  leave-page prompt). While a tip panel has unsaved ticks a **Save** button
  joins it: one click posts the draft's ticks to `POST /api/item/<ref>/continue`
  (the tip's key as the ref, the launch token read from the page's meta at
  save time) as **one new continuation entry** — the tip's declared scalar
  fields and task list copied into a fresh entry with the ticks applied, an
  empty body, and a `follows:` to the tip — and the same operation records
  the predecessor's captured state (a `follows:` edge is the capture event
  for its predecessor: `docs/design/living-notes.md` §1, landed for the
  continuation save by W5b.5). On success the draft clears and the page
  reloads onto the new tip; a refused save shows the server's own message
  (cleaned and capped), a round trip that never reached the server says so,
  and the draft is kept for a retry. If the file changed since the page was
  built, a conflict panel
  shows the current list against your ticks and offers **Keep mine** /
  **Keep theirs** / **Copy it out** (a read-only transcript, with the
  clipboard tried) — nothing merges. A tip with no `id:` or no key offers no
  Save: the endpoint can write no `follows:` composite without both halves,
  so the pane names no save context for it and its ticks stay preview-only
  (the pane says so). The pane computes nothing — every row above is the
  build's projection, read, not re-derived in the browser. The
  **built/published** page keeps the read-only pane (no checkboxes, no
  module), and so does a preview served with `--no-write`: that server ships
  the pane with no tick controls at all, exactly as the built page has them.
  See
  [`refdes thread`](#refdes-thread-lt-ref-gt) and
  `docs/design/thread-workbench.md` §7a. For a user-facing walk through the
  pane's ticks, Save and conflict panel, see [the preview task
  pane](browser-editor.md#the-preview-task-pane-threads).
- **Loading writes nothing.** No key is minted, no link expanded, nothing
  sealed, no `.refdes/schema.json` written — the same guarantee as
  `--no-write`, pinned by `tests/test_no_write.py`. Files you edit outside the
  browser are picked up by polling (content hashes, so a touch changes
  nothing) and the preview is rebuilt. The watched inputs are the config
  files, item and page sources, `.refdes/` state, imported artifacts, and
  **every file under a `site.assets:` directory**: adding, replacing, or
  deleting an image moves the revision and rebuilds the preview just like a
  text edit does, whether or not any document references that file yet.
- **The first write leaves one file behind: `.refdes-write.lock`, at the
  project root.** It is how a save is serialized against another `refdes
  serve` — and against the CLI — on the same project: each takes the lock
  across its final revision check and the write, so a save planned against a
  file that has since moved comes back as a conflict instead of overwriting
  it. The file is empty, holds no state worth keeping, and is per-machine:
  deleting it costs nothing while no refdes process is running, and the next
  write makes it again. It appears on the first *write* — a writing command
  or a save — not at `init` and not for reads. `refdes init` puts it in the
  project's `.gitignore` along with the other generated files (see [files
  the tool writes](#files-the-tool-writes)).

The editor is served from `/edit/` as plain JavaScript and CSS packaged with
refdes; no Node or build step is involved, and none of it is ever part of the
generated site. The editing surface — formatting bar, refdes buttons, live
calc panel, font setting — is documented in
[the browser editor guide](browser-editor.md).

---

## Recipes

**Pre-commit hook** — `.git/hooks/pre-commit`:

```bash
#!/bin/sh
refdes check || exit 1
```

**CI step:**

```yaml
- run: refdes check
```

**Multi-project build order** — upstream first:

```bash
cd platform-interfaces && refdes build
cd ../board-a          && refdes build
```

**Serve the output locally:**

```bash
python -m http.server -d _site 8000
```

---

## Files the tool writes

| Path | Commit it? | Purpose |
|---|---|---|
| `.refdes/ids.yaml` | **yes** | Burned ID numbers; two branches sharing it prevents collisions |
| `.refdes/log-seal.yaml` | **yes** | Append-only seals for log entries with no board (the only file used at all when the project has no `boards:` registry) |
| `.refdes/log-seal-<board>.yaml` | **yes** | Append-only seals for one registered board's own log entries |
| `.refdes/boards.yaml` | **yes** | Board and workspace drift manifest; the `workspaces:` section only appears for a project that has declared `workspaces:` |
| `.refdes/citations.yaml` | **yes** | Citation lockfile (sha256, fetch time, kept-copy flag, resolved sections, the pinned document's page count and the digest that count was taken from); written by `refdes fetch`, and by `refdes serve` when an editor accept pins a source value (`docs/design/editor-source-picker.md` §4). Every write is a read-modify-write inside the project's cross-process write lock |
| `.refdes/baselines/<name>.yaml` | **yes** | One file per `refdes revision`/`refdes release` stamp. Not rewritten by any ordinary command; `refdes rename`, `refdes calc-rewrite` and `refdes standard upgrade` do edit it, to carry an item's content hash across a rename or a spelling-only rewrite |
| `.refdes/keys-adopted.yaml` | **yes** | Adoption marker written once by `refdes keys adopt`; its presence is what makes future stamps, seals and membership manifests use key-keyed storage |
| `.refdes/schema.json` | **no, gitignored** | The project's merged JSON Schema, for editor completion; rewritten by most commands that load the project in a writable tree (the list is in the `refdes schema --json` section of this page). `refdes init` puts it in the project's `.gitignore` |
| `.refdes/sealing-optin.json` | **no, gitignored** | The set of opt-back-in types the `check`/`build` sealing note has already announced (run-6a F10); rewritten on writable runs whenever the announced set changes — including the run that removes the overlay, which prints no note. A refused write is silent and best-effort: unlike `schema.json`'s, whose refusal is a counted warning, this record's adds no warning (the note's no-count contract) — the note just prints again next run. Per-checkout state, like
`schema.json`: the record is gitignored, so a fresh clone — CI included — starts
unannounced and prints the note on its first writable run. `refdes init` puts it
in the project's `.gitignore` |
| `.refdes/copies/` | **no, gitignored** | Kept local copies of datasheet bytes, content-addressed by sha256; written by `refdes fetch` for a remote citation with `keep_copy: true`. `refdes init` puts it in the project's `.gitignore` |
| `.refdes-write.lock` | **no, gitignored** | The project's cross-process write lock — at the project root, not inside `.refdes/`. `write_lock.project_write_lock` is taken around any command that writes item or state files, and around each save by `refdes serve`, so neither a CLI writer nor the editor can interleave another's read-modify-write and two serves cannot save over each other. Outside `cli.main`'s hold: `serve` (it takes the lock per save instead), `init` (it writes the project marker before there is a project to lock), `new` and `schema`, and any `--no-write`/`--dry-run` run. Always empty; created by the first writer that takes it, not at startup. `refdes init` puts it in the project's `.gitignore` |
| `.refdes/history/` | **yes** | Captured-history store: content-addressed snapshot objects and derived-id events; written by the `follows:` capture and by `refdes history capture`/`redact`/`migrate-seals` |
| `.refdes/navis/` | **yes** | Navi archive store: one gzip YAML record per archived Navi, named by its key; written by `refdes navis archive`/`restore` and by `refdes serve`'s `/api/navis/archive` and `/api/navis/restore` |
| `_site/` | no | Generated output |

Source files are also rewritten by `refdes id`, which inserts allocated IDs in
place. `.refdes/citations.yaml` and `.refdes/copies/` are the only things
`refdes fetch` writes — `build` and `check` (without `--refresh`) never touch
either.

`refdes init` is what puts the four gitignored paths above into a project's
`.gitignore` (with `.vscode/settings.json`), and it is the only thing that does.
A project created before that was the case keeps whatever `.gitignore` it had, so
add the four lines by hand: `.refdes/copies/`, `.refdes/schema.json`,
`.refdes/sealing-optin.json` and
`.refdes-write.lock`, one per line.
