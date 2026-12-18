"""Command line interface."""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import shutil
import sys
from dataclasses import replace
from importlib.metadata import PackageNotFoundError

from . import adopt as adopt_mod
from . import boards as boards_mod
from . import build as build_mod
from . import calc_rewrite as calc_rewrite_mod
from . import citations as citations_mod
from . import diagram as diagram_mod
from . import dates as dates_mod
from . import docs_url as docs_url_mod
from . import editor_journal
from . import former_ids as former_ids_mod
from . import get_version, model, standards, textio
from . import history as history_mod
from . import ids as ids_mod
from . import key_restore as key_restore_mod
from . import keys as keys_mod
from . import lifecycle as lifecycle_mod
from . import loader as loader_mod
from . import navis as navis_mod
from . import navis_archive as navis_archive_mod
from . import navis_ops
from . import render as render_mod
from . import review as review_mod
from . import revise as revise_mod
from . import scaffold as scaffold_mod
from . import schema_json as schema_json_mod
from . import seal as seal_mod
from . import split as split_mod
from . import stub_tests as stub_tests_mod
from . import threads as threads_mod
from . import workspaces as workspaces_mod
from .model import INVALIDATE, Item, Project
from .schema import SCHEMA_NAME, SchemaError, load_project
from .write_lock import LockUnavailable, project_write_lock

# Where the docs actually are for someone who installed refdes from a wheel.
# Re-exported from docs_url, which carries the comment that has to travel with
# it -- build/keys/links/configcheck print diagnostics that point at a page and
# cannot import this module back (it imports all of them). Every other
# user-facing pointer to a page goes through docs_url too, so the mapping from
# page to URL lives in one file.
DOCS_URL = docs_url_mod.DOCS_URL


def _fix_console() -> None:
    """Windows consoles default to cp1252, which cannot print Ω, µ, or ±."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _load(args, require_ids: bool = True) -> tuple[Project, bool]:
    """Returns (project, schema_was_stale) -- the second only ever True when
    a `.refdes/schema.json` from a previous run predates the newer of the two
    config files (`refdes-project.yaml`/`refdes-schema.yaml`), which every
    caller except `cmd_check` ignores; `check` surfaces it as the one narrow
    trip-wire for the gap this command's own aggressive regeneration doesn't
    otherwise close.

    The pipeline itself lives in `loader.load_tree`, shared with the browser
    editor's read-only path. `write=False` is `--no-write` -- and `--dry-run`
    too, which is the same promise made by a different name: a command that
    has already been told to report rather than write must not have the *load*
    on the way in write anyway. Loading mints every missing surrogate key and
    expands bare link references into `ID@key` composites (docs/design/keys.md
    §2), so `refdes id --dry-run` used to answer "would allocate 1 id(s)" over
    an item file it had already edited to add a `key:` line to. `--no-write`
    already forced `args.dry_run` in the two commands that have a `--dry-run`
    and load this way (`cmd_id`, `cmd_stub_tests`), so this is exactly the code
    path `--no-write` was already tested through -- there is no third
    behaviour here to get right.
    """
    return loader_mod.load_tree(
        args.config,
        require_ids=require_ids,
        write=_writes_allowed(args),
    )


def _writes_allowed(args) -> bool:
    """The one answer to "may this run write into the tree", shared by the
    load (`_load`) and by everything else a command gates on the same promise
    -- `--no-write` and a command's own `--dry-run` are the same promise made
    by different names (docs/design/keys.md §2)."""
    return not (args.no_write or getattr(args, "dry_run", False))


def _refuse_no_write(command: str, what: str) -> int:
    """Explicit write commands have no read-only story to tell under
    `--no-write` (unlike the ones with a --dry-run, which get forced onto
    it): running them means writing, so refuse loudly rather than write
    silently (docs/design/keys.md §2)."""
    print(
        f"--no-write: {command} writes {what}; refusing to run it under "
        "--no-write. Drop --no-write to run it for real.",
        file=sys.stderr,
    )
    return 2


# `init` builds a project directory that does not exist yet and never loads
# one, so a journal cannot be its journal. `recover` is the command that
# clears the journal: gating it on the journal is gating it on itself.
_JOURNAL_EXEMPT_COMMANDS = frozenset({"init", "recover"})


def _refuse_pending_journal(args) -> int | None:
    """Gate every project-loading command on the editor transaction journal
    (docs/design/browser-editor.md, acceptance: "all project-loading
    commands are refused until `refdes recover` restores it").

    Lives in `main`, before the load and the write lock, so it covers every
    command -- `serve` included, which must not open its editor over a
    half-applied project. A directory with no project to find has no
    journal to check: the command's own no-project error speaks, unchanged
    (which is what keeps `init`-adjacent flows and `-c` pointing at nothing
    saying what they always said)."""
    if args.command in _JOURNAL_EXEMPT_COMMANDS:
        return None
    from .schema import find_config

    try:
        config = args.config or find_config()
    except SchemaError:
        return None
    transaction_id = editor_journal.pending(
        os.path.dirname(os.path.abspath(config))
    )
    if transaction_id is None:
        return None
    print(
        f"editor transaction {transaction_id} is pending: the project may be "
        "half-applied. Run 'refdes recover' to restore it before running any "
        "other command.",
        file=sys.stderr,
    )
    return 2


def _load_write_notice(project: Project) -> str | None:
    """One terse line naming what this run's own load wrote into the source
    tree (docs/design/keys.md §2), or None when it wrote nothing. The count
    keeps `(s)` rather than hand-pluralising, the way `id`'s own
    "allocated N id(s)" line already does."""
    writes = project.load_writes
    if not writes:
        return None
    parts = []
    if writes.minted_keys:
        parts.append(f"minted {writes.minted_keys} key(s)")
    if writes.minted_navi_keys:
        parts.append(f"minted {writes.minted_navi_keys} navi key(s)")
    if writes.minted_ids:
        parts.append(f"minted {writes.minted_ids} id(s)")
    if writes.rewritten_targets:
        parts.append(f"rewrote {writes.rewritten_targets} reference(s)")
    if writes.rewritten_images:
        parts.append(f"froze {writes.rewritten_images} image(s)")
    return f"({' and '.join(parts)} while loading)"


#: How many refused files one notice names before switching to a count.
_BLOCKED_NAMED = 4


def _load_blocked_notice(project: Project, since: int = 0) -> str | None:
    """The other half of the same honesty: files this load tried to write and
    the filesystem refused (docs/design/keys.md §2). None when nothing was
    refused, so a writable run -- and every `--no-write` run -- prints nothing
    here either.

    Only for commands that print no diagnostics of their own. Where a command
    does report (`check`, `build`, `revision`/`release`, `index`), the warning
    naming each refused file already reaches the user through `project.warn`,
    and saying it twice in one run is noise that teaches people to skim past
    the line that matters.

    `since` names how much of the list was already announced, for the command
    that announces up front and can hit a further refusal later in its own
    body (`audit` reformatting a baseline's stored-hash format partway through
    its report, long after the notice went out).

    The sentence is `model.read_only_refusal()` with the file list as its
    consequence, so the summary carries `model.READ_ONLY_REFUSAL` byte for
    byte. It used to spell its own near-copy of that sentence, and a CI log
    filter written against the per-file warning missed every command that has
    no per-file warning to print (user-sim run 3, finding N2). Two spellings
    of one condition is exactly what the single constant exists to prevent.
    """
    blocked = project.load_writes.blocked[since:]
    if not blocked:
        return None
    if len(blocked) <= _BLOCKED_NAMED:
        what = ", ".join(blocked)
    else:
        what = (
            ", ".join(blocked[:_BLOCKED_NAMED])
            + f" (+{len(blocked) - _BLOCKED_NAMED} more)"
        )
    return f"(load {model.read_only_refusal(what)})"


def _announce_load_writes(
    project: Project, *, stream=None, name_blocked: bool = True
) -> None:
    """Say what this run's load did to the source tree, before the command's
    own output (docs/design/keys.md §2). Every command that loads through
    `_load()` writable owes this: the load mints keys and rewrites references
    on disk whatever the command was asked to do, and a command that reports
    as though nothing changed while its own load edited the tree is the defect
    this reports.

    `stream` is for the commands whose stdout is machine output -- `index`
    prints JSON, and a parenthetical line in front of it breaks every consumer
    -- which send it to stderr instead. `name_blocked=False` is for the
    commands that already print project diagnostics, where the per-file
    warning carries the refusal; see `_load_blocked_notice()`.
    """
    out = sys.stdout if stream is None else stream
    notice = _load_write_notice(project)
    if notice:
        print(notice, file=out)
    if name_blocked:
        refusal = _load_blocked_notice(project)
        if refusal:
            print(refusal, file=out)


def _sealing_optin_note(project: Project) -> str | None:
    """Run-5 F3: the opt-back-in overlay has to say that it took effect.

    `types: {log: {sealing: build}}` in `refdes-schema.yaml` puts the
    build-time hash lock back on a type the bundled standard had moved to
    `sealing: history` -- a different project, with different rules for the
    same files. Until now the only way to confirm those three lines did
    anything was to edit an entry and see whether the build failed, which
    leaves the author who added them unable to see that they worked and the
    author who meant to add them and forgot unable to see that they did not.
    So the note names the type and the file that declared it.

    A `note:` on stderr, not a diagnostic: F3 is graded friction (low) and the
    overlay is a *deliberate* decision, so it owes the reader no severity, no
    place in the `N errors, M warnings` count (run-5 B4 is the complaint about
    counting one condition twice), and no change to any exit code. Not a
    `project.info()` diagnostic either, for the reason the note exists at all:
    `_visible()` hides info unless `--verbose`, which would leave the author
    still hunting for the confirmation.
    """
    names = project.sealing_optins
    if not names:
        return None
    if len(names) == 1:
        moved = f"the {names[0]!r} type"
    else:
        moved = f"{len(names)} types ({', '.join(names)})"
    return (
        f"note: {SCHEMA_NAME} opts {moved} back into build sealing -- an edit "
        "to a sealed entry is a build error again, not the history-backed "
        "'edited after captured' warning"
    )


#: The tool-managed record of the opt-in set the note was last printed for,
#: the same posture as `.refdes/schema.json` (docs/design/standard-library.md
#: §12): the state lives in a gitignored file under `.refdes/` --
#: `scaffold._SEALING_OPTIN_GITIGNORE` is what puts that ignore into every
#: new project's `.gitignore`, as it does for schema.json -- a writable
#: run puts it back in step, and the note is the trip-wire that fires when it
#: no longer describes the project. Run-6a F10: a note that prints on every
#: run is a permanent one-liner in every CI check log, and it "trains people
#: to skim notes" -- the confirmation has to be there when the decision is
#: news and quiet after it is not.
SEALING_OPTIN_STATE_REL = ".refdes/sealing-optin.json"


def _sealing_optin_state_path(project: Project) -> str:
    return os.path.join(project.root, *SEALING_OPTIN_STATE_REL.split("/"))


def _announced_sealing_optins(project: Project) -> list[str] | None:
    """The set the note was last printed for, sorted; None when nothing is
    recorded. A missing, unreadable or corrupt file reads as unrecorded, so
    the note prints again and the next writable run rewrites the file -- a
    lost tool state re-derives, it does not silence the note it guards."""
    try:
        with open(_sealing_optin_state_path(project), encoding="utf-8") as fh:
            state = json.load(fh)
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    optins = state.get("opted_in") if isinstance(state, dict) else None
    if not isinstance(optins, list) or not all(isinstance(n, str) for n in optins):
        return None
    return sorted(optins)


def _record_sealing_optins(project: Project, names: list[str]) -> None:
    """Write the announcement state. Best-effort, and silent about a
    refusal: the note's own contract is that this condition changes no exit
    code and no `N errors, M warnings` count, so a refused record adds no
    diagnostic — the only cost is the note printing again next run.
    `schema_json.write_schema` refuses *loudly* (a counted warning: its
    staleness trip-wire has to know whether the refresh landed), so what is
    shared with it is the writer, not the refusal posture — the writer is
    `textio.write_text`, chosen for where it succeeds: wherever the
    schema.json refresh does — a read-only `.refdes/` directory with
    writable files included, where an atomic rename into the directory
    would not (PR #238 review rounds 3-4)."""
    path = _sealing_optin_state_path(project)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        textio.write_text(path, json.dumps({"opted_in": names}) + "\n")
    except OSError:
        pass


def _announce_sealing_optin(
    project: Project, *, write: bool, verbose: bool = False
) -> None:
    """`check` and `build` only -- the two commands run-5 F3 names, and the two
    an author reaches for to ask whether their config took effect. Nothing to
    print for a project with no overlay, which is most projects and every one
    that has never thought about sealing at all.

    Once, not forever (run-6a F10): the note prints when it first takes
    effect -- the first announcement whose set differs from the set recorded
    in `.refdes/sealing-optin.json` -- and again when the set of opted-in
    types changes, the same mtime-trip-wire posture as the
    `.refdes/schema.json ... refreshed` note, with the set (not the mtimes)
    as the state, because the config can be edited back to a set the note
    already announced. Removing the overlay is recorded too (silently):
    re-adding it is a decision again, and prints again.

    `write=False` (`--no-write`, and `build --dry-run`, the same promise made
    by a different name) is silent (PR #238 review round 2): a run that
    cannot record the announcement can only re-print it on every invocation,
    which is the F10 noise this command exists not to make -- so it says
    nothing and consumes nothing, and the next writable run -- the one that
    owns the tree -- prints it once. `--verbose` always prints: a reader who
    asked for everything sees the confirmation on the run they asked for it,
    read-only runs included.
    """
    names = sorted(project.sealing_optins)
    recorded = _announced_sealing_optins(project)
    if names and (verbose or (write and recorded != names)):
        print(_sealing_optin_note(project), file=sys.stderr)
    if not write:
        return
    if names:
        if recorded != names:
            _record_sealing_optins(project, names)
    elif recorded:
        _record_sealing_optins(project, [])


def _print_late_refusals(project: Project, announced: int) -> None:
    """Name writes refused *after* the command already printed its load notice.

    For the two commands that print a bespoke report rather than project
    diagnostics (`audit`, `former-ids propose`), a refusal that happens in the
    middle of that report has no diagnostic channel to travel down, and the
    notice printed at load time cannot know about it yet. Nothing to print on
    a writable run, which is every run that does not need this.
    """
    late = _load_blocked_notice(project, since=announced)
    if late:
        print(late)


def _scope_of_items_path(project: Project, rel: str) -> tuple[str | None, str | None] | None:
    """(board, workspace) keys for a file path under `items/`.

    Reuses `boards_mod.path_segments` for the split and the same
    `_path_index` registries `boards._derive`/`workspaces._derive` consult;
    the segment pick below mirrors `boards._board_segment`, whose only twin
    for a bare path string this is not (it takes an Item): the board is the
    first `items/` segment under `item_layout: flat`, the second under
    `item_layout: workspace` (the first being the workspace's). Returns None
    when the path is not under `items/` at all.

    An axis is None when its segment names no registered board/workspace --
    the path is *unattributable* to that scope, and an unattributable
    diagnostic must stay visible for every scope selection
    (docs/cli-reference.md). That is deliberately not `boards._derive`'s
    `""`: an item outside the registry has an item whose `board` is `""` and
    `--board` filters on it; the id-less diagnostics attributed through here
    have no item at all, and a stray `items/<unregistered>/` path must not
    hide them from every board.
    """
    rel = rel.replace("\\", "/")
    if not rel.startswith("items/"):
        return None
    parts = boards_mod.path_segments(Item(id="", type="", source_file=rel))
    if project.item_layout == "workspace":
        ws_seg = parts[0] if parts else ""
        board_seg = parts[1] if len(parts) >= 2 else ""
    else:
        ws_seg = ""
        board_seg = parts[0] if parts else ""
    board = boards_mod._path_index(project).get(board_seg)
    workspace = workspaces_mod._path_index(project).get(ws_seg)
    return board, workspace


def _visible(
    project: Project, verbose: bool, board: str | None, workspace: str | None = None
) -> list:
    """Diagnostics worth printing: info hidden unless `verbose`, and, when
    `board` and/or `workspace` is given, narrowed to that scope's own items --
    a report filter only. A diagnostic with no `item_id` is project-level
    rather than scope-specific and is never hidden by either flag: an
    unattributable problem could affect every board or workspace, and hiding
    it would defeat the point of a review.

    An item diagnostic whose `item_id` is the literal display id `?` is an
    id-less item's diagnostic (parse reports those as `item.id or "?"`):
    there is no item to resolve, but the diagnostic's file is the item's own
    source file, so the scope is read off the path. Filtering those by id
    alone leaked every board's id-less items' diagnostics into every
    `--board` report (the display id `?` matches no item on any board).

    Any *other* `item_id` that resolves to no item -- a dangling id from
    `former_ids`, a cycle ref from `blocked`, an id a seal names -- is not
    an id-less item's diagnostic and keeps the project-level visibility
    above: its path is not reliably an item's file, so it is not
    attributable to a scope.
    """
    out = []
    for d in project.diagnostics:
        if d.level == "info" and not verbose:
            continue
        if d.item_id is not None:
            item = project.item_by_id(d.item_id)
            if item is not None:
                if board is not None and item.board != board:
                    continue
                if workspace is not None and item.workspace != workspace:
                    continue
            elif d.item_id == "?" and d.file:
                scope = _scope_of_items_path(project, d.file)
                if scope is not None:
                    d_board, d_workspace = scope
                    if board is not None and d_board is not None and d_board != board:
                        continue
                    if (
                        workspace is not None
                        and d_workspace is not None
                        and d_workspace != workspace
                    ):
                        continue
        out.append(d)
    return out


def _report(
    project: Project,
    verbose: bool = False,
    board: str | None = None,
    workspace: str | None = None,
) -> int:
    visible = _visible(project, verbose, board, workspace)
    for d in visible:
        stream = sys.stderr if d.level == "error" else sys.stdout
        print(str(d), file=stream)

    errors = sum(1 for d in visible if d.level == "error")
    warnings = sum(1 for d in visible if d.level == "warning")
    if board is None and workspace is None:
        item_count = len(project.items)
    else:
        item_count = sum(
            1
            for i in project.items.values()
            if (board is None or i.board == board)
            and (workspace is None or i.workspace == workspace)
        )
    summary = f"{item_count} items, {errors} errors, {warnings} warnings"
    if verbose:
        summary += f", {sum(1 for d in visible if d.level == 'info')} info"
    print(summary)
    return 1 if errors else 0


def cmd_check(args) -> int:
    project, schema_was_stale = _load(args)
    # `check` writes nothing of the project's sources -- but its load does,
    # and said-so or not that is the tree the user is being asked about;
    # the sealing note's record below is the one file `check` itself writes,
    # and only on a writable run. The per-file warnings reach this command
    # through `_report` below, so the notice names only what landed.
    _announce_load_writes(project, name_blocked=False)
    _announce_sealing_optin(
        project, write=_writes_allowed(args), verbose=args.verbose
    )
    if schema_was_stale:
        # Name the file that actually triggered it: the mtime check is a max
        # across both config files, and a warning pointing at the wrong one
        # would send the user looking for an edit in a file they never touched.
        newest = schema_json_mod.newest_config_file(project)
        if args.no_write:
            project.warn(
                f".refdes/schema.json was older than {newest} -- not refreshed "
                "(--no-write). Run without --no-write to refresh it."
            )
        elif schema_json_mod.SCHEMA_REL_DISPLAY in project.load_writes.blocked:
            # The refresh was attempted and the filesystem refused it. Saying
            # "refreshed" here would send the user back to their editor to
            # re-check a completion list that is exactly as stale as it was;
            # `write_schema` already warned about the refused write, so this
            # only corrects the trip-wire's own verdict.
            project.warn(
                f".refdes/schema.json was older than {newest} -- not refreshed "
                "(the write was refused). Make the tree writable, or run with "
                "--no-write to skip the refresh."
            )
        else:
            project.warn(
                f".refdes/schema.json was older than {newest} -- refreshed. If your "
                "editor's completion looked stale, it should catch up now."
            )
    if args.board and args.board not in project.boards:
        import difflib

        close = difflib.get_close_matches(args.board, list(project.boards), n=1, cutoff=0.5)
        hint = f" Did you mean {close[0]!r}?" if close else ""
        project.error(
            f"--board {args.board!r} is not a board declared in refdes-project.yaml's "
            f"boards: registry.{hint}"
        )
    # `is not None`, not truthiness: `--workspace ''` used to fall through
    # the filter unvalidated and check the whole project in silence (docs
    # PR #286). Blank is not a workspace name, so it is named like any
    # other unknown one.
    if args.workspace is not None and args.workspace not in project.workspaces:
        import difflib

        close = difflib.get_close_matches(
            args.workspace, list(project.workspaces), n=1, cutoff=0.5
        )
        hint = f" Did you mean {close[0]!r}?" if close else ""
        project.error(
            f"--workspace {args.workspace!r} is not a workspace declared in "
            f"refdes-project.yaml's workspaces: registry.{hint}"
        )
    # `check` never writes: it verifies existing seals without creating new ones.
    # The whole project still parses and resolves links regardless of --board/
    # --workspace -- only what gets reported below is narrowed.
    build_mod.build(project, seal_write=False, reseal=False)
    # Split-file facts (docs/design/file-splitting.md §2/§6): over-limit files
    # warn -- permanently, never a gate (§7.2, and never a release-gate rule) --
    # and a split manifest that no longer describes the files on disk reports
    # its own inconsistencies.
    split_mod.check_project(project)
    if args.allow_unreachable and not args.refresh:
        print(
            f"note: {citations_mod.ALLOW_UNREACHABLE_FLAG} without --refresh has "
            "nothing to allow -- no pinned citation is re-fetched, so none of them "
            "can be unreachable.",
            file=sys.stderr,
        )
    drift = (
        citations_mod.refresh(project, allow_unreachable=args.allow_unreachable)
        if args.refresh
        else []
    )
    status = _report(project, verbose=args.verbose, board=args.board, workspace=args.workspace)
    if drift:
        print(f"\n{len(drift)} citation(s) drifted from their pinned hash:")
        for d in drift:
            print(f"  {d.path}")
            print(f"    pinned    {d.pinned_sha256}")
            print(f"    upstream  {d.upstream_sha256}")
            print(f"    cited by  {', '.join(d.citers)}")
        status = 1
    return status


def cmd_build(args) -> int:
    project, _stale = _load(args)
    _announce_load_writes(project, name_blocked=False)
    _announce_sealing_optin(
        project, write=_writes_allowed(args), verbose=args.verbose
    )
    if args.out:
        project.out_dir = args.out
    if args.reseal and args.reseal != seal_mod.RESEAL_ALL and args.reseal not in project.boards:
        import difflib

        close = difflib.get_close_matches(args.reseal, list(project.boards), n=1, cutoff=0.5)
        hint = f" Did you mean {close[0]!r}?" if close else ""
        project.error(
            f"--reseal {args.reseal!r} is not a board declared in refdes-project.yaml's "
            f"boards: registry.{hint}"
        )
    if args.no_write and (args.reseal or args.accept_board_move):
        print(
            "note: --no-write -- --reseal/--accept-board-move record nothing; "
            "the edits they would accept stay outstanding.",
            file=sys.stderr,
        )
    build_mod.build(
        project,
        # --no-write gates the seal files and the membership manifest --
        # both live under .refdes/ and neither is the site, which is the
        # only thing build's own output is (docs/design/keys.md §2).
        seal_write=not (args.dry_run or args.no_write),
        reseal=args.reseal,
        accept_board_move=args.accept_board_move,
        require_citations=args.require_citations,
    )
    try:
        out_dir = render_mod.render_site(project, draft=args.dry_run)
    except OSError as exc:
        # The site is build's own output -- the one thing this command is for
        # -- so a destination that will not take it is a refusal rather than
        # something to degrade past: there is no partial "site written to ..."
        # worth printing and no summary that would not read as a build that
        # happened. Same exit code as the `--no-write` refusal (2), for the
        # same reason: nothing is wrong with the project. The diagnostics
        # gathered before the render are still printed, because a seal or
        # manifest write refused a moment ago is exactly what the user needs
        # alongside this.
        _report(project, verbose=args.verbose)
        target = os.path.join(project.root, project.out_dir)
        print(
            f"error: cannot write the site to {target} ({exc.strerror or exc}) -- "
            "nothing was rendered. Point -o/--out at a writable directory, or "
            "make this one writable.",
            file=sys.stderr,
        )
        return 2
    status = _report(project, verbose=args.verbose)
    print(f"site written to {out_dir}" + (" (dry run, not sealed)" if args.dry_run else ""))
    if status and not args.keep_going:
        print("build completed with errors (use --keep-going to exit 0)", file=sys.stderr)
        return status
    return 0


def _serve_port_arg(text: str) -> int:
    """argparse type for `serve --port`: a port number, or a usage error.

    Checked here rather than at bind() because Python raises `OverflowError`, not
    `OSError`, for a port outside 0-65535 -- an out-of-range value would otherwise
    reach the user as a traceback instead of one line on stderr."""
    try:
        port = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a port number") from None
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError(f"{port} is not a port number between 1 and 65535")
    return port


def cmd_serve(args) -> int:
    """`refdes serve`: the loopback-only browser editor and rendered preview
    (docs/design/browser-editor.md). One project, one process."""
    from .serve.server import EditorApp, ServeStartupError, sigterm_stops_cleanly

    # The SIGTERM handler is installed for this launch only, and only where
    # SIGTERM is deliverable at all (see `sigterm_stops_cleanly`): a scripted
    # `kill $pid` takes the very path a Ctrl+C takes, so the launch credential
    # goes with it. The handler is entered BEFORE the launch file is written
    # (arm_launch_file, below) and the whole launch runs inside the
    # `except KeyboardInterrupt` / `finally: stop()` guard, so a signal landing
    # at any point after the file exists -- including the instant it appears --
    # is caught. That is the contract the docs state ("removed when serve stops
    # cleanly -- Ctrl+C or SIGTERM") and a scripted client relies on (its
    # readiness signal is the file's existence): the file must never exist while
    # Ctrl+C can still kill the process by its default action.
    with sigterm_stops_cleanly():
        app = None
        status = 0
        try:
            app = EditorApp(
                args.config,
                read_only=args.no_write,
                port=args.port or 0,
                token_file=args.token_file,
            )
            # `app` is bound from here: construction succeeded (a busy port or a
            # bad --token-file raised ServeStartupError below, with no URL
            # printed), so the `finally` can always remove the launch file once
            # arm_launch_file writes it.
            app.arm_launch_file()
            print(f"refdes serve: {app.launch_url}", flush=True)
            if app.token_file:
                print(
                    f"Launch URL written to {app.token_file} (owner-only, removed "
                    "when this stops cleanly -- Ctrl+C or SIGTERM); it is a credential.",
                    flush=True,
                )
            print("Listening on 127.0.0.1 only. The token in that URL is this launch's key;")
            print(
                "keep it out of screenshots and shared terminals. Ctrl+C to stop; a "
                "SIGTERM (`kill $pid`) stops it just as cleanly.",
                flush=True,
            )
            if not args.no_open:
                import webbrowser

                webbrowser.open(app.launch_url)
            app.serve_forever()
        except ServeStartupError as exc:
            # A startup refusal -- busy port, unwritable --token-file -- is a usage
            # problem, so it gets the house `error:` line and exit 2 (as every other
            # refusal in this file does), never a traceback out of socket.bind().
            print(f"error: {exc}", file=sys.stderr)
            status = 2
        except KeyboardInterrupt:
            # Ctrl+C (and SIGTERM, whose handler raises it): the documented clean
            # stop, so exit 0; the `finally` removes the launch file.
            status = 0
        finally:
            # `stop()` is inside the `with` on purpose -- a signal that lands
            # during teardown is still caught.
            if app is not None:
                app.stop()
    return status


def _print_gate_table(results: list, stream) -> None:
    """The whole table on one stream, chosen by the caller.

    Row-by-row stream selection (FAIL to stderr, everything else to stdout)
    scrambled the table under any redirection -- which is to say in CI, the
    one place it most needs to be readable: the passes arrived in one file
    and the failures, the rows that matter, in another, with no way left to
    tell what order they were printed in. A gate table is one block of
    output, so it goes to one place; the block as a whole lands on stderr
    exactly when it is a failure report.
    """
    for r in results:
        line = f"  {r.status:<8} {r.name}"
        if r.offenders:
            shown = ", ".join(r.offenders[:6])
            if len(r.offenders) > 6:
                shown += f", ... ({len(r.offenders)} total)"
            line += f"  {shown}"
        print(line, file=stream)


def _run_stamp(args, kind: str) -> int:
    """Shared body of `refdes revision <name>` / `refdes release <name>`.

    No flags on either command -- running one when the project isn't ready
    *is* the check (docs/design/lifecycle.md). Both call build() in the same
    read-only mode `check` uses; neither ever writes a seal, board, or
    citation manifest -- only the baseline file itself, and only once the
    unconditional error floor and (for anything the gate enables for this
    kind) the readiness gate both pass.
    """
    lifecycle_mod.validate_name(args.name)  # SchemaError -> exit 2, via main()

    project, _stale = _load(args)
    _announce_load_writes(project, name_blocked=False)
    build_mod.build(project, seal_write=False, reseal=False, accept_board_move=False)
    if project.errors:
        return _report(project)

    outcome = lifecycle_mod.stamp(project, kind=kind, name=args.name, write=not args.no_write)
    # Diagnostics (including a stamped_by git_identity fallback warning, which
    # resolve_stamped_by() only adds on the path that actually stamps) print
    # through the same _report() every other command uses, before the
    # stamp-specific result below.
    _report(project)

    if outcome.status == "gate_failed":
        sys.stdout.flush()  # keep the report below the diagnostics it follows
        print(f"\n{kind} {args.name!r} blocked -- not stamped:", file=sys.stderr)
        _print_gate_table(outcome.gate_results, sys.stderr)
        return 1

    if outcome.status == "conflict":
        if outcome.uncomparable:
            # Part of why the stored content can't match may be entries whose
            # hash simply can't be checked any more, not a content move --
            # say so instead of letting "different content" overclaim.
            print(
                f"\nuncomparable {len(outcome.uncomparable)}"
                f"   {', '.join(outcome.uncomparable)}",
                file=sys.stderr,
            )
            print(
                "  older-format baseline entries whose stored hash can't be checked against the\n"
                "  current definition -- not proof of changed content; review them, then stamp a\n"
                "  new baseline once the content has been reviewed.",
                file=sys.stderr,
            )
        print(f"\nerror: {outcome.conflict_detail}", file=sys.stderr)
        return 1

    if outcome.status == "unchanged":
        print(
            f"\n{kind} {args.name!r} unchanged since {outcome.stamped_at} -- "
            "nothing to stamp."
        )
        return 0

    if outcome.status == "unwritable":
        # Exit 2, the refusal code, not 1: nothing is wrong with the project
        # -- every gate passed -- so this is a usage refusal of the same kind
        # as the `--no-write` one (`_refuse_no_write`), not the "errors found"
        # code. Naming the file is the whole point: the user asked for a stamp
        # and has to be told which path would have held it.
        #
        # The parenthetical follows the reported cause, the rule DIAG-WORD-008
        # established for the other destination refusals (`id`'s write-back
        # first among them): a full disk is not a tree that is read-only, and
        # `(read-only tree?)` with "make the tree writable" sends the user
        # hunting for a permission that was never the problem. A cause the
        # tree cannot explain keeps the marker (model.destination_refusal).
        cause = outcome.refusal_cause
        remedy = (
            "Make the tree writable and run it again"
            if cause is None or model.could_be_read_only(cause)
            else "Fix the reported failure and run it again"
        )
        print(
            "\nerror: "
            + model.destination_refusal(
                outcome.refusal,
                f"{kind} {args.name!r} was not stamped. {remedy}, or run it "
                "with --no-write to see what it would stamp.",
                cause,
            ),
            file=sys.stderr,
        )
        return 2

    if outcome.status == "would_stamp":
        # --no-write: every check passed, nothing was written.
        rel_path = os.path.relpath(outcome.path, project.root).replace("\\", "/")
        print(
            f"\n{kind} {args.name!r} not stamped (--no-write): would stamp "
            f"{outcome.item_count} items to {rel_path}."
        )
        return 0

    # stamped
    rel_path = os.path.relpath(outcome.path, project.root).replace("\\", "/")
    tail = ", all gates passed." if kind == "release" else "."
    print(f"\n{kind} {args.name!r} stamped: {outcome.item_count} items{tail}")
    print(f"  {rel_path}")
    if kind == "release":
        # The ids here are placeholders, and have to look like it. `LOG-...`
        # pastes as a truncated-but-plausible id and then fails the PREFIX-NNN
        # shape check with a message about an id the author never meant to
        # write (user-sim run 2, "Lower severity" list); `LOG-A-0NN` is the
        # spelling docs/design-log.md and docs/design/lifecycle.md already
        # show for this same nudge, and the trailing comment says what to
        # substitute -- the same `refdes new` posture of marking a blank
        # rather than filling it with something that looks finished.
        #
        # The two placeholders must NOT be the same string (PR #176 review):
        # `- id:` names the entry being written, `- item:` an *earlier* one,
        # and one placeholder used for both pastes as an entry citing itself.
        # Nothing catches that -- a self-citation resolves, so the build stays
        # clean and the mistake ships. Hence `0NN` for this entry, `0MM` for
        # the earlier one it turns on.
        print("\nConsider recording this in the design log, e.g.:")
        print("  - id: LOG-A-0NN  # placeholder: your log prefix, next free number")
        print(f"    date: {outcome.stamped_at[:10]}")
        print(f"    summary: Released {args.name} — sent to fab.")
        print("    citations:")
        print("      - item: LOG-A-0MM  # an EARLIER log entry this release turned on")
    return 0


def cmd_revision(args) -> int:
    return _run_stamp(args, kind="revision")


def cmd_release(args) -> int:
    return _run_stamp(args, kind="release")


def cmd_index(args) -> int:
    """Print the resolved project as one JSON document on stdout, rendering
    no HTML.

    Editor tooling needs the index on every save; rendering hundreds of HTML files
    each time would make that unusable. This does everything `check` does and
    prints the export instead of a report.
    """
    project, _stale = _load(args, require_ids=False)
    # stdout here is JSON for the VS Code extension, so the load's own writes
    # are said on stderr -- and `index`'s JSON carries the per-file warnings in
    # its `diagnostics` array, so the refused files need no second telling.
    _announce_load_writes(project, stream=sys.stderr, name_blocked=False)
    # A file that fails to parse is reported like everywhere else, but `index`
    # is the one command whose exit code is deliberately left alone: the VS
    # Code extension (editors/vscode/extension.js, refreshIndex) throws away
    # the whole index whenever this command exits non-zero, so a half-typed
    # YAML file mid-edit would blank the editor on every keystroke. Report on
    # stderr, keep the JSON on stdout, keep exiting 0.
    load_errors = project.errors
    for d in load_errors:
        print(str(d), file=sys.stderr)
    build_mod.build(project, seal_write=False, reseal=False)
    json.dump(
        render_mod.items_json(project),
        sys.stdout,
        indent=None if args.compact else 2,
        ensure_ascii=False,
        default=str,
    )
    sys.stdout.write("\n")
    return 0


def _item_tags(item) -> list[str]:
    """An item's tags, the strings only.

    A `tags:` entry is a plain string, and a mapping element is a load-time
    error the item is still listed under -- so this read decides what the
    listing *matches*, and `str()`ing the element put the dict's repr in the
    haystack: `ls --tag name` found `{'name': 'not-a-string', ...}`, and so
    did the free-text query (run-6a B6's residual, run-7 F16). An entry that
    is not a string is not a tag: it gets no match in `--tag` and none in
    the query, same as the item whose file failed to parse is not in the
    listing at all."""
    tags = item.fields.get("tags")
    if isinstance(tags, str):
        return [tags]
    if isinstance(tags, list):
        return [t for t in tags if isinstance(t, str)]
    return []


def cmd_ls(args) -> int:
    """A filterable, human-readable listing of existing items (finding 9).

    `index --compact` is the same data, but a whole-project JSON blob built
    for editor tooling -- unreadable without piping it through something
    else, and with no way to ask a narrow question. This is the CLI-native
    answer to "what already exists here", for everyone not using the VS
    Code extension: a quick check over SSH, a scripted query, or reviewing
    a PR diff and deciding what to reference.

    Free-text matches id, title, `tags:` *and* `former_ids:` -- tags: is
    `on_change: ignore` (freely re-tagged without invalidating anything
    downstream), which is what makes it the right place to invest in
    findability in the first place; the search has to actually reach it for
    that to matter. The id is in the haystack too, because the natural query
    right after `refdes id` prints one is the id itself.

    `former_ids:` earns its place in the haystack for the same reason: the
    premise of a recorded former id is that the retired one keeps turning up in
    external citations (schematics, review notes, commit messages), and "where
    did REQ-PWR-001 go?" has to be answerable by the command a person reaches
    for. Without this, the only answer was to read the whole `refdes audit`
    output (finding F3.2, in-prog-logs/keys-identity-recovery.txt).

    The listing carries a workspace column -- but only on a project that
    declares `workspaces:`, so a project without one sees the same bytes it
    saw before this column existed. Without it the `--workspace` filter below
    was the only way to find out that an item belonged to a workspace at all,
    which made the flag undiscoverable from the listing it filters.

    `--keys` adds the surrogate-key column (run-6b F2). A merge of items
    files needs composite `ID@key` pins -- a bare id anchors on the tip and
    collides -- and no human-facing output printed the key half: it was
    reachable only by scraping `refdes index`'s JSON payload. The flag is
    opt-in because the plain listing is something people and scripts parse,
    and the value is `item.key` read straight off the item, the same field
    the index prints as `items[].key` -- the listing never recomputes it.
    """
    project, _stale = _load(args, require_ids=False)
    _announce_load_writes(project)
    # `--workspace ''` is falsy, and the filter below reads a falsy flag as
    # "no filter": `ls --workspace $WS` with $WS unset listed the whole
    # project and exited 0, answering the query with a lie (docs PR #286).
    # Blank is not a name, so it is refused with check's named error rather
    # than run as a filter. Unknown *names* keep the query posture below
    # ("no items match", exit 0) -- that asymmetry with `check` is ls's
    # documented design for every filter.
    if args.workspace == "":
        project.error(
            "--workspace '' is not a workspace declared in refdes-project.yaml's "
            "workspaces: registry. An empty value filters nothing and is refused "
            "rather than silently listing everything; omit the flag to list "
            "every item."
        )
        for d in project.errors:
            print(str(d), file=sys.stderr)
        return 1
    # Items in a file that failed to parse are not in the listing and never
    # can be -- say so, and don't let the listing pass for a complete answer.
    load_errors = project.errors
    for d in load_errors:
        print(str(d), file=sys.stderr)
    build_mod.build(project, seal_write=False, reseal=False)

    query = " ".join(args.query).strip().lower()
    file_filter = args.file.replace("\\", "/") if args.file else None

    rows: list[tuple[Item, list[str]]] = []
    # A retired id that some item still records as live: {retired id: holders}.
    # Kept aside rather than shown as a hit, because a live item wins the id
    # outright -- see the note printed under the table.
    reused: dict[str, list[str]] = {}
    for item in sorted(project.local_items, key=lambda i: i.id):
        if args.type and item.type != args.type:
            continue
        if args.board and item.board != args.board:
            continue
        if args.workspace and item.workspace != args.workspace:
            continue
        if file_filter and item.source_file != file_filter:
            continue
        tags = _item_tags(item)
        if args.tag and not any(args.tag.lower() in t.lower() for t in tags):
            continue
        # Matched former ids, under exactly the substring/case rule the rest of
        # the query uses. Read off the item rather than `project.former_ids`,
        # which by design omits any entry that collides with a live id
        # (ids.collect_former_ids) -- and this row has to still *see* that
        # entry in order to report the reuse below.
        named = [old for old in item.former_ids if query and query in old.lower()]
        retired = [old for old in named if project.item_by_id(old) is None]
        for old in named:
            if old not in retired:
                reused.setdefault(old, []).append(item.id)
        if query:
            haystack = " ".join([item.id, item.title, *tags]).lower()
            if query not in haystack and not retired:
                continue
        rows.append((item, retired))

    if not rows:
        print("no items match")
        for old_id, holders in sorted(reused.items()):
            _print_reuse_note(old_id, holders)
        return 1 if load_errors else 0

    id_w = max(len(i.id) for i, _ in rows)
    type_w = max(len(i.type) for i, _ in rows)
    board_w = max((len(i.board) for i, _ in rows), default=0)
    # Workspaces get a column under the same condition boards do, for the same
    # reason: `workspaces.resolve` is a no-op without a `workspaces:` registry,
    # so a project that declares none has nothing to put in the column and
    # keeps byte-identical output (workspaces.py's module docstring promises
    # exactly that, and the board column above is the precedent).
    # `item.workspace` is the resolved value -- the same one `--workspace`
    # filters on -- and an item in no workspace has it "", printed as blank
    # padding rather than a placeholder, since "" is not a name `--workspace`
    # will ever match.
    ws_w = max((len(i.workspace) for i, _ in rows), default=0) if project.workspaces else 0
    # `--keys` is the opt-in surrogate-key column (run-6b F2): a merge needs
    # composite `ID@key` pins, and the key was printed by no human-facing
    # output at all, only by scraping `refdes index`'s JSON. The value is
    # `item.key` read straight off the item -- the exact same field the index
    # payload prints as `items[].key` (render.items_json) -- never a
    # recomputation. With the flag off, `key_w` is 0, `key_col` is "", and the
    # default bytes are untouched: people and scripts parse the plain listing.
    # An item with no minted key pads blank, the workspace column's style for
    # empties (no placeholder): the column is positional alignment, not a
    # report. A project where *no* row has a key gets no column at all, so
    # `--keys` there is byte-identical to the plain listing (the board/ws
    # zero-width rule).
    key_w = max((len(i.key) for i, _ in rows), default=0) if args.keys else 0
    for item, retired in rows:
        board_col = f"{item.board:<{board_w}}  " if board_w else ""
        ws_col = f"{item.workspace:<{ws_w}}  " if ws_w else ""
        key_col = f"{item.key:<{key_w}}  " if key_w else ""
        mark = f" (formerly {', '.join(retired)})" if retired else ""
        print(
            f"{item.id:<{id_w}}  {key_col}{item.type:<{type_w}}  "
            f"{ws_col}{board_col}{item.title}{mark}"
        )
    for old_id, holders in sorted(reused.items()):
        _print_reuse_note(old_id, holders)
    return 1 if load_errors else 0


def _print_reuse_note(retired_id: str, holders: list[str]) -> None:
    """Say who still records a live id as a former one, and what to do.

    A former id that has been reused is a build error (`former_ids:` may only
    name retired ids, ids.collect_former_ids), so the live item is what the
    listing answers with and the former holder is named here instead of being
    listed as though the query had found it. Without this the listing would
    silently read as though the retired id had simply never existed.
    """
    print(
        f"\nnote: {retired_id} is a live item's id again, so that item is "
        f"listed above; {', '.join(sorted(holders))} still records it as a "
        "former id, which 'refdes check' reports as an error -- former_ids: "
        "may only name retired ids."
    )


#: §6's sketch's checkbox column: the three authored states, and nothing else.
#: Derived rows render without any glyph -- they have no tickable state (§5
#: rule 2), which is exactly why they live in their own block. The mapping
#: lives in threads.py because the task pane (thread-workbench.md §7a,
#: W5a) prints the same glyphs: one spelling, two surfaces. It is a
#: `MappingProxyType` there, so this alias is a read-only view, not a second
#: handle that could mutate the pane's glyphs (PR #197 review C5).
_THREAD_GLYPHS = threads_mod.TASK_GLYPHS

# The thread surface's fixed wording, spelled once (owner decisions,
# 2026-10-11 fix round). `refdes work` (plan §H7 chunk C, stacked on
# `refdes thread`) renders the same blocks and reads these constants and
# helpers instead of re-spelling the strings -- two spellings of one line
# is exactly what this block exists to prevent.

#: The derived block's heading: self-closing said in plain words. The words
#: live in threads.py (`DERIVED_HEADING`) because the task pane renders the
#: same heading as a <summary>, without this command's trailing colon.
THREAD_DERIVED_HEADING = f"{threads_mod.DERIVED_HEADING}:"

#: The derived block's small per-kind headings (owner decision, 2026-10-11):
#: the block is grouped under one heading per kind that has rows, and a row
#: inside its group drops the kind column -- the heading names it. Both
#: commands render through `cli._derived_lines`, and the kinds appear in the
#: ONE order. Spelled once in `threads.DERIVED_GROUP_HEADINGS`, which IS the
#: order (the table's insertion order); this name stays as the cli-side
#: handle. (PR #197 NOTE dedupe: #194 and W5a met with two spellings, and
#: the table won -- the pane groups by the very same object.)
THREAD_DERIVED_GROUP_HEADINGS = threads_mod.DERIVED_GROUP_HEADINGS

#: The store-failure sentence's subject, spelled once per command so the
#: text warning and the --json `diagnostics` payload can never diverge.
THREAD_STORE_SUBJECT = "the thread's captured lines"
WORK_STORE_SUBJECT = "the worklist's captured lines"

#: The capture line's prefix.
THREAD_CAPTURE_PREFIX = "Snapshot Captured:"

#: Plain wording for every capture kind the store's capture index can hold
#: (history's `_CAPTURE_KINDS`: `followed`, `followed-corrected`, and an
#: explicit `refdes history capture`'s `captured`). When the store also
#: holds an `occurred_at` -- only ever the hand-captured kind -- it is
#: appended after a comma inside the parentheses.
THREAD_CAPTURE_KIND_WORDS = {
    "followed": "followed by later entry",
    "followed-corrected": "followed by later entry, correcting an earlier link",
    "captured": "captured by hand",
}


def _thread_capture_line(capture: dict) -> str:
    """One capture line: what the store holds about one member, in the
    owner's plain words. The `kind` word says why the snapshot exists; a
    time prints only when the store actually records one (H2 writes no
    clock on the two `followed` kinds)."""
    kind = str(capture["kind"])
    wording = THREAD_CAPTURE_KIND_WORDS.get(kind, kind)
    if capture["occurred_at"]:
        wording += f", {capture['occurred_at']}"
    return f"{THREAD_CAPTURE_PREFIX} {capture['entry']} ({wording})"


def _thread_age_suffix(row: dict, as_of, date_format: str) -> str:
    """§5 rule 3's age line as `refdes thread` prints it: the whole wording
    is composed once in `threads.age_suffix` (PR #197 review P2, the same
    posture as B3's `verdict_line`, shared with the task pane); this wrapper
    only prepends the row's separator, so a run without --as-of stays
    byte-identical whatever the wall clock says."""
    suffix = threads_mod.age_suffix(row, as_of, date_format)
    return f"  {suffix}" if suffix else ""


def _thread_header(view: dict, keys: dict[str, str] | None = None) -> str:
    """The thread's own header line, spelled once for `refdes thread` and
    `refdes work`: a one-tip thread prints its chain, a forked thread names
    every tip (and there is no thread-level status to print -- §5 rule 5).
    `keys` (run-6b F2, `thread --keys`) renders each label in the composite
    `ID@key` form -- exactly the pin a merge of items files needs, printed
    once for the whole thread. A label with no minted key, and an id-less
    entry whose label already *is* its key, print plain. With `keys` None
    (`refdes work`, which has no such flag) the bytes are the plain header."""
    def pin(label: str) -> str:
        key = keys.get(label) if keys else None
        return f"{label}@{key}" if key and key != label else label

    if view["forked"]:
        return (
            f"Thread: {pin(view['ref'])}  "
            f"(forked: tips {', '.join(pin(t) for t in view['tips'])})"
        )
    return f"Thread: {' -> '.join(pin(e) for e in view['entries'])}  (one tip)"


def _task_row_lines(rows: list[dict], as_of, date_format: str) -> list[str]:
    """The authored task rows, spelled once for both commands so a task row
    never reads differently in the two (§5's binding rules fix the
    *structure*; the two commands owe the reader the same task line).
    Numbering restarts at 1 for the given rows, so a caller lists a tip's
    full block or (in `work`) just its open rows and each is numbered
    within. `id`/`text` may be explicitly null in the authored YAML
    (validation owns the error) -- `or` renders those as `?`/empty rather
    than printing the literal "None"."""
    out = []
    for number, row in enumerate(rows, start=1):
        glyph = _THREAD_GLYPHS.get(
            row.get("state"), threads_mod.TASK_GLYPH_UNKNOWN
        )
        age = (
            _thread_age_suffix(row, as_of, date_format)
            if row.get("state") == "open"
            else ""
        )
        out.append(
            f"  {number}. {glyph} {row.get('id') or '?'}  {row.get('text') or ''}{age}"
        )
    return out


def _verdict_line(verdict: dict, open_rows: list[dict]) -> str:
    """One folded verdict as a line, spelled once for both commands: the
    whole line is composed in `threads.verdict_line` (PR #197 review B3 --
    the wrapper and its suffix are one spelling, shared with the task pane).
    `open_rows` is that tip's open tasks (already the empty list when there
    are none)."""
    return threads_mod.verdict_line(verdict, len(open_rows))


#: The right-hand column of a derived row is spelled once in
#: `threads.derived_detail` (PR #197 review P2, the same posture as B3's
#: `verdict_line`), used by both commands and by the task pane; aliased
#: here so the block renderer below and any existing callers keep one name.
_derived_detail = threads_mod.derived_detail


def _derived_heading(kind: str) -> str:
    try:
        return THREAD_DERIVED_GROUP_HEADINGS[kind]
    except KeyError:
        raise ValueError(threads_mod.unknown_derived_kind_message(kind)) from None


def _derived_lines(rows: list[dict]) -> list[str]:
    """The derived block's body, spelled once for both commands: a small
    heading per kind that has rows (owner decision, 2026-10-11), each row
    printed under its kind's heading as `ref  detail` — no kind column
    (the heading names it), no number and no checkbox (§5 rules 1/2 -- a
    derived row has nothing to tick). Only kinds with rows print; when no
    kind has any, `(none)` rather than nothing (the group's presence is
    part of the two-groups structure, not a report of findings). The rows
    arrive sorted by `threads._KIND_ORDER` then ref from both producers,
    so the groups appear in that one order and rows within a kind in ref
    order."""
    if not rows:
        return ["  (none)"]
    out: list[str] = []
    current: str | None = None
    for row in rows:
        if row["kind"] != current:
            current = row["kind"]
            out.append(f"  {_derived_heading(current)}:")
        out.append(f"    {row['ref']}  {_derived_detail(row)}")
    return out


def _store_failure_message(subject: str, store_error: str) -> str:
    """The one sentence naming what an unreadable capture store hides, spelled
    once for `refdes thread`'s text warning and both commands' --json
    `diagnostics` payloads (review #194 W2)."""
    return f"{subject} may be missing: {store_error}"


def _store_failure_diagnostics(subject: str, store_error: str) -> list[dict]:
    """The store-failure `diagnostics` payload, in the index payload's entry
    shape, spelled once for both commands' --json doors (review #194 W2)."""
    return [
        {
            "level": "warning",
            "message": _store_failure_message(subject, store_error),
            "file": None,
            "line": None,
            "item": None,
        }
    ]


def _thread_entry_keys(project, labels: list[str]) -> dict[str, str]:
    """Label -> surrogate key, for the labels a thread view prints. The value
    is `item.key` read straight off the item -- the exact field the index
    payload prints as `items[].key` (render.items_json) -- never a
    recomputation. A label whose item has no minted key is absent, so each
    caller renders "no key" in its own form (null in JSON, plain text in the
    header). Labels are looked up with `item_by_ref` because an id-less
    entry's label *is* its key (threads.entry_label)."""
    keys: dict[str, str] = {}
    for label in labels:
        item = project.item_by_ref(label)
        if item is not None and item.key:
            keys[label] = item.key
    return keys


def _thread_json_entries(view: dict, keys: dict[str, str]) -> list[dict]:
    """The --json projection's entries as objects: the label the projection
    prints, plus that entry's `key` (null when it has none) -- run-6b F2, so
    a merge's composite `ID@key` pins are readable from the thread itself
    instead of by scraping the index payload. The shared projection keeps its
    string labels: the index payload's `threads[].entries` and the task pane
    read that one answer, and this changes no consumer's entry shape -- it is
    `thread --json`'s own door gaining the key half."""
    return [{"entry": label, "key": keys.get(label)} for label in view["entries"]]


def cmd_thread(args) -> int:
    """One thread's view: tip, capture line, tasks with age, derived rows.

    The thread *view* of living-notes.md §6 as a command: the query service
    is `threads.threads_projection` -- the same single answer the index
    payload and the VS Code hover read -- and this command renders one entry
    of it, so it cannot disagree with `refdes index` about the fold, the tips
    or the derived rows (a client "must not reconstruct the chain itself").
    It reads: the load's own key-minting is the only writing, and the build
    runs `seal_write=False` like `index`/`ls`.

    Any entry on the thread is a valid argument (an id-less continuation's
    key works the same way `item_by_ref` resolves it); it resolves to *its*
    thread. Two separate labelled groups with separate numbering (§5 rule 1:
    the derived rows carry no numbers at all, and never sort into the
    authors' list), absolute ages without --as-of (rule 3), the folded
    verdict printed with its tip's tasks rather than alone (rule 4), and on
    a fork one labelled block per open tip with no single current status
    anywhere (rule 4's fork half).

    Keys (run-6b F2): `--json`'s entries are objects carrying each entry's
    `key` (null when there is none), so a merge's composite `ID@key` pins
    are readable from the thread itself. The text view prints keys only under
    `--keys`, on its one header line and nowhere else -- the chain/tips
    line is already a run of labels, so the composite form drops into it
    without touching the layout of the blocks below (and `refdes work`,
    which shares the header composer, has no such flag and keeps the plain
    bytes).
    """
    project, _stale = _load(args, require_ids=False)
    # The load's own writes go to stderr, not stdout: like `index`, this
    # command's stdout is its answer (--json's object, or the view itself),
    # and a "(minted N key(s) while loading)" line printed ahead of it
    # breaks `thread ... --json | jq` on every cold project. `name_blocked`
    # stays True because --thread has no diagnostics payload to carry the
    # refused files (the JSON gains its `diagnostics` array only when the
    # history store itself refused); `index` can pass False precisely
    # because its payload already names them.
    _announce_load_writes(project, stream=sys.stderr)
    load_errors = project.errors
    for d in load_errors:
        print(str(d), file=sys.stderr)
    as_of = None
    if args.as_of is not None:
        if args.json:
            # --as-of is a rendering option; --json is the projection itself,
            # which is deliberately clock-free (§5 rule 3). Refuse the
            # combination instead of silently ignoring the flag.
            print(
                "error: --as-of renders relative ages in the text output; "
                "--json prints the thread projection, which carries absolute "
                "dates only -- the two cannot combine",
                file=sys.stderr,
            )
            return 2
        try:
            as_of = dates_mod.parse_date(args.as_of, project.date_format)
        except ValueError as exc:
            print(f"error: --as-of {args.as_of!r}: {exc}", file=sys.stderr)
            return 2
    item = project.item_by_ref(args.ref)
    if item is None:
        print(
            f"error: no item {args.ref!r} in this project "
            "(looked up by display id, then surrogate key)",
            file=sys.stderr,
        )
        return 2
    build_mod.build(project, seal_write=False, reseal=False)
    label = threads_mod.entry_label(item)
    # One read of the capture store for the whole run (threads_projection
    # takes the index it returns), and its failure kept in hand: the
    # projection stays silent by design, so this command is the one that
    # has to say so -- the capture lines would otherwise vanish with no
    # trace (review B3).
    captures, store_error = threads_mod.capture_facts(project)
    views = threads_mod.threads_projection(project, captures=captures)
    view = next((v for v in views if label in v["entries"]), None)
    if view is None:
        print(
            f"error: {label} is not part of a thread (no follows: edge "
            "either way) -- refdes thread shows a thread's tip, tasks and "
            "derived rows",
            file=sys.stderr,
        )
        return 2
    if args.json:
        if store_error is not None:
            # Same entry shape as the index payload's `diagnostics`, so a
            # consumer that reads both doors sees the same warning shape.
            view["diagnostics"] = _store_failure_diagnostics(THREAD_STORE_SUBJECT, store_error)
        # Every entry carries its `key` (null when there is none) -- the
        # per-entry half of run-6b F2; see `_thread_json_entries`.
        payload = {
            **view,
            "entries": _thread_json_entries(view, _thread_entry_keys(project, view["entries"])),
        }
        json.dump(payload, sys.stdout, indent=2, ensure_ascii=False, default=str)
        sys.stdout.write("\n")
        return 1 if load_errors else 0
    if store_error is not None:
        print(
            f"warning: {_store_failure_message(THREAD_STORE_SUBJECT, store_error)}",
            file=sys.stderr,
        )

    print(
        _thread_header(
            view,
            _thread_entry_keys(project, view["entries"]) if args.keys else None,
        )
    )
    for cap in view["captured"]:
        print(_thread_capture_line(cap))
    single = not view["forked"]
    for branch in view["branches"]:
        print()
        date = f"  {branch['date']}" if branch["date"] else ""
        print(f"Tip: {branch['tip']}{date}  {branch['summary']}")
        verdict = branch["verdict"]
        if verdict is not None:
            open_rows = [
                row for row in (branch["tasks"]["rows"] or [])
                if row.get("state") == "open"
            ]
            print(_verdict_line(verdict, open_rows))
        heading = threads_mod.task_heading(branch["tip"], single_tip=single)
        tasks = branch["tasks"]
        if tasks["state"] == "ambiguous":
            print(f"{heading} {threads_mod.TASK_POSTURE_AMBIGUOUS}")
        elif tasks["state"] == "undeclared":
            print(f"{heading} {threads_mod.TASK_POSTURE_UNDECLARED}")
        elif tasks["state"] == "cleared":
            print(
                f"{heading} {threads_mod.task_posture_cleared(tasks['declared_by'])}"
            )
        else:
            malformed = tasks.get("malformed")
            note = (
                f" {threads_mod.task_malformed_note(malformed)}" if malformed else ""
            )
            print(f"{heading}{note}" if note else heading)
            for line in _task_row_lines(tasks["rows"], as_of, project.date_format):
                print(line)
    print()
    print(THREAD_DERIVED_HEADING)
    for line in _derived_lines(view["derived"]):
        print(line)
    return 1 if load_errors else 0


def _work_authored_blocks(views: list[dict], as_of, date_format: str) -> list[list[str]]:
    """The authored group of `refdes work`: one block per thread that has any
    open task, reusing `refdes thread`'s header, verdict line and task rows
    (all spelled once in the helpers above).

    It is a *worklist*, so a tip with no open task contributes no block; a tip
    whose own task fold refused still prints its `task reconciliation required`
    line (the author's error, not silently dropped, and there is no list to
    show for it). A `concluding` verdict prints directly above its tip's open
    tasks (rule 4, via the shared `_verdict_line`) — never a verdict alone,
    and the verdict check runs even when the task fold itself refused: the two
    folds are independent (threads._thread_view computes them separately), a
    concluding fold earns no derived row, and dropping the verdict line there
    would hide it from this command entirely (review #194 R1). On a fork the
    shared header names every tip and each tip gets its own block; no
    thread-level status line is ever printed (rule 5)."""
    blocks: list[list[str]] = []
    for view in views:
        single = not view["forked"]
        lines: list[str] | None = None
        for branch in view["branches"]:
            tasks = branch["tasks"]
            state = tasks["state"]
            if state == "ambiguous":
                open_rows: list[dict] = []
            else:
                open_rows = [row for row in (tasks["rows"] or []) if row.get("state") == "open"]
                if not open_rows:
                    continue
            if lines is None:
                lines = [_thread_header(view)]
            heading = threads_mod.task_heading(branch["tip"], single_tip=single)
            verdict = branch["verdict"]
            if verdict is not None and (
                verdict["state"] == threads_mod.VERDICT_CONFLICTING or verdict["concluding"]
            ):
                lines.append(_verdict_line(verdict, open_rows))
            if state == "ambiguous":
                lines.append(f"{heading} {threads_mod.TASK_POSTURE_AMBIGUOUS}")
                continue
            # Same dropped-row note `refdes thread` rides on the heading
            # (review #194 r3 c3): the rows are `build.validate_items`'s
            # report, and a worklist that silently shows 1 of 2 declared
            # rows hides an authoring error from the one command an author
            # runs to see what is left.
            malformed = tasks.get("malformed")
            note = (
                f" {threads_mod.task_malformed_note(malformed)}" if malformed else ""
            )
            lines.append(f"{heading}{note}" if note else heading)
            lines.extend(_task_row_lines(open_rows, as_of, date_format))
        if lines is not None:
            blocks.append(lines)
    return blocks


def cmd_work(args) -> int:
    """The project-wide worklist: every thread tip's open authored tasks, then
    one labelled, self-closing derived block of every gap `refdes work` can
    produce offline.

    §5's "Generated worklist" as a command. The thread half is the same
    `threads_projection` answer `refdes thread` renders and the index carries;
    the derived half is `threads.project_derived` — the exact per-item rows the
    per-thread block reads, computed once over the whole project, plus the
    proposed/on-hold verdict and fork rows read from the projection. The command
    computes no fold, coverage stage, or check of its own. It never touches the
    network: remote citation drift is `citations.refresh` under `check --refresh`
    alone, so it is deliberately absent (§5's table names it as the one
    networked row). Writes nothing of its own; on a never-opened project the
    load itself writes, and this command's cold run is a normal load: key
    minting and reference expansion in `items/`, the first capture of each new
    `follows:` edge into `.refdes/history/`, and the regenerated
    `.refdes/schema.json`. The build runs `seal_write=False` like
    `index`/`ls`/`thread`.

    The two groups (§5 rule 1) print as separate blocks with separate numbering:
    the authored open tasks numbered per tip, the derived rows unnumbered with
    nothing to tick and never written back. Every open task prints its declaring
    entry and date (§5 rule 3), a relative span appearing only under `--as-of`
    so the bytes never depend on the wall clock; a `concluding` verdict prints
    with its tip's open tasks (rule 4); a fork prints one block per tip and no
    single current status (rule 5). This is a read/list command, not a gate (H8
    is the gate), so a non-empty worklist exits 0.
    """
    project, _stale = _load(args, require_ids=False)
    # The load's own writes go to stderr, not stdout, like `thread` after its
    # fix round: this command's stdout is its answer (--json's object, or the
    # listing itself), and a "(minted N key(s) while loading)" line printed
    # ahead of it breaks `work --json | jq` on every cold project.
    # `name_blocked` stays True because the worklist payload carries the
    # capture-store failure's `diagnostics` entry only, not the load's refused
    # files, so the summary line is still the one place they could be said.
    _announce_load_writes(project, stream=sys.stderr)
    load_errors = project.errors
    for d in load_errors:
        print(str(d), file=sys.stderr)
    as_of = None
    if args.as_of is not None:
        if args.json:
            # --as-of is a rendering option; --json is the clock-free
            # projection (§5 rule 3). Refuse the combination rather than
            # silently ignore it.
            print(
                "error: --as-of renders relative ages in the text output; "
                "--json prints the worklist projection, which carries absolute "
                "dates only -- the two cannot combine",
                file=sys.stderr,
            )
            return 2
        try:
            as_of = dates_mod.parse_date(args.as_of, project.date_format)
        except ValueError as exc:
            print(f"error: --as-of {args.as_of!r}: {exc}", file=sys.stderr)
            return 2
    build_mod.build(project, seal_write=False, reseal=False)
    # One read of the capture store for the whole run (like `thread`'s B3
    # fix): the projection stays silent by design, so this command is the
    # surface that has to say so when the capture lines would vanish.
    captures, store_error = threads_mod.capture_facts(project)
    work = threads_mod.work_projection(project, captures=captures)
    if args.json:
        if store_error is not None:
            # Same entry shape as the index payload's `diagnostics` (and
            # `thread --json`'s), so a consumer that reads every door sees
            # the same warning shape. The text worklist needs no sentence
            # of its own: it prints no capture lines at all, so the store
            # failure only ever degrades the `threads` half carried here.
            work["diagnostics"] = _store_failure_diagnostics(WORK_STORE_SUBJECT, store_error)
        json.dump(work, sys.stdout, indent=2, ensure_ascii=False, default=str)
        sys.stdout.write("\n")
        return 1 if load_errors else 0

    print("Worklist:")
    blocks = _work_authored_blocks(work["threads"], as_of, project.date_format)
    if not blocks:
        print("  (no open tasks authored)")
    else:
        for block in blocks:
            print()
            for line in block:
                print(line)
    print()
    print(THREAD_DERIVED_HEADING)
    for line in _derived_lines(work["derived"]):
        print(line)
    return 1 if load_errors else 0


def cmd_id(args) -> int:
    if args.no_write:
        args.dry_run = True  # --no-write: report the allocation, write nothing
    project, _stale = _load(args, require_ids=False)
    # Loading mints every missing key and expands bare link targets on disk
    # (docs/design/keys.md §2), so on a project whose keys don't exist yet
    # this command rewrites item files while reporting that nothing is
    # missing. Name what it wrote, ahead of the verdict that made the silence
    # surprising. `load_writes` stays empty under --no-write/--dry-run and in
    # the steady state, so both keep printing exactly what they printed before.
    _announce_load_writes(project)
    # Nothing pending is only the honest answer when every file loaded: an
    # item in a file that failed to parse is not in project.pending either,
    # so "no items are missing an id" would be a claim about files this run
    # never saw. Report the load errors and fail instead of reassuring.
    load_errors = project.errors
    for d in load_errors:
        print(str(d), file=sys.stderr)
    # docs/design/log-entry-ids.md §2: continuations mint at load, which a
    # dry run skips -- so the dry run previews them, numbered first (the
    # load's mint precedes allocation, and the shared `marks` dict carries
    # those numbers into the pending plan below exactly as the load's
    # reparse makes them visible for real).
    planned_continuations = []
    marks = None
    if args.dry_run:
        marks = ids_mod.high_water(project, ids_mod.load_ledger(project))
        planned_continuations = ids_mod.plan_continuation_ids(project, marks=marks)

    def _print_continuation_preview() -> None:
        for item, new_id in planned_continuations:
            print(f"would mint {new_id}  ({item.source_file}:{item.source_line}) {item.title}")
        print(f"would mint {len(planned_continuations)} continuation id(s)")

    if not project.pending:
        if load_errors:
            print(
                f"ids could not be checked in {len(load_errors)} file(s) that "
                "failed to load"
            )
            return 1
        if planned_continuations:
            _print_continuation_preview()
            return 0
        print("no items are missing an id")
        return 0

    assignments = ids_mod.allocate(project, dry_run=args.dry_run, marks=marks)
    verb = "would allocate" if args.dry_run else "allocated"
    if planned_continuations:
        _print_continuation_preview()
    for item, new_id in assignments:
        print(f"{verb} {new_id}  ({item.source_file}:{item.source_line}) {item.title}")
    print(f"{verb} {len(assignments)} id(s)")
    # A numeric-hint collision (finding 8 Part 1) or a write-back refusal is
    # reported via project.error() inside allocate() itself, not raised --
    # surface it here rather than let a partial "allocated 0 id(s)" pass
    # for success with no explanation. Only what allocate() added: the load
    # errors were already printed above, and project.errors is cumulative, so
    # printing the whole list here printed each of them a second time
    # (DIAG-WORD-006).
    for d in project.errors[len(load_errors):]:
        print(str(d), file=sys.stderr)
    return 1 if project.errors else 0


def cmd_fetch(args) -> int:
    """The only command that touches the network. Pins and optionally keeps local copies."""
    if args.no_write:
        return _refuse_no_write(
            "fetch", "the .refdes/citations.yaml lockfile and .refdes/copies/"
        )
    project, _stale = _load(args, require_ids=False)
    _announce_load_writes(project)
    # Read the lockfile before anything else, and refuse on one that cannot be
    # read. `fetch` is a writer of this file: it rewrites the whole lockfile
    # from the records it fetched, so going ahead on a lockfile it could not
    # parse would replace every pin it could not read with a fresh one --
    # turning a merge nobody has finished resolving into a merge nobody has, with
    # the losing side's provenance gone and nothing in the tree to say so. The
    # file is left byte-identical, which is the point: a lockfile a person has
    # to fix by hand must survive every attempt to run the tool that would help.
    # Exit 1, the code this command's other three refusals use: this is the
    # project's state being unusable, not a configuration error of the kind the
    # exit-2 rows name.
    try:
        records = citations_mod.load_lockfile(project)
    except citations_mod.LockfileError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    # Pre-rename `vendor:`-era artifacts are not read by anything any more --
    # say so here too, not just at build/check time, so `refdes fetch` cannot
    # look clean while the project's old copies and lockfile keys sit stranded.
    for _severity, message in citations_mod.legacy_notices(project, records):
        print(f"warning: {message}", file=sys.stderr)
    # A file that fails to parse is a load error, not a fetch failure -- but
    # it is still a failure: every citation in that file was never loaded,
    # so fetching cannot have processed it. Report the load errors (the same
    # `ERROR  file:line` form check/_report use) and still pin what did load,
    # then exit 1 for the run as a whole.
    load_errors = project.errors
    for d in load_errors:
        print(str(d), file=sys.stderr)
    try:
        results = citations_mod.fetch_all(
            project, item_id=args.item, path=args.path, update=args.update
        )
    except citations_mod.CitationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    failed = 0
    for r in results:
        if r.error:
            failed += 1
            print(f"FAILED  {r.path}  {r.error}", file=sys.stderr)
            continue
        if r.source_errors and not r.sha256:
            # The pin was NOT written: a source() key could not be extracted,
            # so the path's previous record (if any) is exactly as it was.
            for source_error in r.source_errors:
                failed += 1
                print(f"FAILED  {source_error}", file=sys.stderr)
            continue
        verb = "skipped" if r.skipped else "fetched"
        # The word has to be true of the bytes on disk now, not only of what
        # the lockfile claims -- the same rule `audit`'s pin column learned in
        # PR 140 (`cache_missing` prints `no copy`, not `kept`). A skipped
        # path copies `kept_copy` straight from the lockfile, so a kept pin
        # whose blob was deleted would print `kept` here while `audit` on the
        # very next line of the same docs calls it `no copy` -- and `skipped
        # ... kept` is exactly the lie that makes the documented remedy (plain
        # `refdes fetch --path <path>`, since a pinned path is skipped without
        # `--update`) look broken.
        if r.kept_copy and not os.path.isfile(
            citations_mod.kept_copy_path(project, r.sha256, r.path)
        ):
            kept = "no copy"
        else:
            kept = "kept" if r.kept_copy else "hash-only"
        print(f"{verb:8} {r.path}  sha256={r.sha256[:12]}...  {kept}")
        for key, value in sorted(r.source_values.items()):
            if not any(c.startswith(f"{r.path}: {key}: ") for c in r.source_changes):
                print(f"         extracted {r.path} {key} = {value}")
        for change in r.source_changes:
            print(f"         source value changed  {change}")
        for note in r.source_notes:
            print(f"         source: {note}")
        for dropped in r.source_dropped:
            # Informational, like `source_notes`: the key left because no
            # `source()` span references it -- the record's documented shape.
            # Named so a hand-inserted key is never lost in silence.
            print(
                f"         source: dropped {dropped} "
                "(no source() span references it any more)"
            )
        for warning in r.source_warnings:
            print(f"WARNING  {warning}", file=sys.stderr)
        for warning in r.page_warnings:
            print(f"WARNING  {warning}", file=sys.stderr)
        for warning in r.size_warnings:
            # A big download is not a failed one: the pin landed, and this line
            # is the whole of the consequence, so it must not reach `failed`.
            print(f"WARNING  {warning}", file=sys.stderr)
        for source_error in r.source_errors:
            failed += 1
            print(f"FAILED  {source_error}", file=sys.stderr)
        for section, page in sorted(r.sections.items()):
            print(f"         section {section!r} -> page {page}")
        # The pin succeeded but the outline lookup did not: report it as its own
        # failure, so a citation whose `section:` silently went unresolved can
        # never look like a clean fetch.
        for section_error in r.section_errors:
            failed += 1
            print(f"FAILED  {section_error}", file=sys.stderr)
    summary = f"{len(results)} citation(s) processed, {failed} failed"
    if load_errors:
        summary += (
            f"; {len(load_errors)} load error(s) -- citations in files "
            "that failed to load were not processed"
        )
    print(summary)
    return 1 if (failed or load_errors) else 0


def _print_baseline_diff(diff) -> None:
    changed = ", ".join(diff.changed)
    print(f"  changed   {len(diff.changed)}" + (f"   {changed}" if changed else ""))
    for item_id, lines in diff.moved_refs.items():
        for line in lines:
            print(f"    {item_id} -- {line}")
    for item_id in diff.stale_arithmetic:
        print(f"    {item_id} -- stale arithmetic: status changed, calc block did not")
    if diff.uncomparable:
        uncomparable = ", ".join(diff.uncomparable)
        print(f"  uncomparable {len(diff.uncomparable)}   {uncomparable}")
        print(
            "    older-format entries whose stored hash can't be checked against the current"
            " definition --\n    not counted as changed; review the content, then stamp a new baseline"
        )
    added = ", ".join(diff.added)
    print(f"  added     {len(diff.added)}" + (f"   {added}" if added else ""))
    print(f"  removed   {len(diff.removed)}")
    for item_id, item_type, title in diff.removed:
        print(f"    {item_id} ({item_type}) {title!r} — no longer in the project")
    print(f"  relabelled {len(diff.relabelled)}")
    for old_id, new_id, key in diff.relabelled:
        print(f"    {old_id} -> {new_id}   ({key})")
    print(f"  ({diff.unchanged_count} unchanged)")


def cmd_audit(args) -> int:
    """Suppression is allowed; invisible suppression is not."""
    project, _stale = _load(args, require_ids=False)
    _announce_load_writes(project)
    # `audit` prints no project diagnostics of its own -- its whole output is
    # the report below -- so a write refused partway through that report (the
    # baseline hash-format rewrite, which only happens once a baseline is
    # older than the current hash definition) has no other way to reach the
    # user. Re-announce from here on at the end, or it would be the one
    # refusal in the tool that nobody is told about.
    announced = len(project.load_writes.blocked)
    # An audit of a project whose files didn't all load is an incomplete
    # audit, and silence about that is exactly what an audit exists to
    # prevent. The report still comes out for what did load; the run fails.
    load_errors = project.errors
    for d in load_errors:
        print(str(d), file=sys.stderr)
    build_mod.build(project)
    # The same rule as the load errors above, one step later, and over the ones
    # the build just added -- the load errors are still in `project.errors`, so
    # leaving them out of this list is what keeps them from being printed twice.
    # A diagnostic with no `item_id` is about a project-wide file rather than an
    # item, so no section of this report can speak for it -- and this report's
    # sections speak by omission: with an unreadable `.refdes/citations.yaml`,
    # `verify()` populates no `item.citations`, so the "Citations:" section below
    # would print nothing at all rather than print a pin it does not have. An
    # audit that silently drops a section it could not produce is the thing an
    # audit exists to prevent, so say so and fail, exactly as for a file that did
    # not load. Item-level errors are left alone: `refdes check` reports those,
    # and this report's own sections can partly speak for them.
    project_wide = [
        d for d in project.errors if d.item_id is None and d not in load_errors
    ]
    for d in project_wide:
        print(str(d), file=sys.stderr)
    historical_key_infos = keys_mod.audit_historical_baselines(project)

    print("Schema fields not tracked as 'invalidate':")
    any_schema = False
    for tname, spec in sorted(project.types.items()):
        muted = [f for f in spec.fields.values() if f.on_change != INVALIDATE]
        if not muted:
            continue
        any_schema = True
        print(f"  {tname}")
        for f in sorted(muted, key=lambda f: f.name):
            print(f"    {f.name:<16} {f.on_change}")
    if not any_schema:
        print("  (none)")

    print("\nItem-level overrides:")
    any_item = False
    for item in sorted(project.items.values(), key=lambda i: i.id):
        if not item.on_change_override:
            continue
        any_item = True
        reason = item.on_change_override.get("reason", "NO REASON GIVEN")
        # The spelling the file carries (#196 review): on a pre-v3 pin the
        # schema section above prints `log`, so an override printed as the
        # canonical `timeline` read as a *different* mode in one report. The
        # authored spelling wins; the canonical mode is the fallback for
        # overrides that were never canonicalised, and the pre-v3 canonical
        # mode is `timeline` when the mapping form recorded no canonical key
        # (a v3-style item under a v3 pin keeps its canonical `mode`).
        authored = item.on_change_override.get("authored_modes") or {}
        if item.on_change_override.get("mode") or authored.get("mode"):
            mode = authored.get("mode") or item.on_change_override["mode"]
            print(f"  {item.id:<14} whole item -> {mode}  — {reason}")
        authored_fields = authored.get("fields") or {}
        for fname, mode in (item.on_change_override.get("fields") or {}).items():
            print(
                f"  {item.id:<14} {fname} -> {authored_fields.get(fname) or mode}  — {reason}"
            )
    if not any_item:
        print("  (none)")

    print("\nAppend-only entries edited after sealing:")
    resealed = seal_mod.resealed_ids(project)
    if resealed:
        for entry_id in resealed:
            # A history-backed type's seal record is a legacy-seal marker, not
            # a lock (living-notes plan §H5): still reported, and said so.
            item = project.item_by_id(entry_id)
            legacy = item is not None and seal_mod.history_backed(project, item.type)
            note = (
                "  (legacy seal: recorded hash only; original content was not captured)"
                if legacy else ""
            )
            print(f"  {entry_id}{note}")
    else:
        print("  (none)")

    # The sibling section §H5 adds: the history-backed replacement for the
    # one above. The same finding `check`/`build` warn about, read-only.
    print("\nEntries edited after captured:")
    try:
        edited = history_mod.edited_after_captured(project)
    except (history_mod.HistoryError, OSError) as exc:
        print(f"  (not checked: the history store could not be read -- {exc})")
    else:
        if edited:
            for finding in edited:
                label = finding.item.id or finding.item.key
                print(f"  {label}  ({finding.event['kind']} event {finding.event['id']})")
        else:
            print("  (none)")

    print("\nAccepted append-only reseals (durable history):")
    history = seal_mod.reseal_history(project)
    if history:
        for board, event in history:
            # An absent board is left out, the way every other section of
            # this report leaves it out ("Board moves ...", "— board: ...")
            # -- none of them name the absence. A declared board still
            # shows, in the bracketed qualifier form a diagnostic uses for a
            # scope.
            where = f" [{board}]" if board else ""
            print(f"  {event['id']}{where} {event['occurred_at']} {event['action']}")
            if event.get("key"):
                print(f"    item key {event['key']}")
            print(f"    was {event['old_hash']}, now {event['new_hash'] or '(removed)'}")
        # The key earns its line: the event's id is the label as it stood when
        # the event happened, so a rename splits one item's history across two
        # ids and the key is the only field that ties them back together. It is
        # a user-facing value elsewhere (`refdes keys restore ID@KEY`,
        # `audit`'s own relabelled lines), so it is labelled rather than dropped.
        if any(event.get("key") for _board, event in history):
            print(
                "  (the key is the item's own surrogate key: it does not change when\n"
                "   the item is renamed, where the id above is the label as it stood)"
            )
    else:
        print("  (none)")

    # Informational only -- issue #6, finding 10 part 2's narrower half. Not
    # a warning or an error anywhere else: an id going missing from the
    # ledger's perspective is the ordinary shape of deleting an item, not a
    # defect. See ids.orphaned_allocations()'s own docstring for exactly
    # what this does and does not catch -- in particular, it is NOT a fix
    # for hand-typed id reuse after deletion; it only catches the moment
    # between deletion and any later re-typing of the same id, if audit
    # happens to run during that window.
    orphaned = ids_mod.orphaned_allocations(project)
    print("\nLedger entries with no live item and no former_ids: explaining them:")
    if orphaned:
        for entry_id in orphaned:
            print(f"  {entry_id}")
        print(
            "  (deleted on purpose? nothing to do. renamed without recording\n"
            "   former_ids:? worth adding. reused by a different item typed\n"
            "   with this exact id? this list can't tell -- see finding 10\n"
            "   part 2, docs/design/keys.md.)"
        )
    else:
        print("  (none)")

    # "draft" is the state a project is in when nothing below has been
    # stamped -- not a command, nothing to run, so this is where that state
    # actually becomes visible (docs/design/lifecycle.md). `check`/`build`
    # stay exactly as permissive as they always were.
    baselines = lifecycle_mod.list_baselines(project)
    latest_any = lifecycle_mod.latest(baselines)
    latest_release = lifecycle_mod.latest(baselines, kind="release")
    print("\nBaselines:")
    if not baselines:
        print("  (none stamped yet -- project is in draft)")
    else:
        print(f"  most recent stamp:   {latest_any.name} ({latest_any.kind}, {latest_any.stamped_at})")
        if latest_release:
            print(f"  most recent release: {latest_release.name} ({latest_release.stamped_at})")
        else:
            print("  most recent release: (none stamped yet)")

    if latest_any:
        print(f"\nSince last revision ({latest_any.name}, {latest_any.stamped_at}):")
        _print_baseline_diff(lifecycle_mod.diff_against(project, latest_any, write=not args.no_write))
    else:
        print("\nSince last revision: (no revision stamped yet)")

    if latest_release:
        print(f"\nSince last release ({latest_release.name}, {latest_release.stamped_at}):")
        _print_baseline_diff(
            lifecycle_mod.diff_against(project, latest_release, write=not args.no_write)
        )
    else:
        print("\nSince last release: (no release stamped yet)")

    print("\nOlder baseline keys no current item declares:")
    if historical_key_infos:
        for diagnostic in historical_key_infos:
            print(f"  {diagnostic}")
    else:
        print("  (none)")

    if project.boards:
        print("\nBoard moves since the manifest was last written:")
        if project.board_moves:
            for item_id, old, new in project.board_moves:
                print(f"  {item_id:<14} {old} -> {new or '(none)'}")
        else:
            print("  (none)")

    if project.workspaces:
        print("\nWorkspace moves since the manifest was last written:")
        if project.workspace_moves:
            for item_id, old, new in project.workspace_moves:
                print(f"  {item_id:<14} {old} -> {new or '(none)'}")
        else:
            print("  (none)")

    print("\nBlocked chains:")
    if project.blocked_chains:
        for chain in sorted(project.blocked_chains, key=lambda c: c.path):
            path_str = " <- ".join(chain.path)
            root_status = f" ({chain.root_status}, root)" if chain.root_status else " (root)"
            line = f"  {path_str}{root_status}"
            if chain.stale:
                line += "  -- stale: edge still declared, blocker settled"
            print(line)
    else:
        print("  (none)")

    if project.imports:
        print("\nImported projects (read-only):")
        for spec in project.imports:
            count = sum(1 for i in project.items.values() if i.origin == spec.name)
            pin = f" pinned to {spec.version}" if spec.version else " unpinned"
            print(f"  {spec.name:<14} {count} items{pin}  <- {spec.items_path}")

    grouped = citations_mod.by_path(project)
    if grouped:
        print("\nCitations:")
        # Whether these bytes' pages could be counted is a fact the lockfile
        # holds and the pin does not, and it decides whether a cited `page:`
        # was ever compared to anything. Read it once, here, so the row can
        # say what the state column alone cannot (run-5 F1: a verified pin, a
        # document too big to open and a file that is not a PDF at all all
        # printed the same `ok  hash-only` row, while `check` warned about two
        # of them).
        records, _lockfile_problem = citations_mod.read_lockfile(project)
        gaps = citations_mod.page_count_gaps(records)
        for path, statuses in grouped.items():
            state = statuses[0].state
            # The second column describes the pin, so it has to agree with the
            # first, and every word here is about what is on disk *now*, not
            # only about what the lockfile claims. Two rows used to get that
            # wrong by reading the lockfile alone:
            #
            # `unpinned  hash-only` -- "hash-only" means
            # pinned-by-hash-without-a-kept-copy (docs/markdown.md "Pinning vs.
            # keeping a copy") and an unpinned citation has no hash at all:
            # `record is None` short-circuits before kept_copy is ever read
            # (citations.py:981-992). Opaque, and wrong (user-sim run 2,
            # "Lower severity" list).
            #
            # `cache_missing  kept` -- here the lockfile genuinely does say
            # `kept_copy: true`, but the bytes it points at are not on disk
            # (citations.py:995-1001 sets the state precisely because
            # `kept_copy_path` is not a file), so `kept` told a user the kept
            # copy was there. It is not; `no copy` says so on the same line.
            #
            # The state column is deliberately not touched: the release gate's
            # `missing_kept_copies` rule filters on
            # `state == "cache_missing"` (lifecycle.py:577-585), so rewording
            # it would change what blocks a release. What is printed below is
            # the model's state, except for the one case where the model is
            # silent rather than true: `ok` on a pin whose pages could not be
            # counted is a record being read as a check, and `pages unchecked`
            # is what this row means. Nothing outside this print reads it.
            #
            # `hash_mismatch` keeps `kept`: the blob *is* there, and that is
            # what this column says -- the state column is what says its bytes
            # are wrong. The two agree there.
            if state == "unpinned":
                pin = "no pin"
            elif state == "cache_missing":
                pin = "no copy"
            elif any(s.kept_copy for s in statuses):
                pin = "kept"
            else:
                pin = "hash-only"
            citers = ", ".join(sorted({s.item_id for s in statuses}))
            gap = gaps.get(path, "")
            # Two things have to be true on top of the recorded failure.
            #
            # Only an otherwise-clean pin is ambiguous: a pin that is already
            # `unpinned` or `hash_mismatch` says something worse on this line,
            # and that is the fact to read first.
            #
            # And something here has to cite a page. `check` reports an
            # uncountable document per cited `page:` -- `_apply_page` returns
            # before the count is ever read for a spec without one -- so a
            # citation that cites no page has no unchecked page number, and
            # saying it did would be this finding's own mistake pointed the
            # other way. The record cannot say this: a `page_count_error:`
            # outlives the `page:` that caused it, since `fetch` writes it
            # against the path and an author deleting the `page:` changes the
            # item, not the lockfile.
            unchecked = bool(gap) and state == "ok" and any(s.spec.page for s in statuses)
            # A `pages unchecked` row's `cited by` names the citers whose claim is
            # being un-made, and a citation with no `page:` made no such claim.
            # Listing CMP-003 beside CMP-001 on one row, with a sentence saying
            # "no cited page number was checked", said the same thing about both
            # -- this finding's own mistake pointed at the reader instead of the
            # tool (run-5 review nit 7).
            #
            # Dropping the page-less citer entirely would be a different version
            # of the same fault, in the direction `audit` was rebuilt to stop
            # taking: the row is the report's only record that CMP-003 cites this
            # path at all, so it is named -- on its own line, carrying only the
            # fact it alone has, and only when it is there to be named.
            silent = sorted({s.item_id for s in statuses if not s.spec.page})
            if unchecked:
                citers = ", ".join(
                    sorted({s.item_id for s in statuses if s.spec.page})
                )
            print(f"  {path}")
            # 15, not the 14 the states alone needed: `pages unchecked` is the
            # longest thing this column can now print, and a column that
            # shifts by a space on one row is read as a different column.
            print(
                f"    {'pages unchecked' if unchecked else state:<15} "
                f"{pin:<10} cited by {citers}"
            )
            if unchecked:
                print(
                    f"      the pages could not be checked against these bytes, "
                    f"so no cited page number was checked: {gap}"
                )
                if silent:
                    print(
                        f"      {', '.join(silent)} "
                        f"{'cites' if len(silent) == 1 else 'cite'} this path "
                        "without a page number, so nothing of "
                        f"{'its' if len(silent) == 1 else 'their'} own went "
                        "unchecked"
                    )

    grouped_parts = citations_mod.by_part_number(project)
    if grouped_parts:
        print("\nParts:")
        for part_number, usage in grouped_parts.items():
            used_by = []
            if usage.components:
                ids = ", ".join(sorted({c.id for c in usage.components}))
                label = "component" if len(usage.components) == 1 else "components"
                used_by.append(f"{ids} ({label})")
            if usage.citers:
                ids = ", ".join(sorted({c.id for c, _status in usage.citers}))
                label = "citation" if len(usage.citers) == 1 else "citations"
                used_by.append(f"{ids} ({label})")
            print(f"  {part_number:<14} used by {', '.join(used_by)}")
            if usage.boards:
                label = "board" if len(usage.boards) == 1 else "boards"
                print(f"  {'':<14} — {label}: {', '.join(usage.boards)}")
            # A flat-layout project (no workspaces: registry) never
            # populates item.workspace at all, so usage.workspaces is
            # always empty there -- this line simply never appears rather
            # than growing an always-empty row.
            if usage.workspaces:
                label = "workspace" if len(usage.workspaces) == 1 else "workspaces"
                print(f"  {'':<14} — {label}: {', '.join(usage.workspaces)}")

    if project.former_ids:
        print("\nFormer IDs:")
        for old_id, new_id in sorted(project.former_ids.items()):
            print(f"  {old_id:<14} -> {new_id}")

    _print_late_refusals(project, announced)

    print(f"\n{len(project.items)} items audited "
          f"({len(project.local_items)} local)")
    return 1 if (load_errors or project_wide) else 0


def cmd_recover(args) -> int:
    from .schema import find_config

    config = args.config or find_config()
    root = os.path.dirname(os.path.abspath(config))
    transaction_id = editor_journal.pending(root)
    if transaction_id is None:
        print("no editor transaction journal: nothing to recover")
        return 0
    if not _writes_allowed(args):
        return _refuse_no_write(
            "recover",
            "the journal (.refdes/editor-transaction/) and every file it "
            "journaled -- there is no read-only recovery",
        )
    journal_dir = os.path.join(root, editor_journal.JOURNAL_DIR)
    inert_journal = os.path.isdir(journal_dir) and not os.path.isfile(
        os.path.join(journal_dir, "manifest.json")
    )
    try:
        restored = editor_journal.recover(root)
    except editor_journal.JournalCorrupt as exc:
        print(f"recover refused: {exc}", file=sys.stderr)
        print(
            "nothing was changed and the journal is kept. A corrupt manifest "
            "means the journal's own record of the interrupted save cannot be "
            "trusted -- compare the live files against the manifest by hand.",
            file=sys.stderr,
        )
        return 2
    if transaction_id == "unknown" and inert_journal:
        # The inert shape: begin renames the journal in AFTER publishing
        # its manifest, so a directory without one recorded no transaction
        # and touched no live file. Say what was removed, not a recovery
        # of a transaction named "unknown".
        print(
            "removed the journal directory left by a save that died before it "
            "recorded anything: the journal is cleared; the project can be "
            "loaded again"
        )
        return 0
    print(f"recovered editor transaction {transaction_id}")
    if restored:
        for rel in restored:
            if rel == editor_journal.JOURNAL_DIR:
                print(f"  removed the squatter on the journal path: {rel}")
            else:
                print(f"  restored {rel}")
    else:
        print(
            "  the live files already matched the journal: nothing was "
            "rewritten"
        )
    print("the journal is cleared; the project can be loaded again")
    return 0


def cmd_init(args) -> int:
    if args.no_write:
        return _refuse_no_write(
            "init", "refdes-project.yaml and .vscode/settings.json in the "
            "current directory"
        )
    standard = None if args.standard == "none" else args.standard
    presets = list(args.preset or [])
    cwd = os.getcwd()
    # Asked before init runs: afterwards .vscode/settings.json is there either
    # way, and nothing distinguishes the file init wrote from the one it left
    # alone -- and that skip used to print nothing at all (user-sim run 2, BUG 3).
    # `scaffold.init` returns only the config path, so this pre-check is what
    # tells the two outcomes apart for the announcement below.
    vscode_settings_existed = scaffold_mod.vscode_settings_exists(cwd)
    # Also asked before init runs (when the announcement can use it): init
    # appends its own .gitignore line whenever the file is not covered, and
    # that line out-ranks a machine-local rule (git's precedence), masking
    # the pre-init world the third paren below is about.
    vscode_local_rule = (
        False if vscode_settings_existed else scaffold_mod.vscode_local_rule_ignores(cwd)
    )
    # Read before init runs: `scaffold.init` returns only the config path, so
    # this is the only way the announcement below can say which ignore patterns
    # actually appeared -- including when the answer is none, because the
    # project's own .gitignore already covered them. The read doubles as the
    # first preflight (DIAG-TRACE-006): an unreadable or malformed .gitignore
    # refuses here, as a `SchemaError`, before anything is written. The
    # writability refusal belongs to `scaffold.init` instead (only scaffold
    # knows the wanted-entry list), and init preflights for itself, so the
    # no-half-creation guarantee does not depend on this call site's ordering.
    gitignore_path = os.path.join(cwd, ".gitignore")
    gitignore_before = scaffold_mod.read_existing_gitignore(cwd)
    path = scaffold_mod.init(cwd, standard=standard, presets=presets)
    rel = os.path.relpath(path, cwd).replace("\\", "/")
    print(f"wrote {rel}")
    # ...and the `.gitignore` it wrote or appended to is a third thing that
    # appeared, so it is named too -- by what it now ignores rather than by the
    # act of writing it, which is accurate in both the wrote-a-new-file and the
    # appended-to-an-existing-one case, and empty when nothing was needed.
    added = scaffold_mod.added_gitignore_patterns(
        gitignore_before,
        textio.read_text(gitignore_path) if os.path.isfile(gitignore_path) else "",
    )
    # init writes two files, so it names both: a second file that appears with
    # no word about it is invisible unless you list the directory (user-sim run
    # 2, "Lower severity" list). The skip case is named by the note below.
    if not vscode_settings_existed:
        # The paren is asked, not assumed (R11-F2): it used to be printed on
        # "init wrote the file" alone, which is false exactly in #328's shape
        # -- an author's negation (`.vscode/*` + `!.vscode/*`) means git
        # tracks the file, and the machine-specific yaml.schemas path inside
        # it is about to be committable. Ask git the same question the
        # append decision asked (scaffold.vscode_settings_state), and say
        # *who* ignores the file: a machine-local rule (global
        # core.excludesFile, .git/info/exclude) ignores it only on this
        # checkout, which is a third true answer -- the project's .gitignore
        # line init added is what carries the ignore to every clone.
        vscode_state = scaffold_mod.vscode_settings_state(
            cwd, added, vscode_local_rule
        )
        if vscode_state == "tracked":
            print(
                "wrote .vscode/settings.json (NOT gitignored -- the "
                "yaml.schemas path in it names one checkout, and git does "
                "not ignore the file; committing it hands every other "
                "clone a schema that resolves to nothing)"
            )
        elif vscode_state == "local-ignored":
            print(
                "wrote .vscode/settings.json (gitignored by a machine-local "
                "rule only -- the .gitignore line init added makes it "
                "ignored for every clone; the yaml.schemas path in it names "
                "one checkout)"
            )
        else:
            print(
                "wrote .vscode/settings.json (gitignored -- the yaml.schemas "
                "path in it names one checkout)"
            )
    if added:
        print(f"wrote .gitignore ({', '.join(added)} -- not yours to commit)")
    if standard is not None:
        version = standards.latest_version(standard)
        preset_note = f", presets: {presets}" if presets else ""
        print(f"standard: {standard}@{version}{preset_note}")
    else:
        print("standard: none -- types:/link_types: are yours to declare")
    if vscode_settings_existed:
        print(scaffold_mod.vscode_settings_note(cwd))
    print(
        "candidate parts live in items/<board>/candidates.yaml -- "
        f"{DOCS_URL}/parts.html#candidate-parts-the-recommended-layout"
    )
    return 0


def cmd_new(args) -> int:
    project = load_project(config_path=args.config)
    spec = project.types.get(args.type)
    if spec is None:
        import difflib

        close = difflib.get_close_matches(args.type, list(project.types), n=1, cutoff=0.5)
        hint = f" Did you mean {close[0]!r}?" if close else ""
        print(f"unknown type {args.type!r}.{hint}", file=sys.stderr)
        return 1
    if args.list:
        sys.stdout.write(scaffold_mod.new_list_text(args.type, spec))
    else:
        sys.stdout.write(scaffold_mod.new_item_text(args.type, spec))
    return 0


def cmd_schema(args) -> int:
    project = load_project(config_path=args.config)
    if args.graph:
        if args.type is not None:
            if args.type not in project.types:
                known = ", ".join(sorted(project.types))
                print(
                    f"unknown type {args.type!r}; this project's types are: {known}",
                    file=sys.stderr,
                )
                return 1
            sys.stdout.write(diagram_mod.render_term_svg(project, args.type))
        else:
            sys.stdout.write(schema_json_mod.build_graph(project))
        return 0
    json.dump(schema_json_mod.build_schema(project), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


def _standard_project_root(args) -> str:
    from .schema import find_config

    config_path = args.config or find_config()
    return os.path.dirname(os.path.abspath(config_path))


def cmd_standard_add_preset(args) -> int:
    if args.no_write:
        return _refuse_no_write("standard add-preset", "refdes-project.yaml")
    try:
        scaffold_mod.add_preset(_standard_project_root(args), args.name)
    except scaffold_mod.Refused as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"added preset {args.name!r} to standard.presets:")
    return 0


def cmd_standard_remove_preset(args) -> int:
    if args.no_write:
        return _refuse_no_write("standard remove-preset", "refdes-project.yaml")
    try:
        diagnostics = scaffold_mod.remove_preset(_standard_project_root(args), args.name)
    except scaffold_mod.Refused as exc:
        # Refused before any of the diagnostics above would have been
        # reported -- the simulation copy never got written, so there is
        # nothing to report and the config is untouched.
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for d in diagnostics:
        stream = sys.stderr if d.level == "error" else sys.stdout
        print(str(d), file=stream)
    error_count = sum(1 for d in diagnostics if d.level == "error")
    print(f"removed preset {args.name!r} from standard.presets:")
    if error_count:
        print(
            f"{error_count} error(s) above -- fix these, or add the preset back "
            "with 'refdes standard add-preset'",
            file=sys.stderr,
        )
        return 1
    return 0


def _print_revision_result(result, dry_run: bool) -> int:
    if not result.ok:
        print("refused:" if not dry_run else "would refuse:", file=sys.stderr)
        for e in result.errors:
            print(f"  {e}", file=sys.stderr)
        if dry_run and result.expansions:
            print(
                "references the real run would expand first (not enough to clear the refusal):",
                file=sys.stderr,
            )
            for entry in result.expansions:
                print(f"  {entry}", file=sys.stderr)
        return 1

    verb = "would change" if dry_run else "changed"
    if not result.changed_files and not result.id_changes:
        if result.config_updated:
            # A version step whose delta renames nothing still did the work
            # that matters: it moved the pin and re-validated the whole
            # project against the new version. Saying "nothing to do" here
            # would describe a real, and possibly refusable, step as a no-op.
            if dry_run:
                print("no item file needed rewriting -- standard.version: would be "
                      "bumped and the project re-validated against it")
            else:
                print("no item file needed rewriting -- standard.version: bumped "
                      "and the project re-validated against it")
        else:
            print("nothing to do -- mapping doesn't apply to this project")
        return 0

    print(f"{verb} {len(result.changed_files)} file(s):")
    for rel in result.changed_files:
        print(f"  {rel}")
    if dry_run and result.expansions:
        print(
            f"\n{len(result.expansions)} line(s) the real run would first mint/expand "
            "to composite form (keys + references), before the rename itself:"
        )
        for entry in result.expansions:
            print(f"  {entry}")
    if result.id_changes:
        print("id changes:")
        for old_id, new_id in sorted(result.id_changes.items()):
            print(f"  {old_id} -> {new_id}")
    if result.baselines_updated:
        verb = "would be carried forward" if dry_run else "carried forward"
        print(f"baselines {verb}: {', '.join(result.baselines_updated)}")
    if result.baselines_skipped_no_standard:
        print(
            "baselines skipped (no recorded standard to migrate from): "
            + ", ".join(result.baselines_skipped_no_standard)
        )
    if result.seals_updated:
        verb = "would be carried forward" if dry_run else "carried forward"
        print(f"seals {verb}: {', '.join(result.seals_updated)}")
    if result.stale_references:
        # Not a failure -- prose is deliberately never rewritten -- but never
        # silent either: these lines used to resolve and no longer do. On
        # stdout with the rest of the success report, not stderr, so it can't
        # interleave above the step header it belongs to.
        print(
            f"\n{len(result.stale_references)} prose mention(s) of a renamed id "
            "left behind -- these no longer resolve, and were not rewritten "
            "(a rename never edits prose):"
        )
        for ref in result.stale_references:
            print(f"  {ref}")
    return 0


def cmd_rename(args) -> int:
    if getattr(args, "command", None) == "revise":
        # P12: the old name still works, but it says so -- on stderr, because
        # stdout is this command's report (and what `--dry-run` and scripts
        # read), so a note printed there would corrupt the output it annotates.
        print(REVISE_ALIAS_NOTE, file=sys.stderr)
    if args.no_write:
        args.dry_run = True  # --no-write: report the plan, write nothing
    project_root = _standard_project_root(args)
    try:
        mapping = revise_mod.load_mapping(args.mapping)
    except SchemaError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = revise_mod.apply(project_root, mapping, dry_run=args.dry_run)
    return _print_revision_result(result, dry_run=args.dry_run)


def cmd_calc_rewrite(args) -> int:
    if args.no_write:
        args.dry_run = True  # --no-write: report the plan, write nothing
    project_root = _standard_project_root(args)
    result = calc_rewrite_mod.apply(project_root, dry_run=args.dry_run)
    if not result.ok:
        print("would refuse:" if args.dry_run else "refused:", file=sys.stderr)
        for error in result.errors:
            print(f"  {error}", file=sys.stderr)
        return 1
    if result.line_changes:
        verb = "would rewrite" if args.dry_run else "rewrote"
        print(
            f"{verb} {len(result.line_changes)} calc line(s) in "
            f"{len(result.changed_files)} file(s):"
        )
        for change in result.line_changes:
            print(f"  {change}")
    else:
        print("nothing to rewrite -- no old-spelling calc lines found")
    if result.sealed_entries:
        print(
            f"\n{len(result.sealed_entries)} old-spelling calc line(s) in sealed "
            "append-only entries left as written -- seals are historical records "
            "and are never rewritten; these stay on the old spelling (which still "
            "evaluates) until history-backed resealing lands or they are "
            "deliberately resealed:"
        )
        for entry in result.sealed_entries:
            print(f"  {entry}")
    if result.baselines_updated:
        print(f"baselines carried forward: {', '.join(result.baselines_updated)}")
    if result.seals_updated:
        print(f"seals carried forward: {', '.join(result.seals_updated)}")
    return 0


def cmd_standard_upgrade(args) -> int:
    dry_run = args.dry_run or args.no_write
    project_root = _standard_project_root(args)
    steps = revise_mod.apply_standard_upgrade(project_root, args.to, dry_run=dry_run)
    ok = True
    for step in steps:
        print(f"v{step.from_version} -> v{step.to_version}:")
        # A refused step reports on stderr; without this the two streams
        # interleave and the refusal lands above the header naming the step
        # it belongs to.
        sys.stdout.flush()
        status = _print_revision_result(step.result, dry_run=dry_run)
        if dry_run and step.result.ok:
            # The pin bump is part of the plan, not a side effect the report
            # should hide -- so it is named per step, after the step's own
            # outcome is known: a step that refuses never bumps (the real
            # run's rollback puts refdes-project.yaml back before the
            # mutate_config ever runs), and a plan that claimed the bump
            # for it would be the drift this command promises it can't have.
            print(
                f"  standard.version: {step.from_version} -> {step.to_version} "
                "(would be bumped)"
            )
        if status != 0:
            ok = False
            break
    if ok:
        if dry_run:
            print(f"\ndry run -- nothing written; the real run would upgrade to v{args.to}.")
        else:
            print(f"\nupgraded to v{args.to}.")
    return 0 if ok else 1


def cmd_keys_restore(args) -> int:
    dry_run = args.dry_run or args.no_write
    result = key_restore_mod.apply(
        _standard_project_root(args), args.targets, dry_run=dry_run, force=args.force
    )
    if not result.ok:
        print("would refuse:" if dry_run else "refused:", file=sys.stderr)
        for error in result.errors:
            print(f"  {error}", file=sys.stderr)
        return 1
    if not result.changes:
        print("nothing to do -- original keys already declared")
        return 0
    for display, previous, original in result.changes:
        action = "would restore" if dry_run else "restored"
        print(f"{action} {display}: {previous or '(no key)'} -> {original}")
    print("files would change:" if dry_run else "changed files:")
    for path in result.changed_files:
        print(f"  {path}")
    print("Review the diff before committing.")
    return 0


def cmd_keys_adopt(args) -> int:
    if args.no_write:
        args.dry_run = True  # --no-write: show the complete plan, write nothing
    result = adopt_mod.apply(_standard_project_root(args), dry_run=args.dry_run)
    if not result.ok:
        print("would refuse:" if args.dry_run else "refused:", file=sys.stderr)
        for error in result.errors:
            print(f"  {error}", file=sys.stderr)
        return 1

    if result.already_adopted:
        print("nothing to do -- project already adopted")
    elif args.dry_run:
        print(f"would mint {result.minted} key(s)")
        print(
            f"would expand {result.expanded} link reference(s) "
            "to composite form"
        )
        print(
            f"would expand {result.checks_expanded} check reference(s) "
            "to composite form"
        )
        print(
            f"would anchor {result.anchored_follows} follows reference(s) "
            "at their thread tips"
        )
    else:
        print(f"minted {result.minted} key(s)")
        print(
            f"expanded {result.expanded} link reference(s) "
            "to composite form"
        )
        print(
            f"expanded {result.checks_expanded} check reference(s) "
            "to composite form"
        )
        print(
            f"anchored {result.anchored_follows} follows reference(s) "
            "at their thread tips"
        )

    if result.baselines and not result.already_adopted:
        heading = "baselines would be rebased:" if args.dry_run else "baselines rebased:"
        print(heading)
        for baseline in result.baselines:
            print(
                f"  {baseline.name} "
                f"({baseline.carried}/{baseline.total} entries carried)"
            )
    for baseline in result.baselines:
        for item_id in baseline.uncomparable:
            print(f"  uncomparable baseline entry {baseline.name}: {item_id}")

    if result.seals and not result.already_adopted:
        heading = "seals would be rebased:" if args.dry_run else "seals rebased:"
        print(heading)
        for seal in result.seals:
            print(f"  {seal.file} ({seal.carried}/{seal.total} entries carried)")
    for seal in result.seals:
        for item_id in seal.uncomparable:
            print(f"  uncomparable seal entry {seal.file}: {item_id}")

    if result.memberships and not result.already_adopted:
        heading = (
            "membership manifests would be rebased:"
            if args.dry_run
            else "membership manifests rebased:"
        )
        print(heading)
        for membership in result.memberships:
            print(
                f"  {membership.file} "
                f"({membership.carried}/{membership.total} entries carried)"
            )
    for membership in result.memberships:
        for identity in membership.unidentified:
            print(f"  unidentified membership entry {identity}")
        if membership.stale:
            action = "would drop" if args.dry_run else "dropped"
            count = len(membership.stale)
            noun = "entry" if count == 1 else "entries"
            print(
                f"  {action} {count} stale membership {noun}: "
                f"{', '.join(membership.stale)}"
            )

    if result.changed_files:
        heading = "files that would change:" if args.dry_run else "changed files:"
        print(heading)
        for rel in result.changed_files:
            print(f"  {rel}")
        print("Review the diff before committing.")
    return 0


def cmd_review_template(args) -> int:
    """`refdes review template`: the prompt block to hand an LLM.

    The listing is the project's live items (the load mints keys as every
    writable load does; the build resolves boards so `--board` scopes the
    same way every other board-scoped surface does). Text mode prints the
    prompt -- stdout is the prompt itself, pipeable straight into a file;
    `--json` is the whole payload for the HTTP route's shape."""
    project, _stale = _load(args, require_ids=False)
    _announce_load_writes(project, stream=sys.stderr)
    build_mod.build(project, seal_write=False, reseal=False)
    for d in project.errors:
        print(str(d), file=sys.stderr)
    try:
        payload = review_mod.build_review_template(
            project,
            board=args.board,
            workspace=args.workspace,
            reviewer=args.reviewer,
        )
    except review_mod.ReviewError as exc:
        print("refused:", file=sys.stderr)
        for error in exc.errors:
            print(f"  {error}", file=sys.stderr)
        return 2
    if args.json:
        json.dump(payload, sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        print(payload["prompt"])
    return 0


def cmd_review_import(args) -> int:
    """`refdes review import <file>`: land a review YAML as a log entry.

    Reads `<file>`, or stdin when it is `-`. Every refusal -- validation,
    the delta gate, the filesystem -- prints all of its messages on stderr
    and exits 2, the same naming-error posture as `thread`/`work`.
    `--no-write` is `--dry-run` under a different name (the keys.md §2
    rule), so a read-only run reports the plan and writes nothing."""
    if args.file == "-":
        raw = sys.stdin.read()
    else:
        try:
            with open(args.file, "r", encoding="utf-8") as fh:
                raw = fh.read()
        except OSError as exc:
            print(f"error: could not read {args.file}: {exc}", file=sys.stderr)
            return 2
    dry_run = args.dry_run or args.no_write
    try:
        result = review_mod.import_review(
            _standard_project_root(args),
            raw,
            board=args.board,
            workspace=args.workspace,
            dest=args.dest,
            dry_run=dry_run,
            config_path=args.config,
        )
    except review_mod.ReviewError as exc:
        print("refused:", file=sys.stderr)
        for error in exc.errors:
            print(f"  {error}", file=sys.stderr)
        return 2
    if args.json:
        json.dump(result, sys.stdout, indent=2)
        sys.stdout.write("\n")
        return 0
    verb = "would create" if result["dry_run"] else "created"
    print(
        f"{verb} {result['id']} (log) in {result['destination']}: "
        f"{result['summary']} ({result['task_count']} task(s))"
    )
    if result.get("journal_warning"):
        print(f"warning: {result['journal_warning']}", file=sys.stderr)
    return 0


def cmd_stub_tests(args) -> int:
    if args.no_write:
        args.dry_run = True  # --no-write: report the stubs, write nothing
    project, _stale = _load(args, require_ids=False)
    # Same gap `cmd_id` had (F5): this command loads the way that command
    # does, so on a project whose keys don't exist yet it rewrites item files
    # while reporting that nothing is missing a test. Name what the load wrote
    # before the verdict that made the silence surprising. `load_writes` stays
    # empty under --no-write/--dry-run and in the steady state, so both keep
    # printing exactly what they printed before.
    _announce_load_writes(project)
    build_mod.build(project, seal_write=False, reseal=False)
    if project.errors:
        return _report(project)
    try:
        written = stub_tests_mod.generate(project, verifier_type=args.type, dry_run=args.dry_run)
    except stub_tests_mod.Refused as exc:
        # Some files landed and some did not, so both halves are reported: the
        # stubs that are on disk (and the reminder that gives them ids), then
        # the refusal naming each file the filesystem would not take. Exit 1 --
        # a run that left work undone is not a clean run, and the files it did
        # write are a checklist to finish, not a result to bank.
        for path, ids in exc.written:
            print(f"wrote {len(ids)} stub(s) to {path}: {', '.join(ids)}")
        total = sum(len(ids) for _path, ids in exc.written)
        if total:
            print(f"wrote {total} stub test(s) across {len(exc.written)} file(s)")
            print("Run 'refdes id' to allocate ids for the new items.")
        print("refused:", file=sys.stderr)
        for e in exc.errors:
            print(f"  {e}", file=sys.stderr)
        return 1
    if not written:
        print("no coverable item is missing a verifying test")
        return 0
    verb = "would write" if args.dry_run else "wrote"
    total = 0
    for path, ids in written:
        total += len(ids)
        print(f"{verb} {len(ids)} stub(s) to {path}: {', '.join(ids)}")
    print(f"{verb} {total} stub test(s) across {len(written)} file(s)")
    if not args.dry_run:
        print("Run 'refdes id' to allocate ids for the new items.")
    return 0


def cmd_former_ids_propose(args) -> int:
    """Show inferred old-to-new id mappings; write none unless --confirm names them.

    Never a build error on its own -- comparing a baseline that predates
    unrelated errors elsewhere in the project is still useful, so this only
    needs the project to parse, not to pass validate_items()/resolve_links().
    """
    if args.no_write and args.confirm:
        return _refuse_no_write(
            "former-ids propose --confirm", "former_ids: into the item files"
        )
    project, _stale = _load(args, require_ids=False)
    _announce_load_writes(project)
    announced = len(project.load_writes.blocked)
    # A file that never parsed was never searched for candidates either, so
    # both of this command's quiet answers -- "no candidates" and a --confirm
    # run that finds errors -- have to say so rather than pass for clean.
    load_errors = project.errors
    for d in load_errors:
        print(str(d), file=sys.stderr)
    build_mod.build(project, seal_write=False, reseal=False)
    try:
        candidates = former_ids_mod.propose(
            project, baseline_name=args.baseline, write=not args.no_write
        )
    except former_ids_mod.ProposeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    # `propose` compares against a baseline, which is where a stored-hash
    # format rewrite can be refused. This command prints candidates and
    # nothing else -- no diagnostics channel for it to arrive through -- so
    # the refusal is announced here, from the point the notice above was
    # printed rather than from the start of the list.
    _print_late_refusals(project, announced)

    if not candidates:
        if load_errors:
            print(
                "no candidate former-id mappings found -- "
                f"{len(load_errors)} load error(s); files that failed to "
                "load were not searched"
            )
            return 1
        print("no candidate former-id mappings found")
        return 0

    print(f"{len(candidates)} candidate former-id mapping(s):")
    for c in candidates:
        print(
            f"  {c.old_id} ({c.old_type} {c.old_title!r}) -> {c.new_id} "
            f"({c.new_title!r})  "
            + ("exact match (surrogate key)" if c.exact else f"confidence {c.confidence:.0%}")
        )

    if not args.confirm:
        print(
            "\nNothing written. Re-run with --confirm OLD_ID[,OLD_ID...] to "
            "record the ones you accept as former_ids:."
        )
        return 0

    requested = [x.strip() for x in args.confirm.split(",") if x.strip()]
    try:
        confirmed = former_ids_mod.confirm(project, candidates, requested)
    except former_ids_mod.ProposeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print()
    for c in confirmed:
        item = project.item_by_id(c.new_id)
        print(f"wrote former_ids: [{c.old_id}] to {c.new_id} ({item.source_file})")
    return 1 if project.errors else 0


_REDACT_WARNING = (
    "Redaction reaches this history store only. It cannot remove data "
    "already committed to Git, present in clones, or published in built "
    "sites: rewrite Git history and republish (and revoke anything secret) "
    "the way you would for any leaked file."
)


def cmd_history_capture(args) -> int:
    """One manual `captured` event for an item a thread will never supply a
    successor for (living-notes §2 decision 3). Says "captured", never
    "final"."""
    if args.no_write:
        return _refuse_no_write("history capture", "the .refdes/history/ store")
    project, _stale = _load(args)
    _announce_load_writes(project)
    item = project.item_by_ref(args.item)
    if item is None:
        print(
            f"error: no item {args.item!r} in this project "
            "(looked up by display id, then surrogate key)",
            file=sys.stderr,
        )
        return 2
    try:
        result = history_mod.capture(str(project.root), item)
    except history_mod.HistoryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if result.created_event:
        print(result.announcement)
    else:
        print(f"{item.id or item.key} is already captured; nothing was written")
    return 0


def cmd_history_redact(args) -> int:
    """Remove history objects/events and write an auditable redaction event
    that names what was removed without repeating its content (§3)."""
    if args.no_write:
        return _refuse_no_write("history redact", "the .refdes/history/ store")
    if not args.confirm:
        print(
            "history redact permanently removes captured snapshots and events "
            "from .refdes/history/ and cannot be undone. Re-run with --confirm "
            "to acknowledge that.",
            file=sys.stderr,
        )
        print(_REDACT_WARNING, file=sys.stderr)
        return 2
    project, _stale = _load(args)
    _announce_load_writes(project)
    target = args.target
    try:
        if re.fullmatch(r"[0-9a-f]{64}", target):
            result = history_mod.redact(str(project.root), object_digest=target)
        else:
            item = project.item_by_ref(target)
            if item is None:
                print(
                    f"error: no item or history object {target!r} in this "
                    "project (an item is addressed by display id or surrogate "
                    "key; an object by its full 64-hex digest)",
                    file=sys.stderr,
                )
                return 2
            if not item.key:
                print(
                    f"error: {item.id or target} has no surrogate key; run "
                    "`refdes id` first",
                    file=sys.stderr,
                )
                return 2
            result = history_mod.redact(str(project.root), item_key=item.key)
    except history_mod.HistoryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if result.event_path is None:
        print(f"no history objects or events matched {target}; nothing was redacted")
        return 0
    print(
        f"redacted {len(result.removed_objects)} object(s) and "
        f"{len(result.removed_events)} event(s)"
    )
    print(
        "wrote redaction event "
        f"{os.path.basename(result.event_path)[: -len('.yaml')]} "
        "naming what was removed (by digest and event id only -- its content "
        "is not repeated anywhere in this output)"
    )
    print(_REDACT_WARNING)
    return 0


def cmd_history_migrate_seals(args) -> int:
    """Legacy seal files -> `legacy-seal` markers, one documented
    transaction (§8); the seal files themselves are left on disk."""
    if args.no_write:
        return _refuse_no_write(
            "history migrate-seals", "the .refdes/history/ store"
        )
    project, _stale = _load(args)
    _announce_load_writes(project)
    if args.capture_current:
        build_mod.compute_hashes(project)
    try:
        markers = history_mod.migrate_seals(
            project, capture_current=args.capture_current
        )
    except history_mod.HistoryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not markers:
        print("no legacy seal files found; nothing to migrate")
        return 0
    created = 0
    for m in markers:
        who = m.display_id or m.record_id
        if m.marker_created:
            created += 1
            print(f"legacy-seal marker for {who} ({m.seal_file})")
            print(
                "  recorded hash only; original content was not captured; "
                "the seal file is left untouched"
            )
        else:
            print(f"{who}: already migrated ({m.seal_file})")
        if m.current == "captured":
            print(
                f"  captured current content of {who} as a migrated-current "
                "event -- clearly dated, not seal-time text"
            )
        elif m.current == "differs":
            print(
                f"  {who}: live content differs from the recorded hash; no "
                "migrated-current snapshot was taken"
            )
        elif m.current == "unresolved":
            print(
                f"  {who}: no live item for this seal record; no "
                "migrated-current snapshot was taken"
            )
    print(
        f"{created} legacy-seal marker(s) written, "
        f"{len(markers) - created} already present"
    )
    return 0


def _navi_select(rows: list[dict], selector: str) -> tuple[dict | None, list[dict]]:
    """The selector every Navis verb shares (navis_ops.select, design §5):
    the full 11-character key first, then a unique 6-to-10-character key
    prefix (an ambiguous one names its candidates), then the ls/Show-all
    ordinal. `show` names a Navi exactly the way `archive`/`restore` do."""
    return navis_ops.select(rows, selector)


def _print_ambiguous_navi(selector: str, candidates: list[dict]) -> None:
    print(f"navi key prefix {selector!r} is ambiguous:", file=sys.stderr)
    for cand in candidates:
        csrc = cand["source"]
        print(
            f"  {cand['key']}  {cand['text']}  "
            f"({csrc['file']}:{csrc['line']})",
            file=sys.stderr,
        )


def _navis_write_verb(args, project, rows: list[dict], load_errors) -> int:
    """`archive`/`restore` (slice 3, design §6, §9, §12, §13), rendered:
    the decisions live in `navis_ops.apply` (the CLI and the coming serve
    API are clients of one implementation, §11); this function owns only
    the text and the exit code. The store write it triggers is the
    Navi's gzip record under `.refdes/navis/` and its removal -- that is
    the §7.3 invariant: the item's body keeps the marker (the pointer),
    the record is the snapshot, and a Navi's text is edited by editing
    the marker, never by the archive. `main()` took the project write
    lock and ran the journal gate before dispatch; the store writer
    re-checks the journal for callers that are not this CLI (§12)."""
    verb = args.navis_command
    result = navis_ops.apply(
        str(project.root),
        verb,
        rows,
        args.navi,
        allow_write=_writes_allowed(args),
    )
    kind = result.kind
    if kind == "refused_no_write":
        return _refuse_no_write(verb, "the .refdes/navis/ archive store")
    if kind == "ambiguous":
        _print_ambiguous_navi(args.navi, result.candidates)
        return 2
    if kind == "not_found":
        print(
            f"no Navi {args.navi!r}: `refdes navis all` numbers them "
            f"1..{len(rows)}; a selector is a number, a full key, "
            "or a key prefix",
            file=sys.stderr,
        )
        return 2
    row = result.row
    key = row["key"]
    if kind == "keyless":
        print(
            f"navis {verb}: this Navi has no key -- keys are minted by "
            "the next writable command, and this marker's body is one "
            "refdes will not mint into (see the mint warnings above), so "
            "it cannot be archived",
            file=sys.stderr,
        )
        return 2
    short = key[:6]
    src = row["source"]
    if kind == "noop":
        print(
            f"Navi {short} ({key}) is already archived -- "
            f"`refdes navis restore {short}` reactivates it"
        )
        return 1 if load_errors else 0
    if kind == "not_archived":
        print(
            f"navis restore: Navi {short} ({key}) is not archived "
            "-- nothing to restore",
            file=sys.stderr,
        )
        return 2
    if kind == "orphan":
        # §9 row 3: restore reactivates a *marker*; writing a marker back
        # would edit a body, which §2.3 forbids. The record stays,
        # Show-all keeps revealing it, and hand-restoring the marker
        # re-pairs the two by key.
        print(
            f"navis.archived_orphan: Navi {short} ({key}) is archived "
            f"at {src['file']}:{src['line']} with marker not found -- "
            "restore refuses (there is no marker to reactivate; "
            "writing one would edit a body, design §9). Hand-restore "
            "the marker and the pair re-links by key.",
            file=sys.stderr,
        )
        return 1
    if kind in ("journal_pending", "error"):
        # The store's own refusal (§12 journal, malformed key) or a failed
        # write: a failed write says so and writes nothing half -- the
        # temp is unlinked by the store writer, the marker is untouched,
        # and the run exits like every other failed write. Never a
        # traceback.
        print(f"error: {result.detail}", file=sys.stderr)
        return 2
    # kind == "ok": the record was written (archive) or removed (restore).
    if verb == "archive":
        print(
            f"navis archive: archived Navi {short} ({key}): "
            f"{row['text']!r}  {src['item']} ({src['file']}:{src['line']})"
        )
    else:
        print(
            f"navis restore: restored Navi {short} ({key}) -- the marker "
            f"at {src['file']}:{src['line']} is active again, showing its "
            "current text"
        )
    return 1 if load_errors else 0


def _navis_idless_note(project) -> str | None:
    """One line naming the items this run's navis scan could not see: an
    item with no `id:` yet sits in `project.pending`, outside the scan
    (the project is red until `refdes id`), so a marker written in its
    body is invisible to every verb -- and a listing that says "no
    Navis" while markers sit on disk reads as a tool that missed them
    (run-16 finding F16-1). Counted, not parsed: the skipped bodies
    are never scanned, so the note counts items, not markers. None
    when every item has an id, so an all-id'd project's output is
    byte-identical to before."""
    n = len(project.pending)
    if not n:
        return None
    if n == 1:
        return (
            "note: 1 item has no id yet and was not scanned -- "
            "run 'refdes id' to allocate it"
        )
    return (
        f"note: {n} items have no id yet and were not scanned -- "
        "run 'refdes id' to allocate them"
    )


def cmd_navis(args) -> int:
    """The project's Navis -- flying notes (in-prog-logs/navis-design-20261025.md §11).

    `ls` is the active list (markers with no archive record), `all` is
    the Show-all (active first, archived appended), `show <selector>`
    prints one Navi in full, and `archive`/`restore` move one Navi
    between the states by writing/deleting its gzip record under
    `.refdes/navis/` -- never an item byte (§7.3). Every row comes from
    `navis.projection` -- the same single answer the `index` payload
    carries, merged with the archive store -- so the CLI can never
    disagree with `refdes index` about a marker's text, source, archive
    state, or order, and there is no second implementation to maintain
    (§11's "panel/CLI never a second implementation" rule, the
    `cmd_thread` precedent).

    A writable run mints keys into keyless markers (slice 2, design §5,
    §7.2), announced on stderr like every other load write; `--no-write`
    keeps markers keyless and refuses the two write verbs outright
    (§7.3). Every verb's selector is the same: the ls/Show-all ordinal,
    the full 11-character key (matched first -- every digit is in the
    key alphabet, so an all-digit key must not be read as an ordinal),
    or a unique 6-to-10-character key prefix (an ambiguous one names its
    candidates, §5's short-key resolution). Exit posture is the
    neighbours': a clean run is 0 -- including a project with no Navis
    at all -- and a selector that names nothing is a naming error, exit
    2, like `thread <unknown-ref>`; the §9 archived-orphan restore
    refusal is exit 1.
    """
    project, _stale = _load(args, require_ids=False)
    _announce_load_writes(project, stream=sys.stderr)
    load_errors = list(project.errors)
    for d in load_errors:
        print(str(d), file=sys.stderr)
    build_mod.build(project, seal_write=False, reseal=False)
    # Malformed markers are warnings the build already carries; a listing
    # command must not hide the reason a marker it does not list is missing
    # (report-on-typo, build.py:66-68).
    for d in project.diagnostics:
        if d.code == navis_mod.NAVI_DIAGNOSTIC_CODE:
            print(str(d), file=sys.stderr)
        elif d.code in (
            navis_archive_mod.NAVI_ARCHIVE_CORRUPT_CODE,
            navis_archive_mod.NAVI_ARCHIVED_ORPHAN_CODE,
        ):
            # The store's own findings (slice 3, design §9): a record
            # this build cannot read, and an archived Navi whose marker
            # is gone. A listing must not hide either -- the reader is
            # looking at the list these records shape.
            print(str(d), file=sys.stderr)
    rows = navis_mod.projection(project)

    if args.navis_command in ("archive", "restore"):
        return _navis_write_verb(args, project, rows, load_errors)

    if args.navis_command == "show":
        row, ambiguous = _navi_select(rows, args.navi)
        if ambiguous:
            _print_ambiguous_navi(args.navi, ambiguous)
            return 2
        if row is None:
            print(
                f"no Navi {args.navi!r}: `refdes navis all` numbers them "
                f"1..{len(rows)}; a selector is a number, a full key, "
                "or a key prefix",
                file=sys.stderr,
            )
            return 2
        src = row["source"]
        key_note = row["key"] if row["key"] else "(keyless -- the next writable command mints a key)"
        print(f"Navi: {row['text']}")
        print(f"  key: {key_note}")
        if src.get("marker_found") is False:
            print(
                f"  source: marker not found -- archived at "
                f"{src['file']}:{src['line']} (restore refuses, design §9)"
            )
        else:
            print(f"  source: {src['item']} ({src['file']}:{src['line']})")
        if row["archived"]:
            print("  archived: yes -- restore with `refdes navis restore`")
            print(
                f"  archived: snapshot: {row['snapshot']['text']}  "
                f"(at {row['snapshot']['archived_at']})"
            )
            if row["text_changed"]:
                print(
                    "  archived: marker text has changed since archived -- "
                    "the live text above is what a restore shows"
                )
        # Like ls/all and `thread <ref>`: the answer prints even when an
        # items file failed to parse, and the command exits 1.
        return 1 if load_errors else 0

    verb = args.navis_command
    active = [r for r in rows if not r["archived"]]
    archived_rows = [r for r in rows if r["archived"]]
    # Both the empty answer and the listing below are shaped by items the
    # scan skipped for having no id; the note rides stderr like every
    # other notice on this run (stdout owes only the piped answer).
    idless_note = _navis_idless_note(project)
    if not rows:
        print("no Navis: no `<!--navi: text-->` marker in any item body")
        if idless_note:
            print(idless_note, file=sys.stderr)
        return 1 if load_errors else 0
    if verb == "all":
        print(f"{len(active)} Navis (active), {len(archived_rows)} archived:")
    else:
        print(f"{len(active)} Navis:")
    for number, row in enumerate(rows, 1):
        # Numbers address the Show-all list (`all`'s printout, active
        # first), so every row `all` prints is addressable by number --
        # `ls` prints the active prefix with those same numbers.
        if row["archived"] and verb == "ls":
            continue
        src = row["source"]
        # The 6-char key prefix is the Navi's display name (§5); a keyless
        # marker (a --no-write run) shows no key column.
        short = f"{row['key'][:6]} " if row["key"] else ""
        if src.get("marker_found") is False:
            where = f"marker not found ({src['file']}:{src['line']})"
        else:
            where = f"{src['item']} ({src['file']}:{src['line']})"
        tag = " [archived]" if row["archived"] else ""
        print(f"  {number}. {short}{row['text']}  {where}{tag}")
    if verb == "all" and not archived_rows:
        print("  archived: none")
    if idless_note:
        print(idless_note, file=sys.stderr)
    return 1 if load_errors else 0


def _split_logical(project: Project, target: str) -> str:
    """Resolve a `refdes split <file>` argument to a logical (chunk-1)
    path: a chunk name resolves through its manifest (§3: the argument
    names a chunk, its logical file, or a not-yet-split file)."""
    rel = posixpath.normpath(target.replace(os.sep, "/"))
    return split_mod.logical_file_of(project, rel)


def _split_by_overrides(args) -> tuple[dict, str | None]:
    """The `--by` flags as trigger-field overrides for this run (§3: given
    flags override config). The design doc's `--by numbers=` / `--by
    dates=` spellings are accepted as aliases of `id-range=` /
    `date-span=`."""
    overrides: dict = {}
    for spec in args.by or []:
        key, sep, value = spec.partition("=")
        key, value = key.strip().lower(), value.strip()
        if not sep:
            return {}, (
                f"--by {spec!r}: expected KEY=VALUE -- entries=N, lines=N, "
                "id-range=N, date-span=TOK (aliases: numbers=N, dates=TOK)"
            )
        if key in ("date-span", "dates"):
            if dates_mod.parse_span(value) is None:
                return {}, f"--by {spec!r}: expected a span like 30d, 8w, 3mo, 1y"
            overrides["date_span"] = value
            continue
        field = {
            "entries": "max_entries",
            "lines": "max_lines",
            "id-range": "number_range",
            "numbers": "number_range",
        }.get(key)
        if field is None:
            return {}, (
                f"--by {key!r}: expected entries, lines, id-range or "
                "date-span (aliases: numbers, dates)"
            )
        try:
            number = int(value)
        except ValueError:
            number = 0
        if number < 1:
            return {}, f"--by {spec!r}: expected a positive whole number"
        overrides[field] = number
    return overrides, None


def _split_diag_multiset(project: Project, files: set[str] | None) -> list:
    return sorted(
        (d.level, d.message)
        for d in project.diagnostics
        if files is None or d.file in files
    )


def _split_verify(
    before_pr: Project, after_pr: Project, logical: str, before_files: set[str]
) -> list[str]:
    """The §3 verification, in memory: reparse equality of the logical
    file's items (ids, fields, links, body -- everything §4 says travels
    inside verbatim entry bytes, sealed content hashes included), and no
    drift in the parse diagnostics."""
    problems: list[str] = []

    def fingerprints(pr: Project) -> dict:
        out: dict[str, list] = {}
        for item in pr.local_items:
            if (
                item.source_file
                and split_mod.logical_file_of(pr, item.source_file) == logical
            ):
                out.setdefault(item.id, []).append(split_mod.item_fingerprint(item))
        return out

    before, after = fingerprints(before_pr), fingerprints(after_pr)
    if sorted(before) != sorted(after):
        missing = sorted(set(before) - set(after))
        extra = sorted(set(after) - set(before))
        problems.append(
            "the chunks do not reparse to the file's items"
            + (f": missing {', '.join(missing)}" if missing else "")
            + (f"; unexpected {', '.join(extra)}" if extra else "")
        )
    for item_id in sorted(set(before) & set(after)):
        if before[item_id] != after[item_id]:
            problems.append(
                f"{item_id} reparses with different content in the chunks"
            )
    if _split_diag_multiset(before_pr, before_files) != _split_diag_multiset(
        after_pr, None
    ):
        problems.append("the chunks change the parse diagnostics")
    return problems


def _split_merge(project: Project, logical: str, group: dict, dry_run: bool) -> int:
    """--undo (and `refdes merge`): merge all chunks back into the
    original, byte for byte (§5), verified against the recorded
    `split_of:` and reparsed before a single file is written."""
    if not group:
        print(f"{logical} is not split; nothing to merge", file=sys.stderr)
        return 2
    try:
        merged = split_mod.merge_chunks(project, logical)
    except split_mod.SplitError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    problems: list[str] = []
    staged_dir = None
    try:
        staged, staged_dir = split_mod.staged_project(
            project, {logical: merged.decode("utf-8")}
        )
        problems = _split_verify(project, staged, logical, set(group) | {logical})
    finally:
        if staged_dir is not None:
            shutil.rmtree(staged_dir, ignore_errors=True)
    for message in problems:
        print(f"{message} -- nothing was written", file=sys.stderr)
        return 2
    if dry_run:
        print(
            f"merge of {logical} verified: {len(group)} chunks, "
            f"{len(merged)} bytes, split_of matches -- no files written "
            "(--dry-run)"
        )
        return 0
    textio.atomic_write_text(
        os.path.join(project.root, *logical.split("/")), merged.decode("utf-8")
    )
    for rel, chunk in group.items():
        if chunk.part > 1:
            os.remove(os.path.join(project.root, *rel.split("/")))
    print(f"merged {len(group)} chunks into {logical}")
    return 0


def cmd_split(args) -> int:
    """`refdes split` (docs/design/file-splitting.md §3): plan the cut,
    verify the whole result in memory, and write nothing until every
    file is proven -- the revise.apply() safety model on a file set.
    Chunk files land first, chunk 1 (the truncation of the original)
    last, so a mid-run crash never truncates the pre-split file."""
    if args.no_write:
        # split carries its own --dry-run; --no-write is the promise to
        # run read-only, and a split is not a read-only operation.
        return _refuse_no_write("refdes split", "source files")
    project, _stale = _load(args)
    overrides, by_error = _split_by_overrides(args)
    if by_error:
        print(by_error, file=sys.stderr)
        return 2
    logical = _split_logical(project, args.file)
    group = {
        rel: chunk
        for rel, chunk in project.split_chunks.items()
        if split_mod.logical_file_of(project, rel) == logical
    }
    if args.undo:
        if args.by:
            print("--by does not apply to --undo", file=sys.stderr)
            return 2
        return _split_merge(project, logical, group, args.dry_run)
    if args.by and args.replan:
        print(
            "--replan re-cuts to the configured triggers; pass --by on a "
            "plain 'refdes split' to override them for one run",
            file=sys.stderr,
        )
        return 2
    if group and not args.replan:
        print(
            f"{logical} is already split into {len(group)} chunks -- "
            f"'refdes split {logical} --replan' re-cuts it, "
            f"'refdes split {logical} --undo' merges it back",
            file=sys.stderr,
        )
        return 2
    if args.replan and not group:
        print(
            f"{logical} is not split; --replan re-cuts an existing split",
            file=sys.stderr,
        )
        return 2

    staged_dir = staged2_dir = None
    try:
        if group:
            try:
                merged = split_mod.merge_chunks(project, logical)
            except split_mod.SplitError as exc:
                print(str(exc), file=sys.stderr)
                return 2
            original = merged.decode("utf-8")
            digest = next(iter({chunk.split_of for chunk in group.values()}))
        else:
            path = os.path.join(project.root, *logical.split("/"))
            if not os.path.isfile(path):
                print(f"no such file: {logical}", file=sys.stderr)
                return 2
            with open(path, "r", encoding="utf-8", newline="") as fh:
                original = fh.read()
            digest = split_mod.split_of_bytes(original.encode("utf-8"))

        types = {
            item.type
            for item in project.local_items
            if item.source_file
            and split_mod.logical_file_of(project, item.source_file) == logical
        }
        triggers = project.split.triggers_for(logical, types)
        if overrides:
            triggers = replace(triggers, **overrides)
        if args.at_markers:
            triggers = replace(triggers, markers=True)
        if not triggers.active():
            print(
                f"no split triggers configured for {logical}: pass --by "
                "entries=N (also lines=N, id-range=N, date-span=TOK) or "
                "--at-markers, or set split: in refdes-project.yaml",
                file=sys.stderr,
            )
            return 2

        staged, staged_dir = split_mod.staged_project(project, {logical: original})
        yaml_items = None
        if logical.endswith((".yaml", ".yml")):
            yaml_items = [
                item for item in staged.local_items if item.source_file == logical
            ]
        plan = split_mod.plan_split(
            staged,
            logical,
            original,
            triggers,
            triggers.markers,
            yaml_items=yaml_items,
        )
        if plan is None:
            print(f"{logical} has no entries to split")
            return 0
        if not plan.cuts:
            print(f"{logical} is under every configured split limit; nothing to do")
            return 0
        blobs = split_mod.build_chunks(logical, original, plan, digest)

        # The §3 discipline: prove every file before writing any.
        recon = b"".join(split_mod.strip_blob(blob) for blob in blobs)
        if recon != original.encode("utf-8"):
            print(
                "internal error: the chunk arithmetic did not reproduce the "
                "original bytes -- nothing was written",
                file=sys.stderr,
            )
            return 2
        staged_chunks, staged2_dir = split_mod.staged_project(
            project, {blob.rel: blob.text for blob in blobs}
        )
        for message in _split_verify(staged, staged_chunks, logical, {logical}):
            print(f"{message} -- nothing was written", file=sys.stderr)
            return 2

        count = len(blobs)
        title = f"{logical}: {count} chunks (split_of {digest[:12]}...)"
        print(f"planned split of {title}" if args.dry_run else f"split of {title}")
        for blob in blobs:
            ids = f"{blob.first_id}..{blob.last_id}" if blob.first_id else "(no ids)"
            print(
                f"  {blob.rel}  part {blob.part}/{count}  {ids}  {blob.lines} lines"
            )
        if args.dry_run:
            print("no files written (--dry-run)")
            return 0
        for blob in blobs[1:]:
            textio.atomic_write_text(
                os.path.join(project.root, *blob.rel.split("/")), blob.text
            )
        textio.atomic_write_text(
            os.path.join(project.root, *blobs[0].rel.split("/")), blobs[0].text
        )
        keep = {blob.rel for blob in blobs}
        for rel in group:
            if rel not in keep:
                os.remove(os.path.join(project.root, *rel.split("/")))
        return 0
    finally:
        for tmp in (staged_dir, staged2_dir):
            if tmp is not None:
                shutil.rmtree(tmp, ignore_errors=True)


def cmd_merge(args) -> int:
    """`refdes merge <file>`: the alias of `refdes split <file> --undo` (§3)."""
    args.undo = True
    args.by = None
    args.at_markers = False
    args.replan = False
    args.dry_run = False
    return cmd_split(args)


def _version_line() -> str:
    """The `--version` output: the installed package's own version, or an
    honest admission when running from a raw checkout with nothing installed.
    Never raises -- a version flag that dies with a traceback is worse than
    one that says it does not know."""
    try:
        return f"refdes {get_version()}"
    except PackageNotFoundError:
        return "refdes (version unknown -- not installed as a package)"


# P12 (docs/design/vocabulary-review.md): `revise` was renamed `rename`, because
# `revise` and `revision` are two letters apart and do unrelated things. The old
# name is kept as a hidden alias until the next minor release.
REVISE_ALIAS_NOTE = (
    "`refdes revise` is now `refdes rename`; `revise` will be removed in the "
    "next minor release"
)


def _hide_command(sub, name: str) -> None:
    """Keep a working subcommand out of `refdes --help`.

    Not what argparse's own mechanism does for a subparser, verified on this
    Python (3.13.5, /usr/lib/python3.13/argparse.py): `help=argparse.SUPPRESS`
    hides an *option*, but a subcommand's row is emitted by `_format_action`,
    which never consults SUPPRESS and so prints the sentinel itself as the row's
    help text; and the usage line's `{a,b,c}` list is built from the parser map,
    which is also what dispatches the alias. Both are corrected here -- the row
    is dropped from the choices list, and the metavar is pinned to the commands
    that are still shown, in the order argparse would have shown them.
    """
    sub._choices_actions[:] = [
        choice for choice in sub._choices_actions if choice.dest != name
    ]
    sub.metavar = "{" + ",".join(cmd for cmd in sub.choices if cmd != name) + "}"


def _add_rename_arguments(parser) -> None:
    """The arguments of `refdes rename`, added to it and to the hidden
    `revise` alias by the same call, so the two cannot drift."""
    parser.add_argument(
        "mapping",
        help=(
            "path to a YAML file with types:/merge_types:/fields:/links:/prefixes:/"
            "citation_keys: changes -- any other top-level section is refused"
        ),
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="show what would change without writing"
    )


def main(argv: list[str] | None = None) -> int:
    _fix_console()

    parser = argparse.ArgumentParser(
        prog="refdes",
        description="Reference documentation for hardware design decisions.",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=_version_line(),
        help="show the installed version and exit",
    )
    parser.add_argument("-c", "--config", help="path to refdes-project.yaml")
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="never modify anything under items/ or .refdes/ -- suppresses "
        "key minting, link/check expansion to composite form, "
        ".refdes/schema.json regeneration, seal recording, "
        "board/workspace membership manifest, baseline stamping, "
        "and the ID ledger (.refdes/ids.yaml); explicit write commands "
        "either report what would change (id, rename, calc-rewrite, "
        "stub-tests, revision, release, keys adopt, standard upgrade) or "
        "refuse (fetch, init, "
        "standard add-preset/remove-preset, "
        "former-ids propose --confirm, history capture/redact/"
        "migrate-seals). 'refdes build --no-write' still "
        "writes the site -- that is the command's own output, not a side effect",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser(
        "serve",
        # Abbreviations are off here for one reason: `--token` is a prefix of
        # `--token-file`, and argparse would happily accept `--token=<t>` as the
        # latter -- turning "no flag can carry a token" (docs/design/
        # editor-vscode-adapter.md §3.2 row 4, pinned by
        # tests/test_vscode_adapter_contract.py) into a launch URL written to a
        # file named after the token.
        allow_abbrev=False,
        help="serve the rendered site and a browser editor on 127.0.0.1",
        description="Load this one project and serve two surfaces on a "
        "127.0.0.1 port (ephemeral by default, --port to pin one): the rendered "
        "site as a preview (rebuilt into an OS temp directory, never _site/) at "
        "/preview/, and the "
        "editor at /edit/. The launch URL carries a random per-launch token "
        "that gates every read and write. Loading is side-effect-free: no "
        "key minted, no link expanded, nothing sealed, and no file under "
        "items/ or .refdes/ touched. Edits made outside the browser are "
        "picked up by polling.",
    )
    p_serve.add_argument(
        "--no-open", action="store_true", help="print the launch URL but do not open a browser"
    )
    p_serve.add_argument(
        "--port",
        metavar="PORT",
        type=_serve_port_arg,
        help="bind this exact 127.0.0.1 port instead of an ephemeral one; a port "
        "something else holds is an error and exit 2, never a silent fallback to "
        "another port",
    )
    p_serve.add_argument(
        "--token-file",
        metavar="PATH",
        help="write this launch's URL (which carries the launch token) to PATH "
        "with owner-only permissions, so a script reads the credential instead "
        "of scraping stdout; removed when serve stops cleanly -- on Ctrl+C or "
        "on a SIGTERM (kill $pid), not on a hard kill (kill -9), which cannot "
        "be caught",
    )
    p_serve.set_defaults(func=cmd_serve)

    p_build = sub.add_parser("build", help="render the HTML site and items.json")
    p_build.add_argument("-o", "--out", help="output directory (overrides site.out)")
    p_build.add_argument(
        "--keep-going", action="store_true", help="exit 0 even when there are errors"
    )
    p_build.add_argument(
        "--reseal",
        nargs="?",
        const=seal_mod.RESEAL_ALL,
        default=None,
        metavar="BOARD",
        help="accept edits/removals of sealed append-only entries (persisted in "
        "the seal file and shown in `audit`); "
        "bare, this accepts every board's edits, or name one board to scope it, "
        "e.g. --reseal power. A `sealing: history` type has nothing to reseal "
        "and is left untouched",
    )
    p_build.add_argument(
        "--accept-board-move",
        action="store_true",
        help="accept a recorded board or workspace change for an item "
        "(recorded in `audit`)",
    )
    p_build.add_argument(
        "--dry-run",
        action="store_true",
        help="render the site without sealing (unlike id/rename/stub-tests, "
        "this still writes real, browsable HTML -- only the seal-recording "
        "side effect on not-yet-sealed log entries is skipped; the output "
        "is watermarked as a draft)",
    )
    p_build.add_argument(
        "--require-citations",
        action="store_true",
        help="promote citation pin-state diagnostics to errors (CI): an "
        "unpinned citation (info today), a keep_copy: citation whose cached "
        "blob is missing (warning today), a local citation changed since it "
        "was pinned, a SOURCE FILE CHANGED pin on a file feeding source() "
        "values, and a section:/page: the lockfile cannot resolve (all "
        "warnings today). Citation warnings outside this list stay warnings "
        "-- inconsistent keep_copy:, a citation path whose case differs "
        "from the file on disk, a page: that disagrees with its resolved "
        "section: -- and a corrupt cache blob or missing cited file is "
        "already an error everywhere",
    )
    p_build.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="also show info-level diagnostics (routine states hidden by default)",
    )
    p_build.set_defaults(func=cmd_build)

    p_check = sub.add_parser(
        "check",
        help="validate without rendering",
        description="Validate the project without rendering a site: parse every "
        "item, resolve links, run calcs and checks, and verify (but never create "
        "or update) append-only seals and board-drift records. What any of that "
        "protects depends on the type's `sealing:`: a `sealing: build` type is "
        "sealed only once 'build' has run over the entry, so an entry that has "
        "never been built has none, however many clean runs of this command it "
        "has behind it, while a `sealing: history` type -- the bundled "
        "hardware@3 `log` -- is never sealed at all, and is protected instead by "
        "the snapshot 'refdes history capture' writes into '.refdes/history/', "
        "an entry that has never been captured having no protection of its own. "
        "Exits non-zero on any error. This command "
        "writes nothing of the project's own -- no site, no seal, no board or "
        "citation manifest, no baseline. Loading the project does write, and "
        "this command loads it like every other: surrogate 'key:' fields on "
        "items that lack one, bare link references normalised to "
        "'DISPLAY-ID@key' composites, and '.refdes/schema.json', the gitignored "
        "editor-completion schema. Those are reported as they happen, and "
        "'--no-write' skips them entirely "
        f"({docs_url_mod.SURROGATE_KEYS_DOCS}).",
    )
    p_check.add_argument(
        "--refresh",
        action="store_true",
        help="also re-fetch every pinned citation and report drift (network; "
        "writes nothing). A pinned citation whose bytes cannot be obtained -- "
        "network down, DNS failure, connection refused, timeout, or an HTTP "
        "error status -- fails the run, because drift was not verified for it; "
        f"see {citations_mod.ALLOW_UNREACHABLE_FLAG}",
    )
    p_check.add_argument(
        citations_mod.ALLOW_UNREACHABLE_FLAG,
        dest="allow_unreachable",
        action="store_true",
        help="with --refresh, downgrade every citation that could not be "
        "re-fetched to a warning, so the exit code reflects only real findings "
        "-- drift, and real project errors. What you give up: the guarantee "
        "that --refresh reached every pinned source. Whatever could not be "
        "fetched is left unverified, and a datasheet deleted at the vendor "
        "passes exactly as a laptop with no network does. Without --refresh "
        "this does nothing.",
    )
    p_check.add_argument(
        "--board",
        metavar="NAME",
        help="only report diagnostics for one board's own items -- the whole "
        "project still parses and resolves links, so a cross-board reference "
        "is still checked, just not necessarily shown",
    )
    p_check.add_argument(
        "--workspace",
        metavar="NAME",
        help="only report diagnostics for one workspace's own items -- same "
        "report-filter posture as --board, and combinable with it",
    )
    p_check.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="also show info-level diagnostics (routine states hidden by default)",
    )
    p_check.set_defaults(func=cmd_check)

    p_revision = sub.add_parser(
        "revision",
        help="stamp an internal checkpoint baseline",
        description="Cut an internal checkpoint: stamps "
        ".refdes/baselines/<name>.yaml unconditionally, modulo the "
        "unconditional error floor (the same one 'check' already has). No "
        "readiness gate. Takes exactly one argument (the name); the global "
        "--no-write flag is accepted to report what would be stamped without "
        "writing.",
    )
    p_revision.add_argument("name", help="baseline name, e.g. rev-b")
    p_revision.set_defaults(func=cmd_revision)

    p_release = sub.add_parser(
        "release",
        help="run the readiness gate and stamp a baseline if it passes",
        description="Run the full readiness gate (release_gate: in "
        "refdes-project.yaml) and stamp .refdes/baselines/<name>.yaml only "
        "if every enabled rule passes. The rules are "
        + ", ".join(lifecycle_mod.RULE_NAMES[:-1])
        + ", and " + lifecycle_mod.RULE_NAMES[-1]
        + ". On failure, "
        "nothing is written and the blocking rules are printed. Running this "
        "when the project "
        "isn't ready *is* the check -- there is no --dry-run. Takes exactly "
        "one argument (the name); the global --no-write flag is accepted to "
        "report what would be stamped without writing.",
    )
    p_release.add_argument("name", help="baseline name, e.g. rev-b")
    p_release.set_defaults(func=cmd_release)

    p_index = sub.add_parser(
        "index",
        help="print the project's machine-readable JSON payload to stdout, "
        "without rendering the site",
        description="Print the resolved project as one JSON document on stdout, "
        "rendering no HTML: the machine-readable payload the VS Code extension "
        "and other editor tooling read instead of scraping the site or the item "
        "files. Always present: title, version, coverage, types, items (with "
        "their fields, links, backlinks, calcs, checks, content hash and "
        "source file:line), next_ids and diagnostics; boards and workspaces "
        "when the project declares those registries, threads when it has any, "
        "navis when it has Navis markers, and a captured/edited_after_captured "
        "pair on items in the captured-history store. Does everything 'refdes "
        "check' does and emits the "
        "export in place of a report, because a tool that refreshes on every "
        "save cannot wait on a whole site build. An item file that fails to "
        "parse is reported on stderr while the JSON for everything that did "
        "load is still printed on stdout, and the command still exits 0 -- the "
        "extension discards a non-zero index outright, so a half-typed file "
        "must not blank the editor.",
    )
    p_index.add_argument(
        "--compact", action="store_true", help="minified output, for tooling"
    )
    p_index.set_defaults(func=cmd_index)

    p_ls = sub.add_parser(
        "ls",
        help="list existing items: id, type, [workspace,] board, title -- filterable",
        description="A filterable, human-readable listing of existing items, as "
        "aligned text: id, type, workspace, board, title -- the workspace column "
        "only on a project that declares workspaces:, so the --workspace filter "
        "below is discoverable from the listing it filters. Workspace comes "
        "before board because it groups it one level up. An item in no "
        "workspace leaves that column blank, which is also how it behaves when "
        "you filter: no name passed to --workspace will ever match it. A "
        "project with no workspaces: registry has no workspace for any item, so "
        "it gets no column and byte-identical output. Every filter combines as "
        "a plain AND, and an unknown --type/--board/--workspace name is "
        "answered with 'no items match' (exit 0), the way a query command "
        "answers a typo rather than with a registry error. An items file that "
        "fails to parse is printed to stderr and exits 1 with the listing "
        "intact. --keys adds the surrogate-key column (blank for an item with "
        "no minted key); the plain listing it opts out of is byte-identical "
        "to the one people and scripts already parse.",
    )
    p_ls.add_argument(
        "query", nargs="*",
        help="free text, matched against id, title, tags: and former_ids: "
        "(case-insensitive)",
    )
    p_ls.add_argument("--type", help="only items of this type")
    p_ls.add_argument("--board", help="only items on this board")
    p_ls.add_argument("--workspace", help="only items in this workspace")
    p_ls.add_argument("--file", help="only items declared in this source file")
    p_ls.add_argument("--tag", help="only items with a tag containing this text")
    p_ls.add_argument(
        "--keys",
        action="store_true",
        help="add the surrogate-key column: each item's key as `refdes index` "
        "reports it (items[].key), blank when it has none -- the key to paste "
        "into a composite `ID@key` pin. Without the flag the listing is "
        "byte-identical to before this column existed.",
    )
    p_ls.set_defaults(func=cmd_ls)

    p_thread = sub.add_parser(
        "thread",
        help="one thread's view: tip, capture line, tasks with age, derived rows",
        description="The thread view of docs/design/living-notes.md section 6 as "
        "a command. Any entry id or surrogate key on the thread names it, and "
        "resolves to the thread that entry belongs to. The answer is the same "
        "threads_projection answer the index payload carries -- this renders "
        "one entry of it and computes no fold of its own. The authored task "
        "block at each open tip and the labelled derived block are two "
        "separate groups with separate numbering (derived rows are "
        "self-closing, carry no numbers, and are never written back); every "
        "open task prints the entry that declared it and that entry's date; "
        "a folded verdict prints with its tip's tasks rather than alone; a "
        "fork prints one block per open tip and never a single current "
        "status. Open-task ages are absolute without --as-of -- a relative "
        "span appears only when you name the date to measure against, so the "
        "bytes never depend on the wall clock. An unknown ref, or a ref with "
        "no follows: edge either way, is an error with exit 2. Under --json "
        "every entry carries its surrogate key (null when it has none); "
        "--keys prints the text header's labels in composite ID@key form.",
    )
    p_thread.add_argument(
        "ref", help="any entry id or surrogate key on the thread"
    )
    p_thread.add_argument(
        "--json",
        action="store_true",
        help="print the thread's projection entry as JSON",
    )
    p_thread.add_argument(
        "--as-of",
        metavar="DATE",
        help="render open-task ages relative to DATE instead of absolute "
        "dates only (not combinable with --json)",
    )
    p_thread.add_argument(
        "--keys",
        action="store_true",
        help="print the header's labels in composite ID@key form -- the pins "
        "a merge of items files needs (under --json, entries carry key "
        "regardless: this flag changes the text view's header only)",
    )
    p_thread.set_defaults(func=cmd_thread)

    p_navis = sub.add_parser(
        "navis",
        help="list and show the project's Navis (flying notes in item bodies)",
        description="A Navi is one hand-authored `<!--navi: text-->` comment "
        "in an item body: a flying note the published page consumes, and "
        "which the tool scans into one project-wide list "
        "(in-prog-logs/navis-design-20261025.md). ls lists the active "
        "markers ordered by (file, line), all is the Show-all (active "
        "first, archived appended), show prints one Navi in full, and "
        "archive/restore move one Navi between the two states by writing "
        "and deleting its gzip record under .refdes/navis/ -- never an "
        "item byte (§7.3). Every verb addresses a Navi the same way: its "
        "ls/Show-all number, its full 11-character key, or a 6-10-character "
        "key prefix (keys mint themselves on the writable load). A project "
        "with no Navis is a clean exit 0; a selector that names nothing is "
        "exit 2.",
    )
    navis_sub = p_navis.add_subparsers(dest="navis_command", required=True)
    navis_sub.add_parser(
        "ls",
        help="list the active Navis",
        description="Every marker in any item body that has no archive "
        "record (the active list, design §4), ordered by (file, line), "
        "as `N. text  DISPLAY-ID (file:line)`. Malformed markers print as "
        "warnings on stderr with their file:line -- the listing never "
        "hides the reason a marker it does not list is missing. Archived "
        "Navis are `all`'s.",
    )
    navis_sub.add_parser(
        "all",
        help="the Show-all: active Navis, then the archived ones labelled",
        description="The active list, then the archived rows (design §11: "
        "`all` distinguishes the two states) -- each numbered with its "
        "selector number, archived rows labelled. The numbers run over "
        "the whole Show-all list, so `show`/`archive`/`restore` address "
        "any row printed here.",
    )
    p_navis_show = navis_sub.add_parser(
        "show",
        help="one Navi in full: text, key, source",
        description="One Navi by its `ls` ordinal (1-based) or its full "
        "11-character key. A keyless marker's key line says so. An unknown "
        "selector is exit 2, naming the valid selectors.",
    )
    p_navis_show.add_argument(
        "navi", help="an ls number (1-based) or a full 11-character key"
    )
    p_navis_archive = navis_sub.add_parser(
        "archive",
        help="archive one Navi (writes the .refdes/navis/ record)",
        description="Removal is archival (design §2.2): writes the Navi's "
        "gzip record under .refdes/navis/ (snapshot text, source, key -- "
        "§6) and leaves the marker in the body inert (the pointer stops "
        "linking; Show-all reveals it, restore reactivates it). Writes "
        "only under .refdes/navis/: no item byte, hash, seal, or history "
        "content changes (§7.3). --no-write refuses. Refused while an "
        "editor transaction is in flight (§12). The same selector as "
        "show: ls/Show-all number, full key, 6-10-character key prefix.",
    )
    p_navis_archive.add_argument(
        "navi", help="an ls/Show-all number, a full key, or a key prefix"
    )
    p_navis_restore = navis_sub.add_parser(
        "restore",
        help="restore one archived Navi (removes its archive record)",
        description="Delete the archive record (§9): the marker, if the "
        "scan still finds it, is active again with its CURRENT text. "
        "A Navi that is not archived is exit 2 (nothing to restore); an "
        "archived orphan (record, no marker) is exit 1 and refuses -- "
        "writing a marker back would edit a body, which §2.3 forbids. "
        "Same posture as archive: store-only writes, --no-write refuses, "
        "journal refuses.",
    )
    p_navis_restore.add_argument(
        "navi", help="an ls/Show-all number, a full key, or a key prefix"
    )
    p_navis.set_defaults(func=cmd_navis)

    p_work = sub.add_parser(
        "work",
        help="the project-wide worklist: open tasks at every thread tip, plus derived gaps",
        description="The whole-project worklist of docs/design/living-notes.md "
        "section 5 as a command. Two structurally separate groups with separate "
        "numbering: the authors' own open tasks at each thread tip (numbered, "
        "one block per tip; a fork prints every tip and no single current "
        f"status), then a labelled `{threads_mod.DERIVED_HEADING}` block of "
        "every gap that can be produced offline -- uncovered/unverified active "
        "requirements, proposed/on-hold verdicts, blocked-by cascades and stale "
        "blockers, failing checks, unpinned citations and missing kept copies, "
        "forked threads. Derived rows are unnumbered, carry no checkbox, exist "
        "only while their gap does, and are never written back. The thread half "
        "is the same threads_projection the index payload carries and `refdes "
        "thread` renders; the derived half is threads.project_derived over the "
        "whole project -- the command computes no fold, coverage stage, or check "
        "of its own. Remote citation drift is not here: it is networked "
        "(`citations.refresh`, under `check --refresh` only) and this command "
        "never touches the network. A read/list command, not a gate (H8 is the "
        "gate), so a non-empty worklist exits 0; it writes nothing beyond the "
        "load's own writes, which on a never-opened project are key minting "
        "and reference expansion in `items/`, the first capture of each new "
        "`follows:` edge into `.refdes/history/`, and the regenerated "
        ".refdes/schema.json.",
    )
    p_work.add_argument(
        "--json",
        action="store_true",
        help="print the worklist projection as JSON ({threads, derived})",
    )
    p_work.add_argument(
        "--as-of",
        metavar="DATE",
        help="render open-task ages relative to DATE instead of absolute "
        "dates only (not combinable with --json)",
    )
    p_work.set_defaults(func=cmd_work)

    p_id = sub.add_parser("id", help="allocate IDs for items that have none")
    p_id.add_argument("--dry-run", action="store_true", help="show without writing")
    p_id.set_defaults(func=cmd_id)

    p_fetch = sub.add_parser(
        "fetch",
        help="fetch and pin (optionally keep copies of) datasheet citations",
        description="The only command that touches the network. Fetches every "
        "remote path a `citations:` field declares (local ones are read from "
        "disk), records each sha256 and fetch time in the "
        "`.refdes/citations.yaml` lockfile, and keeps the bytes in "
        "`.refdes/copies/` for any remote citation that declares "
        "`keep_copy: true`. Already-pinned paths are skipped unless --update is "
        "given. A local file cited by a calc `source(\"path\", \"key\")` line "
        "also has each used key extracted and pinned in the lockfile; "
        "--update is how a changed file's new values are accepted.",
    )
    p_fetch.add_argument("--item", help="fetch only this item's citations")
    p_fetch.add_argument("--path", help="fetch only this citation path")
    p_fetch.add_argument(
        "--update", action="store_true", help="re-fetch even if already pinned"
    )
    p_fetch.set_defaults(func=cmd_fetch)

    p_audit = sub.add_parser(
        "audit",
        help="list suppressed fields, resealed entries, board/workspace moves, "
        "baseline diffs, and imports",
        description="List everything the build tracks but does not fail on: schema "
        "fields excluded from invalidation, item-level on_change overrides, "
        "outstanding append-only seal drift and durable accepted reseal history "
        "(--reseal), accepted and "
        "outstanding board and workspace moves (--accept-board-move), what's "
        "changed since the last revision and the last release (see 'refdes "
        "revision'/'refdes release'), and imported projects. Suppression is "
        "allowed; invisible suppression is not.",
    )
    p_audit.set_defaults(func=cmd_audit)

    p_recover = sub.add_parser(
        "recover",
        help="restore the project after an interrupted editor save "
        "(.refdes/editor-transaction/)",
        description="Restore the files an editor save was journaling when it died. "
        "While a `.refdes/editor-transaction/` journal is present, every "
        "project-loading command refuses (exit 2) -- the project may be "
        "half-applied, with some journaled replacements landed and some not. "
        "This restores every journaled file to the bytes the save recorded "
        "for it before touching anything (deleting files the save created, "
        "restoring files it rewrote), verifies the replacements it is rolling "
        "back against the recorded hashes, and clears the journal. A journal "
        "whose manifest is corrupt is refused with nothing changed (exit 2); "
        "the corrupt journal is kept. A clean project exits 0 and writes "
        "nothing.",
    )
    p_recover.set_defaults(func=cmd_recover)

    p_init = sub.add_parser(
        "init",
        help="write a minimal refdes-project.yaml that points at the standard",
        description="Write a minimal refdes-project.yaml in the current directory -- "
        "site:/standard:/id: only, no types:/link_types:/sets: -- plus "
        ".vscode/settings.json wiring up schema completion for items/**/*.yaml. "
        "standard: points at the standard library rather than copying it; "
        "<latest> is resolved to a concrete pinned integer, never written as "
        "the literal word 'latest'.",
    )
    p_init.add_argument(
        "--standard",
        default="hardware",
        metavar="NAME",
        help="base standard to pin (default: hardware), or 'none' for the "
        "fully self-declared escape hatch (today's pre-standard behavior)",
    )
    p_init.add_argument(
        "--preset",
        action="append",
        metavar="NAME",
        help="layer a preset on top of the base (repeatable). Requires a base "
        "standard -- combining with --standard none is a load-time error, "
        "since every preset's types target base types.",
    )
    p_init.set_defaults(func=cmd_init)

    p_new = sub.add_parser(
        "new",
        help="print a starter item for one type to stdout",
        description="Scaffold a starter item's front matter (or, with --list, "
        "a starter list file) for TYPE, generated "
        "from the identical resolved schema 'refdes schema --json' emits -- not "
        "a second, hand-maintained template that could drift from it. Prints to "
        "stdout; redirect it where you want the item to live, e.g. "
        "'refdes new log > items/power/log-005.md'.",
    )
    p_new.add_argument("type", help="an item type in the merged schema, standard or project-defined")
    p_new.add_argument(
        "--list",
        action="store_true",
        help="print a list-file skeleton (defaults: plus one empty entry) "
        "instead of a single item -- redirect it into place, e.g. "
        "'refdes new component --list > items/power/candidates.yaml'",
    )
    p_new.set_defaults(func=cmd_new)

    p_schema = sub.add_parser(
        "schema",
        help="print the project's merged JSON Schema, or type/link graph, to stdout",
        description="Emit the project's actual merged schema -- base at its "
        "pinned version, plus selected presets, plus the project overlay -- "
        "as JSON Schema (--json, the default; the same schema is written to "
        ".refdes/schema.json by every command that loads the project, this is "
        "the explicit standalone form) or as one connection diagram per "
        "type, each a standalone SVG document (--graph): generated from the "
        "resolved schema so it can't go stale the way a hand-drawn diagram "
        "would the moment a preset or overlay changes a verb, and drawn "
        "here rather than handed to Mermaid or graphviz so the picture "
        "needs no renderer beyond a browser. Each drawing shows one type "
        "and its own connections: types that may point at it on the left, "
        "types it points at on the right, verbs labelled on the arrows. "
        "With TYPE, draw only that type's diagram; without it, every "
        "type's in turn.",
    )
    p_schema.add_argument(
        "--json", action="store_true", help="JSON Schema output (the default)"
    )
    p_schema.add_argument(
        "--graph",
        action="store_true",
        help="draw each type's connection diagram as an SVG document, to stdout",
    )
    p_schema.add_argument(
        "type",
        nargs="?",
        default=None,
        help="with --graph: draw only this type's diagram",
    )
    p_schema.set_defaults(func=cmd_schema)

    p_standard = sub.add_parser(
        "standard",
        help="add or remove a preset from standard.presets:",
        description="Change standard.presets: with validation and reporting. "
        "Hand-editing standard.presets: directly and re-running 'refdes build' "
        "does exactly the same thing -- these commands exist for the "
        "validation and reporting step, not because the underlying operation "
        "needs a command.",
    )
    standard_sub = p_standard.add_subparsers(dest="standard_command", required=True)

    p_add_preset = standard_sub.add_parser(
        "add-preset", help="validate a preset name and add it to standard.presets:"
    )
    p_add_preset.add_argument("name")
    p_add_preset.set_defaults(func=cmd_standard_add_preset)

    p_remove_preset = standard_sub.add_parser(
        "remove-preset",
        help="remove a preset from standard.presets:, reporting what breaks first",
    )
    p_remove_preset.add_argument("name")
    p_remove_preset.set_defaults(func=cmd_standard_remove_preset)

    p_standard_upgrade = standard_sub.add_parser(
        "upgrade",
        help="move a pinned standard forward, rewriting item files and "
        "standard.version: to match",
        description="Chain the bundled standard's own migration.yaml files, "
        "one version at a time, from the project's currently pinned "
        "standard.version: up to --to N -- each step rewrites item files "
        "for that version's own rename, bumps standard.version: to match, "
        "and carries content hashes forward in every stamped baseline and "
        "seal so the rename doesn't look like a content change. Never "
        "merges steps: a multi-version jump is always applied as its full "
        "chain of individual deltas, in order. Refuses the failing step, "
        "rolling it back cleanly rather than guessing at an ambiguous or "
        "ill-formed one; earlier steps in the chain stay applied. "
        "--dry-run prints the whole plan -- the per-file rewrites, the "
        "standard.version: bump, and the baselines and seals whose hashes "
        "would be carried forward -- and writes nothing.",
    )
    p_standard_upgrade.add_argument(
        "--to", type=int, required=True, metavar="N",
        help="target standard.version: to upgrade to",
    )
    p_standard_upgrade.add_argument(
        "--dry-run", action="store_true",
        help="show the complete plan without writing",
    )
    p_standard_upgrade.set_defaults(func=cmd_standard_upgrade)

    p_keys = sub.add_parser(
        "keys",
        help="manage immutable surrogate-key storage",
    )
    keys_sub = p_keys.add_subparsers(dest="keys_command", required=True)
    p_keys_adopt = keys_sub.add_parser(
        "adopt",
        help="transactionally adopt key-keyed baselines and seals",
        description="Mint every missing local key, expand structured links, "
        "re-key every baseline and seal file, then reload and fully validate "
        "the project. Any failure restores every touched file.",
    )
    p_keys_adopt.add_argument(
        "--dry-run", action="store_true", help="show the complete plan without writing"
    )
    p_keys_adopt.set_defaults(func=cmd_keys_adopt)

    p_keys_restore = keys_sub.add_parser(
        "restore",
        help="restore explicitly supplied original item keys",
        description="After checking git history to confirm each item's identity, "
        "supply DISPLAY-ID@ORIGINAL-KEY for every lost or regenerated key. "
        "Validate the proposed project before writing and reload afterwards; "
        "any failure restores the original files. References and history are "
        "not rewritten. Refuses keys already owned by another item, current "
        "keys recorded in history, and -- where a baseline records the key "
        "under a different title or content hash than the item it is being "
        "moved onto -- that restore too, since it would hand the old item's "
        "references to an unrelated one; --force overrides that one refusal. "
        "Supply multiple targets to repair them together.",
    )
    p_keys_restore.add_argument("targets", nargs="+", metavar="DISPLAY-ID@ORIGINAL-KEY")
    p_keys_restore.add_argument(
        "--dry-run", action="store_true", help="validate the complete plan without writing"
    )
    p_keys_restore.add_argument(
        "--force",
        action="store_true",
        help="restore even when the most recent baseline recording the key "
        "shows different content than the item it is being moved onto -- for "
        "the same item edited since the baseline was stamped",
    )
    p_keys_restore.set_defaults(func=cmd_keys_restore)

    p_split = sub.add_parser(
        "split",
        help="split a large item file into manifest-carrying chunks "
        "(--undo merges them back byte for byte)",
    )
    p_split.add_argument("file", help="the file, a chunk, or a logical split path")
    p_split.add_argument(
        "--by",
        action="append",
        metavar="KEY=VALUE",
        help="cut trigger for this run, repeating: entries=N, lines=N, "
        "id-range=N, date-span=TOK (aliases: numbers=N, dates=TOK); "
        "overrides the split: config",
    )
    p_split.add_argument(
        "--at-markers",
        action="store_true",
        help="cut where manual 'split: true' marker blocks sit",
    )
    p_split.add_argument(
        "--undo",
        action="store_true",
        help="merge all chunks back into the original file, byte for byte",
    )
    p_split.add_argument(
        "--replan",
        action="store_true",
        help="re-cut an existing split to the current triggers",
    )
    p_split.add_argument(
        "--dry-run",
        action="store_true",
        help="show the complete plan without writing",
    )
    p_split.set_defaults(func=cmd_split)

    p_merge = sub.add_parser(
        "merge",
        help="merge a split file's chunks back (alias of 'split --undo')",
    )
    p_merge.add_argument("file", help="the logical file, or any of its chunks")
    p_merge.set_defaults(func=cmd_merge)

    p_review = sub.add_parser(
        "review",
        help="the LLM review loop: prompt template and structured review importer",
        description="Two verbs, one loop: `template` prints a copy-pasteable "
        "prompt carrying the project's live item ids and the YAML shape to "
        "answer in, for Claude or any other LLM; `import` reads the YAML "
        "block back (from a file, or stdin with `-`) and lands it as one "
        "new `log` entry whose `tasks:` rows are the findings -- with the "
        "editor's own id plan, surrogate key, journal and delta gate, so a "
        "review that would break `refdes check` is refused whole and every "
        "task field round-trips. Every refusal prints all of its validation "
        "errors and exits 2; `--dry-run` (and `--no-write`) reports the plan "
        "without writing a byte.",
    )
    review_sub = p_review.add_subparsers(dest="review_command", required=True)
    p_review_template = review_sub.add_parser(
        "template",
        help="print the review prompt (and YAML skeleton) for an LLM",
        description="The prompt carries the field rules, the allowed "
        "severities and task states, and the live `ID (type): title` "
        "listing the model must cite -- scoped to --board/--workspace "
        "when the project declares them. Text mode prints the prompt; "
        "--json prints the whole payload (prompt, yaml_skeleton, scope, "
        "item_count) for tooling.",
    )
    p_review_template.add_argument("--board", help="scope the listing to one board")
    p_review_template.add_argument(
        "--workspace", help="scope the listing to one workspace"
    )
    p_review_template.add_argument(
        "--reviewer", default="claude", help="who the prompt asks to review (default: claude)"
    )
    p_review_template.add_argument(
        "--json", action="store_true", help="print the whole payload as JSON"
    )
    p_review_template.set_defaults(func=cmd_review_template)
    p_review_import = review_sub.add_parser(
        "import",
        help="import a review YAML as a new log entry with its tasks",
        description="Reads the review document (a mapping with a summary: "
        "and a tasks: list -- a Markdown code fence around it is fine) and "
        "creates one new `log` entry: the narrative becomes the body, each "
        "task row lands with its id, state, severity, location and note. "
        "--board/--workspace override the document's own; --dest picks the "
        "file under items/ (omitted: the suggested one). The Markdown fence "
        "is stripped, an omitted task id is numbered T-1, T-2, ..., and "
        "every validation problem is reported at once.",
    )
    p_review_import.add_argument(
        "file", help="path to the review YAML, or - to read it from stdin"
    )
    p_review_import.add_argument(
        "--board", help="board for the new entry (overrides the YAML's board:)"
    )
    p_review_import.add_argument(
        "--workspace",
        help="workspace for the new entry (overrides the YAML's workspace:)",
    )
    p_review_import.add_argument(
        "--dest", help="destination file under items/ (default: the suggested one)"
    )
    p_review_import.add_argument(
        "--dry-run", action="store_true", help="validate and plan without writing"
    )
    p_review_import.add_argument(
        "--json", action="store_true", help="print the result as JSON"
    )
    p_review_import.set_defaults(func=cmd_review_import)

    p_rename = sub.add_parser(
        "rename",
        help="rename project-local vocabulary (types/fields/links/prefixes) "
        "from a hand-written mapping file",
        description="Apply an explicit old->new vocabulary mapping (type "
        "names, field names scoped per type, link verb names, id prefixes) "
        "to every item file in one operation, carrying each affected item's "
        "content hash forward in stamped baselines and seals so the rename "
        "doesn't look like a content change. For a bundled standard's own "
        "version upgrade, use 'refdes standard upgrade --to N' instead, "
        "which needs no hand-written mapping. Refuses (rolling back "
        "cleanly) rather than guessing at an ambiguous mapping, an "
        "already-used target name, or a rename the current schema doesn't "
        "yet support.",
    )
    _add_rename_arguments(p_rename)
    p_rename.set_defaults(func=cmd_rename)

    # P12: the deprecated alias. A real parser rather than `aliases=[...]`,
    # because argparse renders an alias entry as `rename (revise)` -- and P12
    # asked for the old name to stop showing up at all. Same arguments, same
    # handler, so behaviour and exit codes are identical; `args.command` is the
    # name actually typed, which is what the note in cmd_rename keys on.
    # No `help=argparse.SUPPRESS` here: on this Python (3.13.5) it is not
    # what hides a subparser -- `_format_action` ignores SUPPRESS and prints
    # the sentinel as the row's help text -- and `_hide_command` below is what
    # actually drops the row and the usage entry (verified: with this parser
    # built plainly, `refdes --help` shows neither `revise` nor `==SUPPRESS==`).
    p_revise = sub.add_parser("revise")
    p_revise.description = p_rename.description
    _add_rename_arguments(p_revise)
    p_revise.set_defaults(func=cmd_rename)

    p_calc_rewrite = sub.add_parser(
        "calc-rewrite",
        help="rewrite retired 'name : unit = expression' calc lines to the "
        "pipe form 'name = expression | unit'",
        description="Rewrite every old-spelling unit assertion inside ```calc "
        "fences in item bodies to the pipe form, in place, preserving "
        "indentation and comments. Prose and {{name}} references are never "
        "touched. Transactional like 'refdes rename': the rewritten project is "
        "reloaded, fully validated, and every calc's evaluated result and unit "
        "are compared against before -- any change in what a calc computes "
        "rolls every file back. Content hashes and calc hashes are carried "
        "forward across stamped baselines, since a spelling-only rewrite is "
        "not a content change. Sealed append-only entries are never rewritten; "
        "they are listed and left on the old spelling, which still evaluates.",
    )
    p_calc_rewrite.add_argument(
        "--dry-run", action="store_true", help="show what would change without writing"
    )
    p_calc_rewrite.set_defaults(func=cmd_calc_rewrite)

    p_stub_tests = sub.add_parser(
        "stub-tests",
        help="generate starter test items for coverable items with no verifying test",
        description="Write one multi-item markdown file per board/workspace, "
        "one starter item per still-uncovered coverable item in that scope -- "
        "verifies: already pointing at it, status: planned, and an empty "
        "method: to fill in. Deduplicates by declared links, not text: an "
        "item that already has a verifying test (allocated or still pending "
        "an id) is skipped, so re-running never doubles up, and deleting a "
        "stub makes its target eligible again. A starting point only -- "
        "refdes does not own test items afterward.",
    )
    p_stub_tests.add_argument(
        "--type",
        metavar="NAME",
        help="which type to generate (only needed if more than one type "
        "declares a 'verifies' link)",
    )
    p_stub_tests.add_argument(
        "--dry-run", action="store_true", help="show what would be written without writing"
    )
    p_stub_tests.set_defaults(func=cmd_stub_tests)

    p_former_ids = sub.add_parser(
        "former-ids",
        help="infer and record former_ids: mappings after a renumbering",
    )
    former_ids_sub = p_former_ids.add_subparsers(dest="former_ids_command", required=True)

    p_former_ids_propose = former_ids_sub.add_parser(
        "propose",
        help="show inferred old-to-new id candidates; write none unless --confirm",
        description="Compare the most recent baseline snapshot to the live "
        "project: an id present at baseline time but gone now, matched by "
        "title similarity against a same-type id that's new since, is a "
        "candidate former_ids: mapping, shown with its confidence. Never "
        "written automatically -- a wrong link in a traceability tool is "
        "worse than a missing one. Pass --confirm to write former_ids: for "
        "the candidates you accept, named by their old id.",
    )
    p_former_ids_propose.add_argument(
        "--baseline",
        metavar="NAME",
        help="compare against this baseline instead of the most recently stamped one",
    )
    p_former_ids_propose.add_argument(
        "--confirm",
        metavar="OLD_ID[,OLD_ID...]",
        help="write former_ids: for these candidates (by old id), and only these",
    )
    p_former_ids_propose.set_defaults(func=cmd_former_ids_propose)

    p_history = sub.add_parser(
        "history",
        help="capture, redact, and migrate the captured-history store",
        description="Direct author-facing access to .refdes/history/: capture "
        "one item's snapshot by hand (for terminal and unthreaded notes a "
        "`follows:` edge will never supply), redact objects and events out of "
        "the store with an auditable trail, and migrate legacy append-only "
        "seal files into legacy-seal history markers. Every subcommand "
        "refuses under --no-write rather than pretending it wrote something.",
    )
    history_sub = p_history.add_subparsers(dest="history_command", required=True)

    p_history_capture = history_sub.add_parser(
        "capture",
        help="capture an item's current snapshot as a `captured` event",
        description="Capture ITEM's current semantic snapshot into "
        ".refdes/history/ as a manual `captured` event, and announce it. "
        "Says 'captured', never 'final': the item stays editable, and a "
        "later edit is the same 'edited after captured' diagnostic any other "
        "capture gives. Idempotent -- one capture event per item; a second "
        "run writes nothing new and announces nothing.",
    )
    p_history_capture.add_argument(
        "item", help="display id or surrogate key of the item to capture"
    )
    p_history_capture.set_defaults(func=cmd_history_capture)

    p_history_redact = history_sub.add_parser(
        "redact",
        help="remove history objects and events, with an auditable redaction event",
        description="Remove matching history objects and events from "
        ".refdes/history/ and write one redaction event naming what was "
        "removed -- by digest and event id only, without repeating any of its "
        "content. TARGET is an item (display id or surrogate key: every "
        "capture event of it, plus the snapshots no other event still "
        "references) or a full 64-hex object digest. Requires --confirm. "
        "This cannot remove data already committed to Git, present in "
        "clones, or published in built sites, and says so in its own "
        "output.",
    )
    p_history_redact.add_argument(
        "target",
        help="display id, surrogate key, or 64-hex history object digest",
    )
    p_history_redact.add_argument(
        "--confirm",
        action="store_true",
        help="acknowledge that redaction is irreversible and cannot reach "
        "Git, clones, or published copies",
    )
    p_history_redact.set_defaults(func=cmd_history_redact)

    p_history_migrate = history_sub.add_parser(
        "migrate-seals",
        help="record legacy seal files as legacy-seal history markers",
        description="Read the legacy append-only seal files "
        "(.refdes/log-seal*.yaml) and write one `legacy-seal` marker event "
        "per seal record: recorded hash only; original content was not "
        "captured. The seal files themselves are read, never modified, and "
        "stay on disk until a later phase retires them. Idempotent. This is "
        "the documented migration §8 requires before legacy seal support is "
        "ever deleted.",
    )
    p_history_migrate.add_argument(
        "--capture-current",
        action="store_true",
        help="also capture the current snapshot of each sealed item whose "
        "live content still matches its recorded hash, as a clearly dated "
        "`migrated-current` event -- never labelled seal-time text",
    )
    p_history_migrate.set_defaults(func=cmd_history_migrate_seals)

    # Last, because it pins the usage line's command list to the commands
    # registered so far: everything above has to be registered first.
    _hide_command(sub, "revise")

    args = parser.parse_args(argv)
    refused = _refuse_pending_journal(args)
    if refused is not None:
        return refused
    try:
        # Take the lock before loading: the load itself can rewrite sources,
        # and ID planning must see the ledger left by the previous process.
        if not _writes_allowed(args) or args.command in {
            "serve", "init", "new", "schema"
        }:
            return args.func(args)
        from .schema import find_config

        config = args.config or find_config()
        with project_write_lock(os.path.dirname(os.path.abspath(config))):
            # The gate ran before the lock: a journal armed in that
            # window is refused here, before this command loads --
            # and before its own write section finds it as a
            # JournalPending mid-save.
            refused = _refuse_pending_journal(args)
            if refused is not None:
                return refused
            return args.func(args)
    except SchemaError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2
    except LockUnavailable as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
