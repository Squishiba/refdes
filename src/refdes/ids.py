"""ID allocation.

IDs are allocated once, written back into the source file, and never reused.
Nothing is ever numbered by position: inserting a requirement at the top of a list
must not shift the IDs below it, because that would silently repoint every link and
orphan every item's history.

An ID is provisional until it appears in a baseline. After that it is frozen.
"""

from __future__ import annotations

import os
import re
from collections import defaultdict

import yaml

from . import textio
from .docs_url import IDS_DOCS
from .model import (
    Item,
    Project,
    SchemaError,
    could_be_read_only,
    destination_refusal,
    provisional_handle,
)
from .parse import FENCE_RE, read_store_text, yaml_safe_load
from .write_lock import project_write_lock

ID_RE = re.compile(r"^([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*)-(\d+)$")
LIST_ENTRY_RE = re.compile(r"^(\s*)-(\s+)(\S.*)$")
FLOW_ENTRY_RE = re.compile(r"^\{(.*)\}\s*$")


def _value_pattern(old_value: str | None) -> str:
    """Regex fragment matching `old_value` as it may appear in raw source
    text -- optionally wrapped in the quotes YAML parsing already stripped
    (`id: "042"` and `id: 042` both resolve to the same string by the time
    `old_value` reaches here, but only one of them still has quotes on the
    line). Empty (matches only a truly bare key) when `old_value` is None.
    """
    if old_value is None:
        return ""
    return rf"[\"']?{re.escape(old_value)}[\"']?"


def _leading_ws(line: str) -> str:
    return line[: len(line) - len(line.lstrip())]


def _col(line: str) -> int:
    """The column a line's first non-space character sits at."""
    return len(_leading_ws(line))


def _find_key_line(
    lines: list[str], start: int, stop: int, key: str, value_pattern: str, column: int
) -> int | None:
    """Index of the first line in ``lines[start:stop]`` that is exactly
    ``<column spaces>key: <value>`` and nothing else, or None.

    Restricted to lines at the *entry's own* key column, deliberately. Every
    other line in the entry is a sibling key at a different column, a nested
    mapping or sequence, or a block scalar's body -- and YAML requires a block
    scalar's body to be indented *past* its key, so no such line can ever sit
    at that column. That restriction is what makes it safe to search the whole
    entry rather than only the line the item starts on: the widened search
    still cannot reach a same-spelling line that YAML would not itself have
    read as this key.

    `value_pattern` is `_value_pattern`'s, so this matches the hint as it was
    written (quoted or not), and a bare `key:` placeholder when `old_value` is
    None.
    """
    line_re = re.compile(rf"^{' ' * column}{re.escape(key)}:\s*{value_pattern}\s*$")
    for i in range(start, stop):
        if line_re.match(lines[i]):
            return i
    return None


def _front_matter_end(lines: list[str], index: int) -> int:
    """Where the front-matter block whose first key line is `index` ends: the
    next `---` line, by the parser's own fence rule (`md_front_matter_blocks`
    pairs each opening fence with the next one), or ``len(lines)`` if the
    block never closes."""
    for i in range(index + 1, len(lines)):
        if FENCE_RE.match(lines[i]):
            return i
    return len(lines)


def _entry_key_column(lines: list[str], index: int, stop: int, min_col: int) -> int:
    """The column a block-sequence entry's continuation keys sit at: the
    indentation of the first non-blank line after its `- ` line.

    `LIST_ENTRY_RE` only yields the entry's *minimum* column (the character
    right after the dash and its following spaces), but YAML lets a hand-
    written entry align the rest of its keys further right -- and
    `- type: requirement` followed by `    id: '007'` is ordinary and valid.
    Falls back to `min_col` for an entry with no continuation line at all.
    """
    for i in range(index + 1, stop):
        if lines[i].strip():
            return max(_col(lines[i]), min_col)
    return min_col


def split_id(item_id: str) -> tuple[str, int] | None:
    match = ID_RE.match(item_id.strip())
    if not match:
        return None
    return match.group(1), int(match.group(2))


# ------------------------------------------------------------------------- ledger


def ledger_path(project: Project) -> str:
    return os.path.join(project.root, project.id_ledger)


def load_ledger(project: Project) -> dict:
    path = ledger_path(project)
    if not os.path.exists(path):
        return {"burned": {}, "allocated": []}
    try:
        data = yaml_safe_load(read_store_text(path)) or {}
    except IsADirectoryError as exc:
        raise SchemaError(f"{path}: id ledger file is a directory, not a file") from exc
    except UnicodeDecodeError as exc:
        raise SchemaError(f"{path}: id ledger file is not valid UTF-8 ({exc})") from exc
    except yaml.YAMLError as exc:
        raise SchemaError(f"{path}: id ledger file does not parse ({exc})") from exc
    data.setdefault("burned", {})
    data.setdefault("allocated", [])
    return data


def save_ledger(project: Project, ledger: dict) -> None:
    path = ledger_path(project)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    header = (
        "# Refdes ID ledger — allocated IDs are never reused, even after an item\n"
        "# is deleted. Do not hand-edit unless you know why you are doing it.\n"
    )
    # newline="": the ledger is machine-owned and regenerated whole, so its
    # bytes must not depend on who ran the command. Without it a text-mode
    # write translated every LF to CRLF on Windows, so a committed
    # `.refdes/ids.yaml` flipped line endings depending on the platform that
    # last allocated an id. Same reasoning as lifecycle/seal/boards' saves.
    textio.atomic_write_text(
        path, header + yaml.safe_dump(ledger, sort_keys=True, default_flow_style=False)
    )


def high_water(project: Project, ledger: dict) -> dict[str, int]:
    """Highest number seen per prefix, across live items, their `former_ids:`
    (finding 12: a migration renumbering must not let a later item reuse the
    old number just because it fell out of the ledger), and the ledger."""
    marks: dict[str, int] = defaultdict(int)
    for prefix, number in (ledger.get("burned") or {}).items():
        marks[prefix] = max(marks[prefix], int(number))
    for item_id in ledger.get("allocated") or []:
        parsed = split_id(str(item_id))
        if parsed:
            marks[parsed[0]] = max(marks[parsed[0]], parsed[1])
    for item in project.items.values():
        parsed = split_id(item.id)
        if parsed:
            marks[parsed[0]] = max(marks[parsed[0]], parsed[1])
        for old_id in item.former_ids:
            parsed = split_id(old_id)
            if parsed:
                marks[parsed[0]] = max(marks[parsed[0]], parsed[1])
    return marks


def orphaned_allocations(project: Project) -> list[str]:
    """`ledger["allocated"]` entries with no live item and no `former_ids:`
    explaining where they went -- informational only (issue #6, finding 10
    part 2's narrower half). Surfaced by `refdes audit`, never `check`/
    `build`: an id going missing from the ledger's perspective is the
    *ordinary*, expected shape of deleting an item, not a defect, so this is
    not a warning or an error anywhere else -- only worth a look.

    This is NOT a fix for the finding's own reuse bug and must never be
    presented as one: it only catches the moment between an item's deletion
    and any later re-typing of the *same* id, and only if `refdes audit`
    happens to run during that window. Finding 10's own repro deletes and
    retypes in one edit, then runs `check` once at the end -- by then the
    entry is no longer orphaned (the new item's id, being the identical
    string, re-explains it), and nothing here or anywhere else can tell that
    a swap happened. Two different histories -- "this item, never touched"
    and "a different item, hand-typed with the exact former id" -- produce
    byte-identical project state once both edits have already landed; see
    docs/design/keys.md's "Why this is the root fix" for why closing that
    fully needs identity that survives an id being retyped, not a sharper
    check against what's on disk now.
    """
    ledger = load_ledger(project)
    allocated = {str(entry) for entry in (ledger.get("allocated") or [])}
    live = set(project.items_by_id)
    former: set[str] = set()
    for item in project.local_items:
        former.update(item.former_ids)
    return sorted(allocated - live - former)


def prefix_for_type(project: Project, type_name: str) -> str:
    """The prefix a *new* item of `type_name` numbers under: the type's
    declared prefix, or the first three letters upper-cased -- the same rule
    `prefix_for` applies to a parsed item, without needing an item."""
    spec = project.types.get(type_name)
    return spec.prefix if spec else type_name[:3].upper()


def prefix_for(project: Project, item: Item) -> str:
    if item.prefix_hint:
        return item.prefix_hint
    return prefix_for_type(project, item.type)


def format_id(project: Project, prefix: str, number: int) -> str:
    """One display id spelled the project's way: prefix, zero-padding to
    `id.width`. The single formatting rule shared by `allocate()` and the
    editor's pure planning step, so a previewed id and an allocated one can
    never be spelled differently."""
    return f"{prefix}-{number:0{project.id_width}d}"


def plan_new_id(
    project: Project,
    type_name: str,
    *,
    explicit_id: str | None = None,
    marks: dict[str, int] | None = None,
    prefix_hint: str = "",
) -> tuple[str | None, str | None]:
    """Plan one new item's display id -- purely: no ledger write, no file
    touched at all beyond reading it. Returns `(new_id, None)`, or
    `(None, reason)` when the explicit override collides or is malformed.

    Split out of `allocate()` (docs/design/browser-editor.md, Slice 3) so the
    editor can *preview* the id an item would get -- "the ID shown before
    saving is the ID the item gets" -- without reserving anything. The
    reservation is `reserve_id()`, which runs only inside the same
    transaction as the file write. `marks` lets a caller compute the
    high-water once and plan several candidates; recomputing it here is what
    makes each preview see the current truth.

    `prefix_hint` is the destination's file-level `defaults: {prefix: ...}`
    -- exactly what `Item.prefix_hint` (`model.py`) carries for an item that
    already inherits it, and it wins over the type's bare prefix the same way
    `prefix_for` resolves an existing item. `allocate()` gets that for free
    because it plans an `Item` the loader has already parsed; the editor
    plans an item that does not exist yet, so the caller resolves the
    destination's own defaults and hands them over here. Without it this
    function numbered every new item from the type's prefix even when the
    file it was about to land in declared a different series -- the editor
    and `refdes id` disagreed about the same file, and `refdes check` could
    only warn about the id the editor had already written and burned.

    An explicit override is honoured verbatim (the same posture as a
    numeric-hint item in `allocate()`), and refused -- never renumbered --
    when its number is at or below the high-water for its prefix: live ids,
    `former_ids:`, burned numbers and ledger allocations all count there.
    """
    if marks is None:
        marks = high_water(project, load_ledger(project))
    prefix = prefix_hint or prefix_for_type(project, type_name)
    if explicit_id is not None:
        candidate = explicit_id.strip()
        parsed = split_id(candidate)
        if parsed is None:
            return None, (
                f"{candidate!r} is not shaped like a display id (a PREFIX-NNN "
                "form such as REQ-042)"
            )
        if not candidate.startswith(f"{prefix}-"):
            source = (
                "which is what the destination file's defaults: declare"
                if prefix_hint
                else f"which is what type {type_name!r} numbers under"
            )
            return None, f"{candidate!r} does not use prefix {prefix!r}, {source}"
        number = parsed[1]
        if number <= marks.get(prefix, 0):
            return None, (
                f"id {candidate!r} is already used or was burned under prefix "
                f"{prefix!r} (highest number so far {marks.get(prefix, 0)}) -- "
                "ids are never reused; pick a higher number or omit the "
                "override to take the next free one"
            )
        return candidate, None
    number = marks.get(prefix, 0) + 1
    return format_id(project, prefix, number), None


def reserve_id(project: Project, new_id: str) -> None:
    """The ledger mutation that reserves `new_id`: recorded as allocated, and
    its number burned as high-water. The counterpart of `plan_new_id` --
    consequential, so it is called only inside the same transaction as the
    file write that puts the id on disk, never by a preview."""
    with project_write_lock(project.root):
        _reserve_id_locked(project, new_id)


def _reserve_id_locked(project: Project, new_id: str) -> None:
    ledger = load_ledger(project)
    allocated = ledger.setdefault("allocated", [])
    if new_id not in allocated:
        allocated.append(new_id)
    burned = ledger.setdefault("burned", {})
    parsed = split_id(new_id)
    if parsed:
        burned[parsed[0]] = max(int(burned.get(parsed[0], 0)), parsed[1])
    save_ledger(project, ledger)


def validate_prefixes(project: Project) -> None:
    """Finding 8 Parts 1/2: compare an already-id'd item's prefix with what
    ``prefix_for()`` derives. This is a static comparison of two known
    strings -- no resolution and no ambient state.

    A mismatch is a visible warning, never a rewrite. Under surrogate keys,
    structured links, backlinks, baselines, and seals no longer use the
    display id as identity, so the old blocking justification was false.
    The prefix still carries useful human meaning, and the ledger still
    protects external citations, making the mismatch worth showing.

    Checked as "starts with", not "equals": Part 2's free-form category
    segment (`IO-AI`, `EXP-PCIE`) is typed straight into the id with no
    scheme change and no matching `prefix:` of its own, so `id: CON-IO-004`
    against a bare `prefix: CON` is exactly right, not a mismatch --
    `split_id`'s own greedy match would otherwise read `CON-IO` as one
    inseparable prefix and flag every categorized id in the project.
    """
    for item in project.local_items:
        if not item.id:
            continue  # pending -- nothing to compare yet
        if split_id(item.id) is None:
            continue  # not shaped like PREFIX-NNN at all -- a different diagnostic's job
        expected = prefix_for(project, item)
        if item.id.startswith(f"{expected}-"):
            continue
        spec = project.types.get(item.type)
        if (
            not item.prefix_hint
            and spec is not None
            and any(item.id.startswith(f"{old}-") for old in spec.legacy_prefixes)
        ):
            continue
        source = "from defaults:" if item.prefix_hint else f"the {item.type!r} type's default"
        project.warn(
            f"id {item.id!r} does not match this item's prefix {expected!r} "
            f"({source})",
            file=item.source_file, line=item.source_line, item_id=item.id,
        )


# --------------------------------------------------------------- former ids


def collect_former_ids(project: Project) -> None:
    """Populate `project.former_ids` (old id -> current item id) and validate.

    A migration renumbers an item and there was previously nowhere to record
    the mapping: external references (schematics, review notes, commit
    messages) citing the old id had no path to the replacement, and nothing
    stopped a future item being minted with that old id (finding 12).

    Two ways an entry can be unsafe, both hard errors:

    - It names a still-live id -- either a different item's (a real
      collision: which one wins?) or its own (self-reference makes no
      sense). Either way `former_ids:` must name only retired ids.
    - Two different items declare the same former id. `[[old_id]]` has to
      resolve to exactly one item, so this can't be allowed to pick one
      arbitrarily and stay silent about the other.

    A former id that collides is never added to `project.former_ids`, so a
    reference to it falls through to the ordinary "unknown item" handling
    rather than resolving ambiguously.
    """
    for item in project.local_items:
        for old_id in item.former_ids:
            live = project.item_by_id(old_id)
            if live is not None:
                whose = "this item's own current id" if live is item else "still a live item id"
                project.error(
                    f"former_ids: {old_id!r} is {whose} -- former_ids must name "
                    "only retired ids, never one still in use",
                    file=item.source_file, line=item.source_line, item_id=item.id,
                )
                continue
            claimed_by = project.former_ids.get(old_id)
            if claimed_by is not None and claimed_by != item.id:
                project.error(
                    f"former_ids: {old_id!r} is declared by both {claimed_by} "
                    f"and {item.id} -- a former id must resolve to exactly one "
                    "item",
                    file=item.source_file, line=item.source_line, item_id=item.id,
                )
                continue
            project.former_ids[old_id] = item.id


# -------------------------------------------------------------------- write-back


def insert_into_markdown(
    lines: list[str], line_no: int, new_line: str, old_value: str | None = None
) -> list[str] | None:
    """Insert `new_line` as the first front-matter key (line_no is the first key line).

    Generic over what the key/value text is -- allocate() inserts `id: X`;
    former_ids.confirm() reuses this to insert `former_ids: [X]` the same way.

    A flow-style front matter (`{id: X, type: y}`) cannot take a new line
    above the `{...}` line -- a bare `key: value` line outside the braces is
    not valid YAML next to a flow mapping, and inserting one there corrupted
    the file on disk (every later load reported it unparseable). The new pair
    is injected inside the braces instead, the way insert_into_list() already
    does for flow list entries; a flow mapping that does not close on the
    same line is refused (None) rather than guessed at.

    If the target line already *is* that same key, replace it in place
    instead of inserting a second occurrence above it. A duplicate key isn't
    cosmetic: YAML resolves a mapping with a repeated key to the *last* one,
    so leaving the original in place means the item still parses as if
    nothing were ever written -- looking unallocated again on the very next
    parse, and burning another id if `refdes id` runs again on it.

    The search for that line covers the whole front-matter block, not just
    the line the item starts on, because the key need not be first: an author
    writing `type:`/`title:` above `id: '007'` is the ordinary case, and
    matching only the first key line is exactly what let a second `id:` line
    be added above the hint (finding 8 Part 1's write-back, at its original
    scale -- the file ended up with both `id: REQ-007` and `id: '007'`, and
    since YAML takes the last one the item reloaded as `007`, `check`
    reported "has no prefix yet", and a second `refdes id` refused it as a
    burned-number collision). `old_value`, when given, is the exact text
    currently on that line (a bare-numeric `id:` hint being expanded) and is
    matched literally, quoted or not; otherwise only a *bare* key (a
    scaffolded placeholder with no value at all) is replaced, matching the
    original, narrower fix.
    """
    index = max(0, line_no - 1)
    key = new_line.split(":", 1)[0].strip()
    value = new_line.split(":", 1)[1].strip()
    value_pattern = _value_pattern(old_value)
    if index < len(lines) and lines[index].lstrip().startswith("{"):
        flow_match = FLOW_ENTRY_RE.match(lines[index].lstrip())
        if not flow_match:
            return None
        inner = flow_match.group(1).strip()
        # A key already present inside the braces is replaced in place,
        # whatever it holds: unlike the block path there is no way to "insert
        # above", and a second `key:` entry in one flow mapping would let
        # YAML's last-wins rule pick the stale one -- the correctness bug the
        # block path's replace-instead-of-insert rule exists to prevent.
        existing_re = re.compile(rf"(^|,)(\s*){re.escape(key)}\s*:\s*[^,}}]*")
        if existing_re.search(inner):
            new_inner = existing_re.sub(
                lambda m: f"{m.group(1)}{m.group(2)}{key}: {value}", inner, count=1
            )
        else:
            new_inner = f"{key}: {value}" if not inner else f"{key}: {value}, {inner}"
        return lines[:index] + [f"{{{new_inner}}}"] + lines[index + 1 :]
    if index < len(lines):
        hit = _find_key_line(
            lines, index, _front_matter_end(lines, index), key, value_pattern,
            _col(lines[index]),
        )
        if hit is not None:
            return lines[:hit] + [new_line] + lines[hit + 1 :]
    return lines[:index] + [new_line] + lines[index:]


def insert_into_list(
    lines: list[str], line_no: int, key: str, value: str, old_value: str | None = None
) -> list[str] | None:
    """Rewrite `- text: ...` as `- {key}: {value}` / `  text: ...`, preserving indentation.

    Generic over `key`/`value` for the same reason as insert_into_markdown()
    above. A flow-style entry (`- {text: ...}`) cannot be split across two
    lines like a block mapping without breaking the braces, so the new pair is
    injected inside them instead. An entry whose flow mapping does not close
    on the same line is refused rather than guessed at, so it fails loudly
    instead of corrupting the file.

    If the target line already *is* `{key}:` -- bare, or already holding
    `old_value` when given (a bare-numeric `id:` hint being expanded) -- its
    value is replaced in place rather than inserting a second `{key}:` above
    it, in both block and flow style; see insert_into_markdown()'s docstring
    for why a duplicate key is a correctness bug, not a cosmetic one.

    In block style the search covers the whole entry, not just the line the
    entry starts on: an `id:` hint under a `- type:`/`- title:` first key is
    the ordinary spelling, and matching only that line is what left the hint
    in place beside the newly inserted `- id: REQ-007`, which YAML then read
    last. The search stops at the first line dedented out of this entry and
    stays at the entry's own key column, so it cannot reach a following
    entry's keys.
    """
    index = line_no - 1
    if not (0 <= index < len(lines)):
        return None
    match = LIST_ENTRY_RE.match(lines[index])
    if not match:
        return None
    indent, sep, rest = match.groups()
    value_pattern = _value_pattern(old_value)
    if rest.startswith("{"):
        flow_match = FLOW_ENTRY_RE.match(rest)
        if not flow_match:
            return None
        inner = flow_match.group(1).strip()
        existing_re = re.compile(rf"(^|,)(\s*){re.escape(key)}:\s*{value_pattern}\s*(?=,|$)")
        if existing_re.search(inner):
            new_inner = existing_re.sub(
                lambda m: f"{m.group(1)}{m.group(2)}{key}: {value}", inner, count=1
            )
        else:
            new_inner = f"{key}: {value}" if not inner else f"{key}: {value}, {inner}"
        return lines[:index] + [f"{indent}-{sep}{{{new_inner}}}"] + lines[index + 1 :]
    if re.match(rf"^{re.escape(key)}:\s*{value_pattern}\s*$", rest):
        return lines[:index] + [f"{indent}- {key}: {value}"] + lines[index + 1 :]
    min_col = len(indent) + len(sep)
    stop = len(lines)
    for i in range(index + 1, len(lines)):
        if lines[i].strip() and _col(lines[i]) < min_col:
            stop = i
            break
    column = _entry_key_column(lines, index, stop, min_col)
    hit = _find_key_line(lines, index + 1, stop, key, value_pattern, column)
    if hit is not None:
        return lines[:hit] + [f"{' ' * column}{key}: {value}"] + lines[hit + 1 :]
    replacement = [f"{indent}- {key}: {value}", f"{indent}  {rest}"]
    return lines[:index] + replacement + lines[index + 1 :]


def allocate(
    project: Project,
    dry_run: bool = False,
    marks: dict[str, int] | None = None,
) -> list[tuple[Item, str]]:
    """Allocate pending IDs; a dry run never acquires a write lock.

    `marks`, when given, is the high-water dict to number from -- shared
    with a preceding `plan_continuation_ids()` dry run so the preview of
    "mint, then allocate" matches the numbers a writable load would
    actually write (the load's reparse makes minted ids visible to
    allocation for real; a dry run has to hand the marks over itself).
    """
    if dry_run:
        return _allocate_locked(project, dry_run=True, marks=marks)
    with project_write_lock(project.root):
        return _allocate_locked(project, marks=marks)


def _allocate_locked(
    project: Project,
    dry_run: bool = False,
    marks: dict[str, int] | None = None,
) -> list[tuple[Item, str]]:
    """Allocate IDs for every pending item and write them into the source files.

    Two passes, in this order, both against the same `marks` high-water dict:

    1. Numeric-hint items (finding 8 Part 1: `id: 042`) freeze the *specific*
       number the author typed, verbatim -- `marks[prefix]` is raised to at
       least that number, never incremented past it. A number at or below
       the current high water is a collision (already live, or burned by a
       since-deleted item) and is refused with an error rather than silently
       renumbered -- the same "yell, don't rewrite" posture as everything
       else that touches id identity.
    2. Truly-pending items (no `id:` at all) get the next free number per
       prefix, exactly as before -- run second so a numeric hint's reserved
       number is never handed out from under it, regardless of which order
       the items happen to appear in the file.
    """
    if not project.pending:
        return []

    ledger = load_ledger(project)
    if marks is None:
        marks = high_water(project, ledger)

    assignments: list[tuple[Item, str]] = []
    for item in project.pending:
        if not item.numeric_id_hint:
            continue
        prefix = prefix_for(project, item)
        number = int(item.numeric_id_hint)
        new_id = f"{prefix}-{item.numeric_id_hint}"
        if number <= marks.get(prefix, 0):
            project.error(
                f"id: {item.numeric_id_hint} would expand to {new_id!r}, but "
                f"that number is already used or was burned by an earlier "
                f"item under prefix {prefix!r} -- pick a number higher than "
                f"{marks.get(prefix, 0)}, or leave id: blank to let 'refdes "
                f"id' assign the next one",
                file=item.source_file, line=item.source_line,
            )
            continue
        marks[prefix] = number
        assignments.append((item, new_id))

    for item in project.pending:
        if item.numeric_id_hint:
            continue
        prefix = prefix_for(project, item)
        marks[prefix] = marks.get(prefix, 0) + 1
        new_id = format_id(project, prefix, marks[prefix])
        assignments.append((item, new_id))

    if dry_run:
        return assignments

    # Rewrite bottom-up so earlier line numbers stay valid as we insert.
    by_file: dict[str, list[tuple[Item, str]]] = defaultdict(list)
    for item, new_id in assignments:
        by_file[item.source_file].append((item, new_id))

    # An id whose write-back was refused is *not* allocated. The refusal
    # happens before anything is written (insert_into_list returns None
    # having touched nothing), so no file, and nothing anywhere else, can be
    # referring to that id -- reporting it as allocated, recording it in the
    # ledger, and burning its number would all be claims about a write that
    # never happened. The error stands on its own; the number stays free for
    # the next run, once the entry is in a shape that can be written to.
    failed: set[int] = set()

    for rel, entries in by_file.items():
        path = os.path.join(project.root, rel)
        # textio, not open(): a text-mode read has already rewritten every CRLF
        # to LF by the time anything could ask what style the file was in, and
        # a text-mode write hands the whole file to the platform's newline
        # translation -- so on Windows a one-line id insertion came back as a
        # whole-file reformat to CRLF. SourceText keeps each line's own
        # terminator, so an LF file stays LF, a CRLF file stays CRLF, and a
        # mixed file keeps its mix outside the line that changed.
        source = textio.SourceText.of(path)
        lines = source.lines

        for item, new_id in sorted(entries, key=lambda e: e[0].source_line, reverse=True):
            old_value = item.numeric_id_hint or None
            if rel.endswith(".md"):
                updated = insert_into_markdown(
                    lines, item.source_line, f"id: {new_id}", old_value=old_value
                )
                if updated is None:
                    project.error(
                        f"could not write id {new_id} back into the source",
                        file=rel, line=item.source_line,
                    )
                    failed.add(id(item))
                    continue
                lines = updated
            else:
                updated = insert_into_list(
                    lines, item.source_line, "id", new_id, old_value=old_value
                )
                if updated is None:
                    project.error(
                        f"could not write id {new_id} back into the source",
                        file=rel, line=item.source_line,
                    )
                    failed.add(id(item))
                    continue
                lines = updated

        try:
            textio.atomic_write_text(path, source.render(lines))
        except OSError as exc:
            # The filesystem's refusal, not a shape this command could not
            # write: nothing in this file was touched (the whole render is one
            # write, and it raised), so every id this file was going to take
            # is refused with it -- same as the `None`-from-insert case above,
            # which refuses for the same reason and the same reason's worth:
            # an id that is not on disk must not be allocated. The OSError
            # itself rides along so the report blames the right thing: this
            # catch is bare, and a full disk (ENOSPC) or a failing device
            # (EIO) is no more a read-only tree than the advice below is for
            # them (DIAG-WORD-008).
            remedy = (
                "Make the tree writable and run it again."
                if could_be_read_only(exc)
                else "Fix the reported failure and run it again."
            )
            for item, _new_id in entries:
                project.error(
                    destination_refusal(
                        rel,
                        "no id in this file was written back, so none of them "
                        f"were allocated and their numbers stay free. {remedy}",
                        exc,
                    ),
                    file=rel, line=item.source_line,
                )
                failed.add(id(item))

    written = [(item, new_id) for item, new_id in assignments if id(item) not in failed]

    ledger.setdefault("allocated", [])
    for _item, new_id in written:
        if new_id not in ledger["allocated"]:
            ledger["allocated"].append(new_id)
    burned = ledger.setdefault("burned", {})
    # High water over what was already burned plus what this run actually
    # wrote -- never over `marks`, which was advanced during assignment and
    # so still counts the refusals above.
    for prefix, number in high_water(project, ledger).items():
        burned[prefix] = max(int(burned.get(prefix, 0)), int(number))
    for _item, new_id in written:
        parsed = split_id(new_id)
        if parsed:
            burned[parsed[0]] = max(int(burned.get(parsed[0], 0)), int(parsed[1]))
    # The ledger is what makes "never reused" true, so a refusal to record it
    # is a refusal, not a warning -- but there is nothing left to roll back by
    # the time it is written: the ids are already in their source files, and
    # the burned high-water they imply is recoverable from them on the next
    # `high_water()` pass. So the report says exactly that, and the run exits
    # non-zero on `project.errors` -- claiming "allocated" and exiting 0 with
    # no record of it is the one thing this command must not do. Two wordings
    # because the two states are not the same claim: with ids on disk the
    # ledger is the only thing missing, without them nothing was allocated at
    # all and the ledger is merely stale.
    try:
        save_ledger(project, ledger)
    except OSError as exc:
        # Bare OSError again (see the write-back catch): the parenthetical and
        # the remedy both follow the reported cause, not a read-only guess.
        remedy = (
            "Make .refdes/ writable"
            if could_be_read_only(exc)
            else "Fix the reported failure"
        )
        project.error(
            destination_refusal(
                project.id_ledger,
                (
                    "the id(s) above are on disk, but the ledger that stops a "
                    "deleted item's number being handed out again was not "
                    f"updated. {remedy} and run it again."
                    if written
                    else "nothing was allocated, and the ledger is unchanged "
                    f"because of it. {remedy} before allocating any id."
                ),
                exc,
            )
        )

    for item, new_id in written:
        item.id = new_id
        handle = project.add_item(item, item.key or provisional_handle(item))
        project.items_by_id[new_id] = handle
    project.pending = [item for item in project.pending if id(item) in failed]

    return written


# ------------------------------------------------- continuation id minting


def continuation_candidates(project: Project) -> list[Item]:
    """Local entries with no display id that declare a non-empty `follows:`.

    The predicate is the one `parse.load_items()` uses to decide "not
    pending" (docs/design/threads.md §2 as superseded by
    docs/design/log-entry-ids.md §1): a chain entry that names its
    predecessor is a project member minted a key for, and from this change
    it is a member minted an id for too. Deliberately type-agnostic: it
    fires on whatever schema declares `follows:`, and `id_rejected` items
    never enter `project.items` at all, so they cannot be candidates.
    Imported items are read-only and never minted anything.
    """
    return [
        item
        for item in project.local_items
        if not item.id and item.links.get("follows")
    ]


def plan_continuation_ids(
    project: Project, marks: dict[str, int] | None = None
) -> list[tuple[Item, str]]:
    """Plan every continuation's display id -- purely: no ledger write, no
    file touched, the `plan_new_id` posture for a batch.

    Numbering is the project's series, not a thread-local counter: the same
    `high_water()` dict `refdes id` numbers from, so a continuation of
    `LOG-001` is `LOG-002` and a continuation minted after a head allocated
    under the same prefix numbers above it. Mint order is thread order,
    oldest-first (`links._follows_date_order`), so numbers follow the
    narrative rather than the scan. `marks` lets the caller share the
    high-water between this plan and a following `allocate()` dry run, the
    way a writable load's reparse makes the minted ids visible to
    allocation for real.
    """
    candidates = continuation_candidates(project)
    if not candidates:
        return []
    from .links import _follows_date_order  # lazy: links imports keys imports ids

    if marks is None:
        marks = high_water(project, load_ledger(project))
    plan: list[tuple[Item, str]] = []
    for item in sorted(candidates, key=lambda item: _follows_date_order(project, item)):
        prefix = prefix_for(project, item)
        marks[prefix] = marks.get(prefix, 0) + 1
        plan.append((item, format_id(project, prefix, marks[prefix])))
    return plan


def _report_missing_continuations(project: Project, count: int) -> None:
    """One project-level info line for a read-only load, in the shape
    `keys._report_missing()` established: `info`, not `warning` -- under
    `--no-write` this is the expected, correct state."""
    noun = "entry has" if count == 1 else "entries have"
    project.info(
        f"{count} {noun} a follows: continuation with no id; the next "
        "writable command will mint them. Run without --no-write, or see "
        f"{IDS_DOCS}."
    )


def mint_continuations(
    project: Project, write: bool = True
) -> list[tuple[Item, str]]:
    """Mint a sequential display id for every id-less `follows:` continuation.

    docs/design/log-entry-ids.md §2: one step of the writable load, between
    key minting and link expansion, so a minted tip can be named by a full
    `DISPLAY-ID@key` composite. It burns the ledger like `refdes id` does
    (§7.1: continuation ids mint through the normal ledger, never-reuse
    stands) -- the load's one `project_write_lock` (taken by the CLI before
    this runs) is the lock; `reserve_id()` re-enters it, so this needs no
    lock of its own.

    Idempotence: the candidates are "no `id:`", so a minted entry leaves the
    set on the next load. Writes ride the load's transaction engine
    (`revise.write_rewrites_verified`), which guards the parse and records
    filesystem refusals on `load_writes.blocked`; an id whose write-back was
    refused is not allocated and its number stays free, exactly as
    `_allocate_locked()` rules.

    Refusals (yell, never rewrite): a build-sealed append-only entry that
    already carries a seal stays id-less with a warning -- minting would
    change what its seal hash covers (§2); the bundled `log` is
    `sealing: history`, where `is_sealed()` is always False, so this fires
    only on a type a project opted into build sealing.
    """
    plan = plan_continuation_ids(project)
    if not plan:
        return []
    if not write:
        _report_missing_continuations(project, len(plan))
        return []

    from . import seal as seal_mod
    from .revise import FileRewrite, write_rewrites_verified

    kept: list[tuple[Item, str]] = []
    for item, new_id in plan:
        spec = project.types.get(item.type)
        if spec is not None and seal_mod.is_sealed(project, item):
            project.warn(
                f"id {new_id!r} was not minted: this append-only entry is "
                "already sealed, and writing an id into it would change "
                "what its seal covers; leaving it id-less.",
                file=item.source_file, line=item.source_line,
            )
            continue
        kept.append((item, new_id))
    if not kept:
        return []

    by_file: dict[str, list[tuple[Item, str]]] = defaultdict(list)
    for item, new_id in kept:
        by_file[item.source_file].append((item, new_id))

    rewrites: list[FileRewrite] = []
    assignments: list[tuple[Item, str]] = []
    for rel, entries in by_file.items():
        path = os.path.join(project.root, rel)
        source = textio.SourceText.of(path)
        text = source.text
        lines = source.lines
        # Bottom-up so earlier line numbers stay valid as ids are inserted.
        for item, new_id in sorted(entries, key=lambda e: e[0].source_line, reverse=True):
            if rel.endswith(".md"):
                updated = insert_into_markdown(lines, item.source_line, f"id: {new_id}")
                refusal_hint = (
                    ": " + "id cannot be added to this flow-style front "
                    "matter; rewrite it in block style"
                )
            else:
                updated = insert_into_list(lines, item.source_line, "id", new_id)
                refusal_hint = (
                    ": id cannot be added to this flow-style list entry; "
                    "rewrite it in block style (one `- summary:` entry per "
                    "line)"
                )
            if updated is None:
                project.error(
                    f"could not write id {new_id} back into the source"
                    + refusal_hint,
                    file=rel, line=item.source_line,
                )
                continue
            lines = updated
            assignments.append((item, new_id))
        after = source.render(lines)
        if after != text:
            rewrites.append(FileRewrite(path=path, rel=rel, before=text, after=after))

    refused = write_rewrites_verified(project, rewrites)
    landed = [(item, new_id) for item, new_id in assignments if item.source_file not in refused]

    # The ids are on disk: record them in the ledger (same shape as
    # _allocate_locked's tail -- allocated list plus burned high water), and
    # register each in the in-memory index under the handle parse.load_items
    # already filed the item under (a continuation is keyed, never
    # provisional, at this point in the load). Nothing landed: nothing is
    # allocated, no ledger file, no number burned.
    if not landed:
        return []
    ledger = load_ledger(project)
    allocated = ledger.setdefault("allocated", [])
    for _item, new_id in landed:
        if new_id not in allocated:
            allocated.append(new_id)
    burned = ledger.setdefault("burned", {})
    for _item, new_id in landed:
        parsed = split_id(new_id)
        if parsed:
            burned[parsed[0]] = max(int(burned.get(parsed[0], 0)), parsed[1])
    try:
        save_ledger(project, ledger)
    except OSError as exc:
        remedy = (
            "Make .refdes/ writable"
            if could_be_read_only(exc)
            else "Fix the reported failure"
        )
        project.error(
            destination_refusal(
                project.id_ledger,
                "the id(s) above are on disk, but the ledger that stops a "
                "deleted item's number being handed out again was not "
                f"updated. {remedy} and run a writable command again.",
                exc,
            )
        )

    for item, new_id in landed:
        item.id = new_id
        project.items_by_id[new_id] = item.key or provisional_handle(item)

    return landed
