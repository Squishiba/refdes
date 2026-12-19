"""Read source files into Items.

Two serializations, one object model:

  items/**/*.md    one or more items, each YAML front-matter + markdown body
                   (decisions, anything with a body, calcs, or options) --
                   see parse_markdown_file for the several-items-in-one-file rules
  items/**/*.yaml  a list of items sharing `defaults:` (bulk requirements)
"""

from __future__ import annotations

import difflib
import os
import posixpath
import re
from typing import TYPE_CHECKING, Any, NamedTuple

import yaml

from . import dates as dates_mod
from . import docs_url as docs_url_mod
from .model import (
    NON_SCALAR_FIELD_TYPES,
    ON_CHANGE_LOG_OLD,
    ON_CHANGE_MODES,
    TIMELINE,
    Item,
    Project,
    accepts_old_on_change_log,
    provisional_handle,
)

if TYPE_CHECKING:  # noqa: F401 - runtime schema import is circular (schema imports parse)
    from .schema import ItemType

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", re.DOTALL)
# A candidate fence line: `---` alone on its line.
FENCE_RE = re.compile(r"^---[ \t]*$")
# A YAML mapping key opening a line at column 0 -- what has to follow a `---` for it
# to be read as a new item's front-matter rather than a literal horizontal rule.
KEY_LINE_RE = re.compile(r"^[A-Za-z_][\w.-]*\s*:(\s|$)")
# A fenced code block's opening line (see _split_and_fences): up to 3 spaces of
# indentation, then 3+ of one fence character; the rest of the line is the fence's
# info string, which a backtick fence may not fill with backticks. A closing line
# is the same character in a run at least as long, with nothing after it.
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RES = {
    "`": re.compile(r"^ {0,3}(`{3,})[ \t]*$"),
    "~": re.compile(r"^ {0,3}(~{3,})[ \t]*$"),
}
# A line that looks like a fence closer carrying an info string: 3+ of one
# fence character, then text. A closing fence cannot carry an info string
# (CommonMark), so when a file ends with one of these after an unclosed
# opener, the author almost certainly typed the closer as a mirror of the
# opener (```yaml ... ```yaml) and that line is what the file is missing
# (finding R11-F1).
_FENCE_INFO_TAIL_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*\S")
# `body` is the markdown body, not a field. In a .md file it is the text after the
# front-matter; in a list file it is a `body:` key. A .md file already holds many
# items sharing one `defaults:` block, so the tradeoff is not file count but whether
# an entry carries prose: a bare date+summary log entry is fine as a list entry, one
# carrying a prose body belongs in .md.
RESERVED = {"id", "type", "body", "former_ids", "key"}
# Reserved, but only when the item's own type does not already declare a field of
# the same name -- so a schema that predates one of these keys keeps working
# unchanged instead of having the field silently shadowed.
OVERRIDABLE = {"prefix", "board", "workspace", "on_change"}

# Fields renamed by a standard-library version bump, keyed by (type name, old
# key) -> new key. A plain rename would otherwise surface as an unknown-field
# warning on the old key plus a missing-required error on the new one --
# accurate, but a miserable way to discover that the fix is "rename this key"
# (finding 4: hardware v1's constraint.title -> v2's constraint.text; hardware
# v2's requirement.text/bound.text/test.method -> v3's body:). Scoped to the
# type name alone, so it also flags a hand-rolled schema that happens to name
# a type `constraint` and drop `title` for unrelated reasons -- an acceptable
# false positive given how narrowly this table is meant to stay.
_RENAMED_FIELDS: dict[tuple[str, str], str] = {
    ("constraint", "title"): "text",
    ("requirement", "text"): "body",
    ("bound", "text"): "body",
    ("test", "method"): "body",
}

# Link verbs renamed by a standard-library version bump, (type, old verb) ->
# new verb (hardware v3's `equivalent` -> `drop_in`, vocabulary review P8).
# Without this the old spelling lands in the catch-all below and reports a
# bare "unknown field 'equivalent' on component" *warning* that names nothing:
# difflib cannot suggest `drop_in` from `equivalent` -- the two share no
# substring worth a match -- and a missed link is a dropped traceability edge,
# which is exactly the case this file already insists must fail the build.
# Only consulted when the type actually declares the new verb, so a hand-rolled
# schema that has never heard of either name is never told to rename into a
# verb it does not have.
_RENAMED_LINKS: dict[tuple[str, str], str] = {
    ("component", "equivalent"): "drop_in",
}

# Types renamed by a standard-library version bump, old name -> new name
# (hardware v1's `constraint` -> v2's `bound`). The same reasoning as
# _RENAMED_FIELDS one level up: without this, moving the pin forward by hand
# reports a bare "unknown type 'constraint'." on every item in the project,
# and difflib's did-you-mean is no help at all here -- `constraint` and
# `bound` share almost no characters, so no suggestion is offered. Only ever
# consulted when the *new* name is a real type in the merged schema, so a
# hand-rolled project that has never heard of either name can't be told to
# rename something into a type it doesn't have.
_RENAMED_TYPES: dict[str, str] = {
    "constraint": "bound",
}

# Types *retired* by a standard-library version bump -- merged into a
# surviving type rather than renamed into it (hardware v3's threads-4a
# `decision` -> `log`, and the four types the retired `design-debate` preset
# provided). A retired type needs the same class of hint as a renamed one --
# a bare "unknown type 'decision'." names nothing, and difflib cannot get
# from `decision` to `log` any more than from `constraint` to `bound` -- and
# one thing a rename does not: the repair is a hand migration, because the
# migration that carries it (`refdes standard upgrade --to 3`) refuses a
# project already pinned at the version the type was retired in. The entry
# says what the merge was, every key the migration moves, and the page that
# describes it; every detail is read from
# `standards/hardware/v3/migration.yaml` (`merge_types`, `fields.decision`,
# `links.records`) and the threads-4a fragment, not from memory. Gated like
# _RENAMED_TYPES: consulted only when the surviving type is real in the
# merged schema.
_RETIRED_TYPES: dict[str, tuple[str, str]] = {
    "decision": (
        "log",
        (
            "it merged into 'log' at hardware@3 (threads phase 4a): write "
            "type: log, rename title: to summary:, and rewrite records: as "
            "follows: -- status/rationale/options/checks and the "
            "satisfies/constrained_by/selects/supersedes/blocked_by links all "
            "live on log now, and legacy_prefixes: [DEC] keeps a migrated DEC "
            "id warning-free. 'refdes standard upgrade --to 3' carries a "
            "project pinned at hardware@2 across and refuses this one (it is "
            "already at hardware@3), so these items move by hand. See "
            f"{docs_url_mod.VERSIONING_AND_PINNING_DOCS}."
        ),
    ),
}

# The four types the retired `design-debate` preset provided, all merged into
# `log` in the same breath as `decision` (the preset's grouping was built
# around that type: `resolved_by: [decision]` had nothing left to target).
# Only the *item text* is the problem here: listing the preset on a v3
# project is a load error that already names it ("preset 'design-debate' does
# not exist for hardware@3"), and standards.preset_providers() can only name
# presets bundled at the pinned version -- v3 ships none -- so an item left
# typed `debate` after the documented remove-preset-then-upgrade order used to
# get a bare "unknown type 'debate'."
_RETIRED_PRESET_TYPES: dict[str, tuple[str, str]] = {
    name: (
        "log",
        (
            "it was provided by the 'design-debate' preset, retired at "
            "hardware@3 together with the 'decision' type its grouping was "
            "built around. Migrate the entries to plain log items linked by "
            "follows:/supersedes:, or declare the four types (debate, option, "
            "claim, position) in your own refdes-schema.yaml to keep them "
            "verbatim. See "
            f"{docs_url_mod.PRESETS_DOCS}."
        ),
    )
    for name in ("debate", "option", "claim", "position")
}

_SafeLoaderClass = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

# Always-pure-Python loader for byte-identical YAML error diagnostics.
_PurePythonLoaderBase = yaml.SafeLoader

# Older mints could produce a plain scalar that YAML 1.1 resolves as an int.
# Retag only key fields and mapping keys, before conversion loses their source
# spelling. Length/alphabet only: malformed keys must reach the validator.
_SURROGATE_SCALAR_RE = re.compile(r"[0123456789abcdefghjkmnpqrstvwxyz]{11}\Z")
_SURROGATE_VALUE_FIELDS = {"key", "item_key", "successor_key"}


def _preserve_surrogate_scalars(node: yaml.MappingNode) -> None:
    for key_node, value_node in node.value:
        if isinstance(key_node, yaml.ScalarNode):
            if key_node.style in (None, "") and _SURROGATE_SCALAR_RE.fullmatch(key_node.value):
                key_node.tag = yaml.resolver.BaseResolver.DEFAULT_SCALAR_TAG
            if (
                key_node.value in _SURROGATE_VALUE_FIELDS
                and isinstance(value_node, yaml.ScalarNode)
                and value_node.style in (None, "")
                and _SURROGATE_SCALAR_RE.fullmatch(value_node.value)
            ):
                value_node.tag = yaml.resolver.BaseResolver.DEFAULT_SCALAR_TAG


class _KeySafeLoader(_SafeLoaderClass):
    pass


class _PurePythonKeySafeLoader(_PurePythonLoaderBase):
    pass


def _construct_key_mapping(loader, node: yaml.MappingNode) -> dict:
    _preserve_surrogate_scalars(node)
    base = loader.__class__.__bases__[0]
    return base.construct_mapping(loader, node)


_KeySafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_key_mapping
)
_PurePythonKeySafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_key_mapping
)

# A scalar value long enough that quoting it in a diagnostic would bury the
# diagnostic. Duplicate-key records keep short values so a message can name
# the id on each side of a lost one; a long one (a `body:` sentence) is
# reported as "the value on line N" instead.
_MAX_ECHOED_VALUE = 40


class DuplicateKey(NamedTuple):
    """One key written twice in one mapping of an item file.

    YAML's own answer to a repeated key is the last value, silently: nothing
    in the document, in PyYAML, or in this loader would otherwise say a word.
    That is survivable for a value and not survivable for an `id:`, where the
    earlier one takes an item out of the model with no diagnostic of its own --
    the usual cause being a list entry whose opening `- key:` line was deleted
    along with its `- ` marker, so the entry's remaining fields merge into the
    entry above it.

    Lines are 1-indexed within the text that was parsed; the callers that
    parse a slice (a Markdown front-matter block) shift them to file lines
    before reporting. `mapping_line` is where the mapping holding the repeat
    starts, which is how a list file recognizes the entry it belongs to
    (a list entry's `__line__` is its own mapping's start).

    `is_top` and `is_defaults` are the mapping's structural identity, read
    off the node graph while it is being constructed: the document's own
    top-level mapping, and the mapping a top-level `defaults:` key points
    at. Line numbers alone cannot tell those two apart: with
    `defaults: { type: requirement }` written in flow style on the file's
    first line, the document's mapping and the defaults mapping both
    *start* on that line, and a repeat of a top-level key (`items:` twice)
    compared by line reads as a repeat inside the defaults.
    """

    key: str
    first_line: int
    second_line: int
    mapping_line: int
    first_value: str | None
    second_value: str | None
    is_top: bool = False
    is_defaults: bool = False


def _scalar_text(node: yaml.Node) -> str | None:
    """A short scalar node's text, or None for a composite or a long value."""
    if not isinstance(node, yaml.ScalarNode):
        return None
    return node.value if len(node.value) <= _MAX_ECHOED_VALUE else None


def _duplicate_keys(
    node: yaml.MappingNode, is_top: bool = False, is_defaults: bool = False
) -> list[DuplicateKey]:
    """Every key written twice in `node`, one record per repeat after the first.

    `is_top`/`is_defaults` carry `node`'s structural identity onto every
    record (see DuplicateKey).

    Each repeat is paired with the occurrence immediately before it rather
    than with the first one, so a key written three times names every line
    exactly once (`2 and 4`, then `4 and 6`) and the values in each message are
    the two YAML actually weighed against each other.

    Read off the composed node, before `SafeConstructor.flatten_mapping`
    rewrites merge keys (`<<:`) into the entry -- a mapping that merges an
    anchor alongside its own keys is not a duplicate, and checking the
    flattened list would call it one. An explicit `? key` node is skipped: it is
    not a name an author writes twice by accident, and a diagnostic could not
    render it as one.
    """
    last_seen: dict[str, tuple[int, str | None]] = {}
    found: list[DuplicateKey] = []
    for key_node, value_node in node.value:
        if not isinstance(key_node, yaml.ScalarNode):
            continue
        line = key_node.start_mark.line + 1
        value = _scalar_text(value_node)
        if key_node.value in last_seen:
            earlier_line, earlier_value = last_seen[key_node.value]
            found.append(
                DuplicateKey(
                    key=key_node.value,
                    first_line=earlier_line,
                    second_line=line,
                    mapping_line=node.start_mark.line + 1,
                    first_value=earlier_value,
                    second_value=value,
                    is_top=is_top,
                    is_defaults=is_defaults,
                )
            )
        last_seen[key_node.value] = (line, value)
    return found


def _load_line_marked(text: str, loader_class) -> tuple[Any, list[DuplicateKey]]:
    """Load `text` and hand back the duplicate-key records found on the way.

    Instantiates the loader itself rather than going through `yaml.load()`,
    which is the only way to read back what `_construct_mapping` collected
    while it walked the document. The second return value is the same list
    object the loader accumulated, so a document with no duplicate in it
    yields an empty one.
    """
    loader = loader_class(text)
    try:
        return loader.get_single_data(), getattr(loader, "duplicate_keys", [])
    finally:
        loader.dispose()


class _LineLoader(_KeySafeLoader):
    """SafeLoader (C when libyaml installed, else pure-Python) that tags each mapping with line."""


class _PurePythonLineLoader(_PurePythonKeySafeLoader):
    """Always pure-Python SafeLoader for byte-identical YAML error diagnostics."""


def _note_document_root(loader, node: yaml.MappingNode) -> bool:
    """True when `node` is the document's own top-level mapping.

    Construction walks the composed graph depth-first from the root, so a
    loader's first constructed mapping is its document's root -- and the
    root's `defaults:` key names the one mapping whose lost values every
    item inherits. The value node is kept by identity: every node of a
    composed document stays alive through construction, so `is` compares
    are exact where line numbers are not (see DuplicateKey.is_defaults).
    """
    if getattr(loader, "mappings_constructed", 0):
        return False
    loader.mappings_constructed = 1
    for key_node, value_node in node.value:
        if isinstance(key_node, yaml.ScalarNode) and key_node.value == "defaults":
            loader.defaults_node = value_node
            break
    return True


def _collect_duplicates(loader, node: yaml.MappingNode, is_top: bool = False) -> None:
    """Record this mapping's repeated keys on the loader instance.

    Collected rather than raised: the caller still wants the rest of the file
    parsed (every other duplicate in it reported too), and PyYAML's own
    last-wins result is what the remaining diagnostics are correctly judged
    against. The one caller that cannot proceed either way is a config file,
    which raises once it has the whole list.
    """
    is_defaults = node is getattr(loader, "defaults_node", None)
    duplicates = _duplicate_keys(node, is_top=is_top, is_defaults=is_defaults)
    if not duplicates:
        return
    collected = getattr(loader, "duplicate_keys", None)
    if collected is None:
        collected = []
        loader.duplicate_keys = collected
    collected.extend(duplicates)


def _base_constructor(loader):
    """The mapping constructor this loader's subclass overrode, to call it."""
    return loader.__class__.__bases__[0] if loader.__class__.__bases__ else type(loader)


def _construct_mapping(loader, node: yaml.MappingNode) -> dict:
    _preserve_surrogate_scalars(node)
    _collect_duplicates(loader, node, _note_document_root(loader, node))
    mapping = _base_constructor(loader).construct_mapping(loader, node, deep=True)
    mapping["__line__"] = node.start_mark.line + 1
    return mapping


_LineLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)
_PurePythonLineLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)


class _DupSafeLoader(_SafeLoaderClass):
    """SafeLoader that records a repeated mapping key, and adds no bookkeeping.

    `_LineLoader`'s `__line__` tagging is exactly what a config file must not
    have: `configcheck` walks every key of every block and would report the
    bookkeeping key as an unknown setting. Same detector, same records, no tag.
    """


class _PurePythonDupLoader(_PurePythonLoaderBase):
    """Always pure-Python twin of `_DupSafeLoader`, for the retry below."""


def _construct_mapping_dupes(loader, node: yaml.MappingNode) -> dict:
    # The surrogate-scalar retag is not optional here: a hand-written
    # `refdes-schema.yaml` may declare a type whose name is 11 digits of the
    # key alphabet, and YAML 1.1 resolves that to an int. `yaml_safe_load`
    # (via `_construct_key_mapping`) keeps such a key a string, so the
    # checked variant must too -- otherwise the two loaders disagree on the
    # same bytes and `schema.load_project` crashes on `tname[:3]`.
    _preserve_surrogate_scalars(node)
    _collect_duplicates(loader, node, _note_document_root(loader, node))
    return _base_constructor(loader).construct_mapping(loader, node, deep=True)


_DupSafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping_dupes
)
_PurePythonDupLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping_dupes
)


def _as_text(stream_or_text) -> str:
    """A stream handle's text, or the text itself; bytes decoded as UTF-8."""
    if hasattr(stream_or_text, "read"):
        text = stream_or_text.read()
        if isinstance(text, bytes):
            text = text.decode("utf-8")
        return text
    return stream_or_text


def yaml_safe_load(stream_or_text) -> Any:
    """Load YAML with libyaml when available; same resolver/semantics as SafeLoader.
    On any YAML parse error, retry with the pure-Python loader and raise the
    pure-Python exception so diagnostics stay byte-identical to the pre-C-loader
    behaviour (libyaml's exception messages and caret placement differ).
    Stream handles are read to text first so the retry can use the same content."""
    text = _as_text(stream_or_text)
    try:
        return yaml.load(text, Loader=_KeySafeLoader)
    except yaml.YAMLError:
        return yaml.load(text, Loader=_PurePythonKeySafeLoader)


def read_store_text(path: str) -> str:
    """One `.refdes/` store file, read as text; a directory is
    `IsADirectoryError` on every platform.

    `open()` on a directory raises `IsADirectoryError` on POSIX and
    `PermissionError` on Windows (its `CreateFile` refuses directories
    without backup semantics), so a store reader cannot rely on catching
    the exception afterwards -- a catch-only fix is POSIX-only, and the
    raw traceback the wrap was supposed to prevent survives on Windows
    under a different errno. So the helper checks first, and converts the
    race (a directory that appears between check and open, which on
    Windows surfaces as `PermissionError`) into the same
    `IsADirectoryError`: every caller keeps exactly one `except
    IsADirectoryError` clause naming the path. A missing file is
    `FileNotFoundError`, like `open()`; callers keep their own absent-file
    posture. `UnicodeDecodeError` propagates from the read, as before.
    """
    if os.path.isdir(path):
        raise IsADirectoryError(path)
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except PermissionError:
        if os.path.isdir(path):
            raise IsADirectoryError(path) from None
        raise


def yaml_safe_load_checked(stream_or_text) -> tuple[Any, list[DuplicateKey]]:
    """`yaml_safe_load`, plus every mapping key this document spelled twice.

    For the config files, which are hand-authored YAML where a repeat is as
    silent as it is in an item file and, for a `site:` or a `standard:` block,
    loses a whole setting rather than one field. The same `_duplicate_keys`
    walk the item-file loaders run, and the same `_load_line_marked` shape, so
    there is one detector rather than two that could disagree about what a
    repeat is.

    A document with a *syntax* error still raises YAMLError and reports only
    that: PyYAML fails before it reaches the later mappings, exactly as it does
    for an item file. Fix the syntax first; the repeat is still there.
    """
    text = _as_text(stream_or_text)
    try:
        return _load_line_marked(text, _DupSafeLoader)
    except yaml.YAMLError:
        # Same byte-identical-diagnostic guarantee as `yaml_safe_load`: the
        # retry raises the pure-Python exception, so the second return value
        # is never reached on this path.
        return yaml.load(text, Loader=_PurePythonDupLoader), []


def _strip_lines(obj: Any) -> Any:
    """Remove the __line__ bookkeeping key from nested structures."""
    if isinstance(obj, dict):
        return {k: _strip_lines(v) for k, v in obj.items() if k != "__line__"}
    if isinstance(obj, list):
        return [_strip_lines(v) for v in obj]
    return obj


def _link_targets(
    project: Project,
    key: str,
    value: Any,
    rel: str,
    line: int,
    item_id: str,
) -> list[str]:
    """Read one link verb's authored value into the list of targets it declares.

    A bare scalar is one edge (`satisfies: REQ-001` is a list of one), so a
    non-list becomes a one-element list here -- that leniency is the model's
    and stays. Every *entry* must then be a plain string. Run 6a's F9 was what
    the old `str(t)` did to anything else: a mapping element -- what an author
    writes when a link verb gets the shape of the `options:` block above it --
    survived into `Item.links` as the repr of the loader's own line-tagged
    dict, and the dangling-reference rule reported
    `satisfies points at "{'name': ..., '__line__': 6}"`, quoting internal
    bookkeeping at the person who has to fix the file. Refused here, at the
    verb and the index that carry it, the way `options[0]` is, and dropped:
    an entry that is not an id cannot name a target, and the dangling rule
    must not get the dict. The preview strips `__line__` so the message shows
    the entry as written, not as the loader stored it.
    """
    targets = value if isinstance(value, list) else [value]
    resolved: list[str] = []
    for index, target in enumerate(targets):
        if not target:
            continue
        if isinstance(target, str):
            resolved.append(target)
            continue
        preview = _strip_lines(target) if isinstance(target, (dict, list)) else target
        project.error(
            f"{key}[{index}]: {dates_mod.describe_value(preview)} is not a string -- a link target is "
            f"one item id per entry, as in {key}: [ID-001, ID-002]",
            file=rel,
            line=line,
            item_id=item_id,
        )
    return resolved


def _relpath(project: Project, path: str) -> str:
    try:
        return os.path.relpath(path, project.root).replace("\\", "/")
    except ValueError:
        return path.replace("\\", "/")


# Substrings PyYAML's own exception carries when a bare '>'/'>=' is misread as
# a folded-block-scalar indicator rather than a comparison -- checked with
# `or` (either is sufficient) because the exact wording of `.problem` differs
# by what immediately follows the '>' (see finding 13's own repro: '>= ' fails
# with "chomping or indentation indicators", a bare '> 9' fails with "expected
# a comment or a line break" instead), while `.context` stays this one string
# either way.
_CHOMPING_PROBLEM = "chomping or indentation indicators"
_BLOCK_SCALAR_CONTEXT = "while scanning a block scalar"


def _yaml_error_report(exc: yaml.YAMLError, lines: list[str], offset: int) -> tuple[str, int]:
    """(message, line) for a YAMLError raised while parsing part of a file.

    `line` is the real, 1-indexed source line the exception's own mark names,
    falling back to 1 only when no mark is set at all -- not a blanket
    default, which was the actual bug (finding 13's real point: this was
    wrong for every malformed YAML file, not just the '>' gotcha). `lines` is
    the *whole file's* lines (0-indexed); `offset` is how many of them
    precede the text actually handed to the YAML parser (0 for a full-file
    parse; the first content line's index for a slice, e.g. front matter),
    since a mark's own `.line` is relative to whatever text was parsed, not
    the file it came from.

    `message` adds a targeted hint for the single most common way this fails:
    a bare '>' or '>=' value, which YAML reads as a folded-block-scalar
    indicator rather than a comparison. Detection is scoped to the source
    line's actual content at the failure point, not to any particular field
    name -- the same gotcha hits any field, not just `limit:`.
    """
    mark = getattr(exc, "problem_mark", None)
    if mark is None:
        return str(exc), 1

    line = offset + mark.line + 1
    message = str(exc)

    is_block_scalar_failure = _CHOMPING_PROBLEM in (
        getattr(exc, "problem", None) or ""
    ) or _BLOCK_SCALAR_CONTEXT in (getattr(exc, "context", None) or "")
    if is_block_scalar_failure:
        # context_mark, when present, points at the '>' itself; problem_mark
        # points at whatever character broke the scan just after it (the '='
        # in '>=', for instance) -- prefer the more precise one.
        pointer = getattr(exc, "context_mark", None) or mark
        real_idx = offset + pointer.line
        source_line = lines[real_idx] if 0 <= real_idx < len(lines) else ""
        value = source_line[pointer.column :]
        if value.startswith(">"):
            operator = ">=" if value.startswith(">=") else ">"
            message += (
                f" -- a value starting with {operator!r} needs quotes here: YAML "
                f"reads a bare '>' as the start of a block scalar, not a "
                f'comparison. Try "{value.strip()}".'
            )

    return message, line


def _suggest(name: str, known: list[str]) -> str:
    close = difflib.get_close_matches(name, known, n=1, cutoff=0.6)
    return f" Did you mean {close[0]!r}?" if close else ""


def _only_key(mapping: dict[str, Any], key: str) -> bool:
    """True if `mapping`'s one real key (ignoring line bookkeeping) is `key`
    -- the same shape test that already distinguished a `defaults:`-only
    block from an item, generalized so `section:` markers use it too."""
    return {k for k in mapping if k != "__line__"} == {key}


# The `split:` manifest block (docs/design/file-splitting.md §1): the tool's
# own addition to every chunk of a split file, in the single-key marker-block
# pattern `_only_key` already owns (precedents `defaults:` and `section:`).
# `file:` names the chunk-1 basename (the logical identity), `part:` is the
# authoritative order, `of:` the warn-only cross-check, `split_of:` the
# sha256 of the pre-split bytes. `manifest:`/`preamble:` record the byte
# lengths of every region the tool inserted at the chunk head -- the merge
# is byte arithmetic over these spans (§5).
SPLIT_MANIFEST_REQUIRED = ("file", "part", "of", "split_of")
SPLIT_MANIFEST_KEYS = frozenset(
    {*SPLIT_MANIFEST_REQUIRED, "manifest", "preamble"}
)
# The list-file spelling of the same manifest (§1): a comment line, because
# YAML comments are invisible to the structural list loader.
SPLIT_COMMENT_RE = re.compile(r"^# refdes-split:\s*(\{.*\})[ \t]*$")
# A manifest block's `split_of:` must at least look like a sha256 hex: the
# digest is what the merge verifies against, so a mangling is named at
# parse time, not discovered by a refused merge.
SPLIT_DIGEST_RE = re.compile(r"\A[0-9a-f]{64}\Z")


def split_manifest_block(parsed: dict[str, Any]) -> dict[str, Any] | None:
    """The facts of a Markdown front-matter mapping that is a `split:`
    manifest block (single key `split:`, mapping value), else None.

    Recognition is unconditional: a chunk file self-describes (§1), so the
    manifest must be readable from the files themselves whatever the
    project's `split:` settings say. Malformed facts are reported by
    `_register_split_manifest`, not by falling through to item building --
    a manifest is never an item.
    """
    if not _only_key(parsed, "split"):
        return None
    value = parsed.get("split")
    if not isinstance(value, dict):
        return None
    return {k: v for k, v in value.items() if k != "__line__"}


def split_marker_block(parsed: dict[str, Any]) -> bool:
    """True for a block whose only key is `split: true` -- the manual split
    marker (docs/design/file-splitting.md §7.4), the same single-key
    marker-block mechanism as `section:`. Honored (skipped, not built) only
    where `split.files.<path>.markers` is on; off by default so a prose
    `---` rule stays literal (parse_markdown_file's own rule)."""
    return _only_key(parsed, "split") and parsed.get("split") is True


def split_manifest_comment(text: str) -> dict[str, Any] | None:
    """The facts of a list file's `# refdes-split: {...}` tool-comment
    manifest (§1) -- the first such line in the text, else None.

    The structural YAML loader cannot see comments, so the list-file
    manifest is recognized on the raw text; the merge strips it by the
    recorded byte span, never by re-parsing (§5).
    """
    for line in text.split("\n"):
        match = SPLIT_COMMENT_RE.match(line.strip())
        if match is not None:
            try:
                facts = yaml_safe_load(match.group(1))
            except yaml.YAMLError:
                facts = None
            if isinstance(facts, dict):
                return {k: v for k, v in facts.items() if k != "__line__"}
            # The line matched the manifest shape and its payload did not
            # parse (or is not a mapping): name it as the mangling it is.
            return {"__malformed__": True}
    return None


def _register_split_manifest(
    project: Project, rel: str,     facts: dict[str, Any],
) -> Any:
    """Validate one recognized manifest's facts and register the chunk on
    `project.split_chunks`; returns the SplitChunk, None when the manifest
    is too malformed to name the group (each problem already reported)."""
    from .model import SplitChunk

    if facts.get("__malformed__"):
        project.error(
            "a `# refdes-split:` manifest comment is present but its "
            "payload does not parse as a mapping -- the manifest is "
            "written by 'refdes split'; restore it from version control "
            "or re-split the file",
            file=rel, line=1,
        )
        return None
    problems: list[str] = []
    for key in SPLIT_MANIFEST_REQUIRED:
        if facts.get(key) is None:
            problems.append(f"missing {key!r}")
    for key in facts:
        if key not in SPLIT_MANIFEST_KEYS:
            problems.append(f"unknown key {key!r}")
    file_name = facts.get("file")
    if file_name is not None and not (isinstance(file_name, str) and file_name.strip()):
        problems.append("'file' is not a file name")
    part = facts.get("part")
    of = facts.get("of")
    for name, value in (("part", part), ("of", of)):
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 1):
            problems.append(f"{name!r} is not a positive whole number")
    split_of = facts.get("split_of")
    if split_of is not None and not (
        isinstance(split_of, str) and SPLIT_DIGEST_RE.match(split_of)
    ):
        problems.append("'split_of' is not a sha256 hex digest")
    spans = {}
    for key in ("manifest", "preamble"):
        value = facts.get(key, 0)
        if value is None:
            value = 0
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            problems.append(f"{key!r} is not a byte count")
        else:
            spans[key] = value
    if problems:
        project.error(
            f"split: manifest is malformed: {', '.join(problems)} -- the "
            "manifest is written by 'refdes split'; merge it back with "
            f"'refdes split {rel} --undo' (by hand only if the tool "
            "refuses the digest check)",
            file=rel, line=1,
        )
        return None
    chunk = SplitChunk(
        file=str(file_name).strip(),
        part=int(part),
        of=int(of),
        split_of=str(split_of),
        manifest=spans["manifest"],
        preamble=spans["preamble"],
    )
    project.split_chunks[rel] = chunk
    return chunk


# The two shapes a duplicate takes, and the one-line fix for each. A list file
# has a way to lose an entry's `- ` marker that a Markdown file does not, and
# that is the shape worth leading with: it is what the F2.1 remedy's own
# "drop the `key:` value and let `id:` open the entry" advice produces, and
# nothing else about the file looks wrong afterwards.
_LIST_MERGE_REMEDY = (
    "Usually a list entry's opening '- key:' line lost its '- ' with it, which "
    "merges that entry's remaining fields into the entry above: put the '- ' "
    "back on its own line. Otherwise delete one of the two lines."
)
_MARKDOWN_MERGE_REMEDY = (
    "Usually a hand-merge or a partial delete left two copies of one key in a "
    "single item's front matter: delete one of the two lines."
)


def _duplicate_entry_id(
    entries: list[Any], record: DuplicateKey
) -> tuple[str | None, str]:
    """Whose mapping a duplicate sits in: (item id, context) for the message.

    An entry's own `__line__` is the start line of the mapping the entry *is*,
    so a repeat among the entry's top-level keys names the item exactly. A
    repeat further down -- inside `on_change:`, say -- belongs to the entry that
    contains it, found by the last entry starting at or before it. A repeat
    *inside* the `defaults:` mapping is named for what it is, since a value
    lost there is inherited by every item in the file -- identified by the
    node's structural identity (DuplicateKey.is_defaults), not by line: an
    inline-flow `defaults: { ... }` on the file's first line starts the
    defaults mapping on the same line as the document's own top-level
    mapping, and a line comparison attributed a top-level repeat (a second
    `items:`) to the defaults block. Anything else (a repeat in the file's
    own top-level mapping) has no item to name.
    """
    starts = {
        entry["__line__"]: entry
        for entry in entries
        if isinstance(entry, dict) and isinstance(entry.get("__line__"), int)
    }
    if record.mapping_line in starts:
        return _entry_item_id(starts[record.mapping_line]), ""
    if record.is_defaults:
        return None, " (in this file's defaults:, so every item here inherited it)"
    if record.is_top:
        return None, ""
    enclosing = [start for start in starts if start <= record.first_line]
    if enclosing:
        return _entry_item_id(starts[max(enclosing)]), ""
    return None, ""


def _entry_item_id(entry: dict[str, Any]) -> str | None:
    """The display id a parsed entry kept -- YAML's last-wins answer, which is
    the id every other diagnostic about this entry is attached to."""
    item_id = entry.get("id")
    if isinstance(item_id, str) and item_id:
        return item_id
    return None


def _duplicate_outcome(record: DuplicateKey) -> str:
    """What the repeat costs, as one clause -- shared by the item-file and the
    config diagnostic so the two cannot drift into telling different stories
    about the same document.

    Two rules, both about never claiming a loss that did not happen: a repeat
    whose two values are identical says so, and a value too long to quote (a
    `body:` sentence) is named by its line rather than pasted.
    """
    if record.first_value is None or record.second_value is None:
        # Not both values are short scalars (see _scalar_text), so quoting
        # either would bury the message.
        return f"the value on line {record.first_line} is lost"
    if record.first_value == record.second_value:
        # Nothing is lost, and saying otherwise would be the one wrong thing
        # in a message whose job is to be believed. A repeat that agrees with
        # itself is still a mistake -- one of the two lines was not meant to
        # be there.
        return (
            f"both lines read {record.second_value!r}, so nothing is lost "
            f"here, but a mapping may only carry one of them"
        )
    return f"{record.first_value!r} is dropped for {record.second_value!r}"


def _duplicate_where(record: DuplicateKey) -> str:
    """The line of each occurrence, or the one line both sit on.

    A single-line flow mapping puts both occurrences on one line, and
    "(lines 3 and 3)" reads like a bug in the diagnostic rather than in the
    file.
    """
    if record.first_line == record.second_line:
        return f", twice on line {record.first_line}"
    return f" (lines {record.first_line} and {record.second_line})"


def _duplicate_key_message(
    record: DuplicateKey, remedy: str, context: str = "", extra: str = ""
) -> str:
    """`duplicate key 'x' in one mapping (lines N and M) -- ...`, the one shape.

    `context` and `extra` are the two per-file additions: `context` sits inside
    the first clause (` (in this file's defaults:, ...)`) because that is where
    the item-file report puts it, and `extra` is a trailing clause about the
    key itself (`; an 'id:' lost this way is a whole item, not a field`). Both
    default to nothing, which is the config diagnostic's case.
    """
    return (
        f"duplicate key {record.key!r} in one mapping{context}"
        f"{_duplicate_where(record)} -- YAML keeps the last, so "
        f"{_duplicate_outcome(record)}{extra}. {remedy} See "
        f"{docs_url_mod.ITEMS_FIELDS_DOCS}."
    )


def _report_duplicate_keys(
    project: Project,
    rel: str,
    records: list[DuplicateKey],
    remedy: str,
    item_id: str | None = None,
    context: str = "",
) -> None:
    """One hard error per repeated key, and the file joins the do-not-rewrite set.

    An error, not a warning: the repeat is already resolved by the time
    anything reads the file, so the value on the earlier line is gone from the
    model and -- for an `id:` -- so is the item it named. Nothing else in the
    file says so; the only other trace is whatever reference the vanished
    id left dangling somewhere else. `project.duplicate_key_files` is what
    stops the rest of the load from normalising the evidence away before the
    author has seen it.
    """
    for record in records:
        project.error(
            _duplicate_key_message(
                record,
                remedy,
                context,
                "; an 'id:' lost this way is a whole item, not a field"
                if record.key == "id"
                else "",
            ),
            file=rel, line=record.second_line, item_id=item_id,
        )
    if records:
        project.duplicate_key_files.add(rel)
    id_by_mapping: dict[tuple[int, bool, bool], list[DuplicateKey]] = {}
    for record in records:
        if (
            record.key == "id"
            and record.first_value is not None
            and record.second_value is not None
        ):
            id_by_mapping.setdefault(
                (record.mapping_line, record.is_defaults, record.is_top), []
            ).append(record)
    # Grouped by mapping because a caller that hands over a whole file's
    # records (the shape-error bails in parse_list_file) mixes mappings:
    # entry A's lost id must not chain to entry B's survivor.
    for mapping_records in id_by_mapping.values():
        # YAML keeps the last, so with `id:` written three times every
        # earlier value is lost to the mapping's FINAL one, not to the value
        # on its own record's second line (records pair consecutive
        # occurrences).
        survivor = mapping_records[-1].second_value
        for record in mapping_records:
            if record.first_value != survivor:
                project.duplicate_id_losses.setdefault(
                    record.first_value, (survivor, rel)
                )


def _shift_duplicates(
    records: list[DuplicateKey], offset: int
) -> list[DuplicateKey]:
    """Re-base records parsed from a slice onto the file's own line numbers.

    A Markdown front-matter block is handed to the YAML parser on its own, so
    every mark it produces is relative to the block; `offset` is how many file
    lines precede it.
    """
    if not offset:
        return records
    return [
        record._replace(
            first_line=record.first_line + offset,
            second_line=record.second_line + offset,
            mapping_line=record.mapping_line + offset,
        )
        for record in records
    ]


def _resolve_section_marker(
    project: Project, marker: dict[str, Any], default_type: Any, rel: str, line: int
) -> str | None:
    """`marker` is already known to be a `section:`-only block/entry (finding
    6, built instead of the type-keyed `items:` mapping: same spelling in
    both formats, a bare fenced block in Markdown, a single-key list entry in
    YAML, since neither format's structure lets the other spelling work in
    both). Validate its value against a `defaults: {type: ...}` this file may
    also declare and return the asserted type, or None if the marker is
    malformed or conflicts (both already reported as errors).

    A section *asserts* rather than defaults -- unlike an ordinary
    `defaults: {type: X}`, which an item is always free to override, a
    section states what its items are. A file-level default that disagrees
    with an active section isn't a fallback being overridden, it's the file
    contradicting itself, so it's a hard error naming both values rather than
    a silent pick-a-winner.
    """
    value = marker.get("section")
    if not isinstance(value, str) or not value:
        project.error("'section:' must name a type (a non-empty string)", file=rel, line=line)
        return None
    if default_type is not None and default_type != value:
        project.error(
            f"'section: {value}' conflicts with this file's own "
            f"'defaults: {{type: {default_type}}}' -- a section asserts what "
            f"its items are; reconcile the two rather than leaving them to "
            f"silently disagree. Drop 'type:' from defaults:, or make it "
            f"match.",
            file=rel, line=line,
        )
        return None
    return value


def _apply_section(
    project: Project,
    merged: dict[str, Any],
    section_type: str | None,
    section_line: int | None,
    rel: str,
    line: int,
) -> bool:
    """If a section is active, enforce that `merged` (an item's fields,
    already layered over `defaults:`, before `_build_item` sees them) agrees
    with its asserted type, then stamp that type in. False means this item
    contradicts its enclosing section and was already reported -- the caller
    must skip it rather than build it. An item that omits `type:` entirely
    (the normal case: that's the whole point of a section) always agrees by
    construction; an item that restates the same type agrees too and is left
    alone. Only an item naming a *different* type is a conflict, since a
    section asserts rather than defaults (see _resolve_section_marker)."""
    if section_type is None:
        return True
    item_type = merged.get("type")
    if item_type is not None and item_type != section_type:
        project.error(
            f"item declares type {dates_mod.describe_value(item_type)} but sits inside a "
            f"'section: {section_type}' block (opened at line {section_line}) "
            f"-- a section asserts its items' type; this one disagrees. Move "
            f"the item out of the section, or fix whichever of the two is "
            f"wrong.",
            file=rel, line=line,
        )
        return False
    merged["type"] = section_type
    return True


def _resolve_id_value(
    project: Project, raw_id: Any, rel: str, line: int
) -> tuple[str, str, bool]:
    """Split a raw `id:` value into (item_id, numeric_id_hint, rejected).

    Four shapes:

    - absent/blank -- `item_id`/`numeric_id_hint` both "", `rejected` False:
      the item is pending, same as always.
    - a full id (`REQ-001`, or anything else that isn't purely digits) --
      `item_id` is that string, the other two stay "" / False.
    - a bare number (finding 8 Part 1: `id: 001`, meant to expand to
      `REQ-001` once `refdes id` sees a prefix to attach) -- `item_id` stays
      "" (still pending) and `numeric_id_hint` carries the literal digit
      string.
    - a rejected number (see below) -- `item_id` stays "" but `rejected` is
      True, which keeps it *out* of `project.pending`: this item's `id:` is
      not safely blank, so `refdes id` must never treat it as free to
      allocate into. The already-reported error is the only diagnostic;
      nothing here is a placeholder waiting for the allocator.

    The bare-number case only accepts a *string* of digits, never an int:
    YAML resolves an unquoted leading zero as octal (`id: 042` parses to the
    integer 34, not 42), so trusting `raw_id` as a number here would risk
    silently freezing the wrong id forever -- the exact class of harm this
    finding exists to prevent. An unquoted number is refused with a
    diagnostic naming the fix (quote it) rather than guessed at.
    """
    if isinstance(raw_id, bool):
        return "", "", False  # YAML's `id: yes`/`no` -- not a number, not a valid id either way
    if isinstance(raw_id, (int, float)):
        # Deliberately not naming raw_id as "what you typed": by the time
        # YAML hands it here, an unquoted leading zero has already been
        # silently reinterpreted (042 -> 34), so raw_id may already be wrong
        # -- there's nothing left to recover it from.
        project.error(
            "id: is an unquoted number -- YAML reads a leading zero as octal "
            "(042 silently becomes 34, not 42), so trusting it here risks "
            "freezing the wrong id forever. Quote the value as a string "
            '(id: "042") so the digits are used literally, or write the '
            "complete id by hand.",
            file=rel, line=line,
        )
        return "", "", True
    if not raw_id:
        return "", "", False
    text = str(raw_id).strip()
    if text.isdigit():
        return "", text, False
    return text, "", False


def _value_shape(value: Any) -> str:
    """What a YAML value *is*, in the words a diagnostic should use -- not
    `type(value).__name__`, which says 'str' where the author wrote
    `tags: "power, analog"` and needs to be told 'a string'."""
    if isinstance(value, bool):
        return "a boolean"
    if isinstance(value, (int, float)):
        return "a number"
    if isinstance(value, str):
        return "a string"
    if isinstance(value, dict):
        return "a mapping"
    return f"a {type(value).__name__}"


def _reject_scalar_collection(
    project: Project,
    name: str,
    fspec,
    value: Any,
    rel: str,
    line: int,
    item_id: str,
) -> None:
    """Fail the build when a collection-typed field was written as a scalar.

    `tags: "power, analog"` is not a list of two tags, and nothing downstream
    can tell the difference: the value survives as the single tag
    `"power, analog"`, the build is green, and the only place a newcomer
    checks -- `refdes ls --tag analog` -- still "finds" the item, because tag
    matching is a substring test. So the wrong value looks right everywhere it
    can be looked at, which is what makes this a build error and not a
    warning.

    Refusing rather than splitting on a comma is deliberate: a delimiter guess
    is right for `"power, analog"` and silently wrong for `"power, analog, 3.3V"`
    or a tag that legitimately contains a comma. The editor's create path
    already takes the same posture on the same fields
    (`serve/edit.py::_creation_fields`) -- the loader had no equivalent, which
    was the actual inconsistency.

    A bare `tags:` (YAML null) is left to the existing explicit-null
    diagnostic, which coalesces it into the field's default with a warning --
    that one is already reported, and reporting it twice for one keystroke
    helps nobody.
    """
    if value is None or isinstance(value, list):
        return
    if fspec.type not in NON_SCALAR_FIELD_TYPES:
        return
    preview = dates_mod.describe_value(value)
    if len(preview) > 60:
        preview = preview[:57] + "..."
    # Say the comma part only when there is one: for `tags: power` a substring
    # search does find the item, and a diagnostic claiming otherwise would be
    # a second wrong thing in a message whose job is to be believed.
    consequence = (
        ": the comma is part of the value, so a search for either of those "
        "values matches only by substring, and the stored value is never "
        "equal to either of them"
        if isinstance(value, str) and "," in value
        else ": the build cannot tell whether you meant that one value or several"
    )
    project.error(
        f"field {name!r} is a {fspec.type} field, but it was given "
        f"{_value_shape(value)} {preview} -- write it as a list, one entry per "
        f"value ({name}: [first, second]). A scalar is never split; it is kept "
        f"as one entry{consequence}.",
        file=rel, line=line, item_id=item_id or "?",
    )


_LEGACY_LOG_RENAMED = (
    "mode 'log' was renamed to 'timeline' (vocabulary review P9: the mode "
    "names the future field-level timeline, and `log` collided with the "
    "`log` item type) -- rename this value in the source file. It is read "
    "as 'timeline' in this build so the change policy is not silently lost."
)


def _legacy_log_allowed(project: Project) -> bool:
    """Vocabulary review P9: a project pinned below hardware@3 still spells
    the timeline mode `log` -- the released standards name it that way in
    their own yaml -- and its items may say so too. Everywhere else the old
    spelling is the rename error below, and the only reason it still *reads*
    is that `log` and `timeline` behave identically today.
    """
    return accepts_old_on_change_log(project.standard_version)


def _apply_change_override(
    project: Project,
    item: Item,
    value: Any,
    rel: str,
    line: int,
    spec: "ItemType",
) -> None:
    """Parse an item's `on_change:` front-matter override into `item`.

    A `log` mode anywhere in the override (scalar, `mode:` or a `fields:`
    entry) is canonicalised to `timeline`; the old spelling errors first
    unless the project's standard pin still carries it (P2's hard-error
    posture, applied-but-named like the `history:` rename above).

    Every mode value inside the mapping -- `mode:` and each `fields:`
    entry -- is checked against ON_CHANGE_MODES like the scalar form is,
    unknown mapping keys and `fields:` entries naming a field the type
    does not declare are named, and a `fields:` that is not a mapping at
    all is reported instead of crashing the hash layer downstream; a bad
    entry is dropped (like the scalar form drops its whole override) so
    the invalid mode never reaches the change-tracking layer.
    """
    if isinstance(value, str):
        if value == ON_CHANGE_LOG_OLD:
            if not _legacy_log_allowed(project):
                project.error(
                    f"on_change: {_LEGACY_LOG_RENAMED}",
                    file=rel,
                    line=line,
                    item_id=item.id,
                )
            value = TIMELINE
            item.on_change_override = {"authored_modes": {"mode": ON_CHANGE_LOG_OLD}}
        if value not in ON_CHANGE_MODES:
            project.error(
                f"on_change: {value!r} must be one of {', '.join(ON_CHANGE_MODES)}",
                file=rel,
                line=line,
                item_id=item.id,
            )
            return
        item.on_change_override["mode"] = value
    elif isinstance(value, dict):
        item.on_change_override = _strip_lines(value)
        override = item.on_change_override
        authored: dict[str, Any] = {}
        legacy_ok = _legacy_log_allowed(project)
        if override.get("mode") == ON_CHANGE_LOG_OLD:
            if not legacy_ok:
                project.error(
                    f"on_change: {_LEGACY_LOG_RENAMED}",
                    file=rel,
                    line=line,
                    item_id=item.id,
                )
            override["mode"] = TIMELINE
            authored["mode"] = ON_CHANGE_LOG_OLD
        elif "mode" in override and override["mode"] not in ON_CHANGE_MODES:
            project.error(
                f"on_change mode: {dates_mod.describe_value(override['mode'])} must be one of {', '.join(ON_CHANGE_MODES)}",
                file=rel,
                line=line,
                item_id=item.id,
            )
            del override["mode"]
        fields = override.get("fields")
        if "fields" in override and not isinstance(fields, dict):
            # B8: a non-mapping `fields:` (list, string, number, null) used to
            # sail through -- this function only validated the dict shape --
            # and crashed model.on_change_for's `.get("fields", {}).get(...)`
            # in every command that computes a hash. Name it and drop it;
            # the rest of the override (mode:, reason:) still applies.
            project.error(
                f"on_change fields: must be a mapping of field name to mode, "
                f"got {fields!r} -- write it as fields: {{status: timeline}}",
                file=rel,
                line=line,
                item_id=item.id,
            )
            del override["fields"]
            fields = None
        if isinstance(fields, dict):
            for fname, fmode in list(fields.items()):
                if fname not in spec.fields and fname != "body":
                    # F15: an entry naming a field the type does not declare
                    # is inert -- on_change_for is only ever asked for
                    # declared fields plus the special `body` name. Same
                    # error-and-drop posture as an unknown mapping key.
                    project.error(
                        f"on_change fields.{fname}: type {item.type!r} has no field {fname!r}"
                        f" -- declared fields: {', '.join([*spec.fields, 'body'])}",
                        file=rel,
                        line=line,
                        item_id=item.id,
                    )
                    del fields[fname]
                elif fmode == ON_CHANGE_LOG_OLD:
                    if not legacy_ok:
                        project.error(
                            f"on_change fields.{fname}: {_LEGACY_LOG_RENAMED}",
                            file=rel,
                            line=line,
                            item_id=item.id,
                        )
                    fields[fname] = TIMELINE
                    authored.setdefault("fields", {})[fname] = ON_CHANGE_LOG_OLD
                elif fmode not in ON_CHANGE_MODES:
                    project.error(
                        f"on_change fields.{fname}: {dates_mod.describe_value(fmode)} must be one of {', '.join(ON_CHANGE_MODES)}",
                        file=rel,
                        line=line,
                        item_id=item.id,
                    )
                    del fields[fname]
        for key in list(override):
            if key not in ("fields", "mode", "reason"):
                project.error(
                    f"on_change: unknown key {key!r} -- must be one of fields, mode, reason",
                    file=rel,
                    line=line,
                    item_id=item.id,
                )
                del override[key]
        if authored:
            # #196 review: the canonicalisation above is for behaviour; the
            # audit report prints the spelling the file carries, which on a
            # pre-v3 pin is `log` -- the same reading schema.py's
            # "keep the standard's own spelling" comment gives its fields.
            override["authored_modes"] = authored
        if override.get("fields") and not override.get("reason"):
            project.warn(
                "item-level on_change override has no 'reason'; suppression should be "
                "self-documenting",
                file=rel,
                line=line,
                item_id=item.id,
            )


def _build_item(
    project: Project,
    raw: dict[str, Any],
    rel: str,
    line: int,
    body: str = "",
    inherited: frozenset[str] = frozenset(),
    defaults_line: int | None = None,
    body_line: int | None = None,
) -> Item | None:
    type_name = raw.get("type")
    if not type_name:
        project.error("item has no 'type'", file=rel, line=line)
        return None
    spec = project.types.get(str(type_name))
    if spec is None:
        preset_name = project.preset_provided_types.get(str(type_name))
        if preset_name:
            project.error(
                f"unknown type {type_name!r} -- it was provided by the "
                f"{preset_name!r} preset, which is not listed under "
                f"standard.presets:. Add it back, or migrate this item to a "
                f"declared type.",
                file=rel, line=line,
            )
        else:
            retired = _RETIRED_TYPES.get(str(type_name)) or _RETIRED_PRESET_TYPES.get(
                str(type_name)
            )
            if retired is not None and retired[0] in project.types:
                project.error(
                    f"unknown type {type_name!r} -- {retired[1]}",
                    file=rel,
                    line=line,
                )
            else:
                renamed_to = _RENAMED_TYPES.get(str(type_name))
                if renamed_to is not None and renamed_to in project.types:
                    if project.standard_base and project.standard_version is not None:
                        where = f"{project.standard_base}@{project.standard_version}"
                        fix = (
                            f"If you moved standard.version: forward by hand, put it "
                            f"back and run 'refdes standard upgrade --to "
                            f"{project.standard_version}' instead -- that rewrites every "
                            f"item, and the ids too, since the prefix moved with it."
                        )
                    else:
                        where = "this project's schema"
                        fix = "Rename it here, or see 'refdes rename' to rewrite the project."
                    project.error(
                        f"unknown type {type_name!r} -- it is now {renamed_to!r} in "
                        f"{where}. {fix}",
                        file=rel,
                        line=line,
                    )
                else:
                    project.error(
                        f"unknown type {dates_mod.describe_value(type_name)}.{_suggest(str(type_name), list(project.types))}",
                        file=rel,
                        line=line,
                    )
        return None

    item_id, numeric_id_hint, id_rejected = _resolve_id_value(project, raw.get("id"), rel, line)
    item = Item(
        id=item_id,
        type=spec.name,
        source_file=rel,
        source_line=line,
        body=body,
        body_line=body_line,
        numeric_id_hint=numeric_id_hint,
        id_rejected=id_rejected,
        inherited_fields=inherited,
        defaults_line=defaults_line,
    )

    if not item.body and raw.get("body"):
        item.body = str(raw["body"])

    former_ids = raw.get("former_ids")
    if former_ids:
        item.former_ids = [str(v) for v in (former_ids if isinstance(former_ids, list) else [former_ids]) if v]

    key = raw.get("key")
    if key:
        item.key = str(key).strip()

    legacy_change_override = raw.get("history")
    if "history" in raw and "history" not in spec.fields:
        source_line = (defaults_line or line) if "history" in inherited else line
        project.error(
            "item-level history: was renamed to on_change: -- rename this key "
            "in the source file. Its override is used in this build so the "
            "change policy is not silently lost.",
            file=rel,
            line=source_line,
            item_id=item.id,
        )
        _apply_change_override(project, item, legacy_change_override, rel, source_line, spec)

    known_keys = set(spec.fields) | set(spec.links) | RESERVED | OVERRIDABLE
    for key, value in raw.items():
        if key == "__line__" or key in RESERVED:
            continue
        if key == "history" and "history" not in spec.fields:
            continue
        if key in OVERRIDABLE and key not in spec.fields:
            if key == "prefix" and value:
                item.prefix_hint = str(value)
            elif key == "board" and value:
                item.board_hint = str(value)
            elif key == "workspace" and value:
                item.workspace_hint = str(value)
            elif key == "on_change":
                # Same attribution as the field branch below: a value inherited
                # from `defaults:` is diagnosed at the defaults block's own
                # line -- the key the author has to edit is up there.
                source_line = (defaults_line or line) if key in inherited else line
                _apply_change_override(project, item, value, rel, source_line, spec)
            continue
        if key in spec.links:
            item.links[key] = _link_targets(project, key, value, rel, line, item.id)
        elif key in spec.fields:
            fspec = spec.fields[key]
            # A value inherited from `defaults:` is reported at the defaults
            # block's own line, not at whichever item happened to be first to
            # be diagnosed -- the key the author has to edit is up there.
            source_line = (defaults_line or line) if key in inherited else line
            _reject_scalar_collection(
                project, key, fspec, value, rel, source_line, item.id or "?"
            )
            item.fields[key] = _strip_lines(value)
            if fspec.type == "tasks" and isinstance(value, list):
                # Living notes H8: keep what the line-tagging loader already
                # computed for each task row, before _strip_lines discards it
                # (it must -- a __line__ key left inside a field value poisons
                # the history digest, which hashes `fields` verbatim, and the
                # content hash too for a field in `invalidate` mode; the
                # `tasks` field is `timeline` mode, so only the digest half
                # bites for it). None where
                # no line exists: a row inherited through `defaults:` (whose
                # mapping is stripped before the merge) or a malformed
                # non-mapping row.
                item.field_lines[key] = [
                    row["__line__"]
                    if isinstance(row, dict) and isinstance(row.get("__line__"), int)
                    else None
                    for row in value
                ]
        elif (spec.name, key) in _RENAMED_FIELDS:
            new_key = _RENAMED_FIELDS[(spec.name, key)]
            project.error(
                f"'{spec.name}.{key}' is now '{spec.name}.{new_key}' -- rename this "
                f"key in the source file. Its value is used for {new_key!r} in this "
                f"build so the rest of it doesn't also report a missing required "
                f"field.",
                file=rel, line=line, item_id=item.id or "?",
            )
            # `body:` (hardware@3's text:/method: -> body:) is reserved, not a
            # field -- item.body, not item.fields, is where it belongs. Only
            # takes over when nothing already populated it for real (the
            # closing-fence prose in a markdown item, or an earlier key on the
            # same entry), matching _build_item's own body-fallback rule
            # below -- never silently overwrites real body content.
            if new_key == "body":
                if not item.body:
                    item.body = str(value)
            else:
                item.fields[new_key] = _strip_lines(value)
        elif (spec.name, key) in _RENAMED_LINKS and _RENAMED_LINKS[(spec.name, key)] in spec.links:
            new_key = _RENAMED_LINKS[(spec.name, key)]
            project.error(
                f"the link verb '{spec.name}.{key}' is now '{spec.name}.{new_key}' -- "
                f"rename this key in the source file. Its targets are used as "
                f"{new_key!r} in this build so the edge is not silently dropped "
                f"while the rest of the project reports against the new name.",
                file=rel, line=line, item_id=item.id or "?",
            )
            targets = value if isinstance(value, list) else [value]
            item.links[new_key] = _link_targets(
                project, new_key, targets, rel, line, item.id
            )
        else:
            # A typo'd link name (`sattisfies:` for `satisfies:`) doesn't just lose a
            # field -- it drops a traceability edge, so it must fail the build rather
            # than pass with a warning that's easy to miss.
            #
            # A misspelled *field* name is the same failure one level down. `partnum:`
            # for `part_number:` is not a field the author wanted and the schema is
            # missing; it is that field's value going nowhere, and when the field feeds
            # a derived report -- `part_number` feeds the parts index -- the item drops
            # out of the one report the field exists to feed, with no error anywhere.
            # The value is still stored afterward, exactly as the link branch stores
            # its value below: the build is red either way, and a red build that also
            # threw the author's text away is harder to repair than one that kept it.
            #
            # Only a *confident* match moves the severity. A key close to nothing has
            # no typo interpretation -- forward-compat, a future schema version,
            # deliberate extra metadata -- and stays the warning below with its
            # did-you-mean hint untouched, the same posture `serve.filters.parse_filters`
            # takes toward an unrecognized query parameter.
            link_match = difflib.get_close_matches(key, sorted(spec.links), n=1, cutoff=0.6)
            field_match = difflib.get_close_matches(key, sorted(spec.fields), n=1, cutoff=0.6)
            preset_name = project.preset_provided_links.get(key)
            if preset_name and key not in project.link_types:
                project.error(
                    f"unknown field {key!r} on {spec.label.lower()} -- it was "
                    f"provided by the {preset_name!r} preset, which is not listed "
                    f"under standard.presets:. Add it back, or remove this link.",
                    file=rel, line=line, item_id=item.id or "?",
                )
            elif link_match:
                project.error(
                    f"unknown field {key!r} on {spec.label.lower()} -- did you mean "
                    f"the link {link_match[0]!r}? A misspelled link name silently "
                    f"drops the edge instead of erroring.",
                    file=rel, line=line, item_id=item.id or "?",
                )
            elif field_match:
                project.error(
                    f"unknown field {key!r} on {spec.label.lower()} -- did you mean "
                    f"the field {field_match[0]!r}? A misspelled field name silently "
                    f"drops it instead of erroring.",
                    file=rel, line=line, item_id=item.id or "?",
                )
            else:
                project.warn(
                    f"unknown field {key!r} on {spec.label.lower()}."
                    f"{_suggest(key, sorted(known_keys))}",
                    file=rel, line=line, item_id=item.id or "?",
                )
            item.fields[key] = _strip_lines(value)

    for fname, fspec in spec.fields.items():
        if fname not in item.fields:
            if fspec.default is not None:
                item.fields[fname] = fspec.default
        elif item.fields[fname] is None and fspec.default is not None:
            # A bare `key:` with nothing after the colon is YAML null, not absence --
            # left alone, it would look "already resolved" to validate_items() and skip
            # both the default and the enum/limit/etc. check right below it, silently
            # dropping whatever the author meant to write. Coalesce it into absent so
            # it gets the same default an omitted key would, and say so: unlike an
            # omitted key, an explicit null was something the author typed, so it's
            # worth a warning rather than a silent correction.
            item.fields[fname] = fspec.default
            project.warn(
                f"{fname!r} was written as an explicit null (a bare {fname}: with no "
                f"value) -- treating it as absent and using the default {fspec.default!r} "
                f"instead of leaving it unset and unvalidated.",
                file=rel, line=line, item_id=item.id or "?",
            )

    return item
def _yaml_mapping(text: str) -> tuple[dict | None, list[DuplicateKey]]:
    """Parse `text` as YAML: the mapping (empty -> {}), plus any duplicate keys.

    The second element is what `_construct_mapping` collected while building
    it, with lines relative to `text` -- `md_front_matter_blocks` re-bases
    them onto the file before they are reported.
    """
    try:
        parsed, duplicates = _load_line_marked(text, _LineLoader)
    except yaml.YAMLError:
        parsed, duplicates = _load_line_marked(text, _PurePythonLineLoader)
    if parsed is None:
        return {}, duplicates
    return (parsed, duplicates) if isinstance(parsed, dict) else (None, duplicates)


def _split_and_fences(
    lines: list[str], fence_idx: list[int]
) -> tuple[list[int], list[tuple[str, int]]]:
    """Walk the file once, in order, deciding which `---` fences split it.

    A three-state machine -- front matter, body, fenced code -- starting
    just after block 0's closing `---` (`fence_idx` is the raw `---` lines
    with fence_idx[0] == 0; block 0 is a split by definition):

      * front matter runs from a splitting `---` (a YAML key line follows)
        through the next `---` line, and is OPAQUE to fence tracking: it is
        YAML, where a ``` line is string content (a block scalar can carry
        one) and must never open a fence -- reading one as a fence lets it
        protect the item's own closing `---` and the item vanishes
        (PR #331 review round 2).
      * body lines open fences (CommonMark's rules narrowed to what
        matters for splitting): up to 3 spaces of indent, then 3+ of one
        fence character, and a backtick fence's info string carries no
        backtick; the block closes at the next line of the same character
        in a run at least as long with nothing after it. Fences do not nest.
      * inside a fence, `---` lines are literal text: they never split.

    An opener with no closing line before the end of the file opens
    nothing -- the least-surprising fallback is the pre-fence behavior,
    where every `---` after it keeps splitting as it always did. That
    fallback is loud, not silent (finding R11-F1): the opener is warned at
    its own line, because an unclosed fence renders the rest of the file as
    code and lets a fenced front-matter example mint a live item; when the
    file ends with a line that looks like a closer carrying an info string
    (```yaml ... ```yaml -- a closing fence cannot carry one), that line is
    named as the likely cause. A fenced
    `---` with a key line after it is the shape of an item, and
    suppression cannot tell a pasted example from an item swallowed by an
    unclosed fence (the two are structurally identical), so every
    suppressed candidate is announced: a deliberate example costs one
    warning, and an item hidden behind an unclosed fence can never vanish
    without a word (PR #331 review: no item that loads today may silently
    stop loading).

    Returns (split_idx, fence_warnings): the fences that split -- block
    0's pair and every item boundary -- in order, fenced `---` lines gone;
    and (message, line) pairs (1-based) for the caller to *warn* (the
    lowest severity, not an error): one per suppressed candidate, plus one
    for an opener left unclosed at the end of the file.
    """
    fence_set = set(fence_idx)
    split_idx = [0, fence_idx[1]]
    warnings: list[tuple[str, int]] = []
    n = len(lines)
    # Block 0's closing `---` does double duty as item 1's opener when a key
    # line follows it (the pairing loop checks the key itself); seed the walk
    # inside front matter for exactly that case.
    in_fm = bool(KEY_LINE_RE.match(lines[fence_idx[1] + 1] if fence_idx[1] + 1 < n else ""))
    opener: tuple[str, int, int] | None = None  # (char, run length, 0-based line)
    pending: list[int] = []  # `---` lines inside the currently open fence
    for i in range(fence_idx[1] + 1, n):
        line = lines[i]
        is_fence_line = i in fence_set
        if in_fm:
            if is_fence_line:
                split_idx.append(i)  # closes it (and may open the next item)
                # A closing `---` does double duty as the next item's opener
                # when a key line follows it (the pairing loop checks the key
                # itself, and pairs consecutive fences).
                in_fm = bool(KEY_LINE_RE.match(lines[i + 1] if i + 1 < n else ""))
        elif opener is not None:
            char, length, _open_line = opener
            cm = _FENCE_CLOSE_RES[char].match(line)
            if cm is not None and len(cm.group(1)) >= length:
                for j in pending:  # the fence closed: its `---` lines never split
                    if KEY_LINE_RE.match(lines[j + 1] if j + 1 < n else ""):
                        warnings.append((FENCED_FRONT_MATTER_WARNING, j + 1))
                opener = None
                pending = []
            elif is_fence_line:
                pending.append(i)
        elif is_fence_line:
            if KEY_LINE_RE.match(lines[i + 1] if i + 1 < n else ""):
                split_idx.append(i)  # opens a new item's front matter
                in_fm = True
            # else: a literal horizontal rule in the body -- not a split
        else:
            mo = _FENCE_OPEN_RE.match(line)
            if mo is not None and not (mo.group(1)[0] == "`" and "`" in mo.group(2)):
                opener = (mo.group(1)[0], len(mo.group(1)), i)
    # An unclosed opener protects nothing: the `---` lines under it split as
    # they always did (all pending lines sit after every recorded split).
    split_idx.extend(pending)
    if opener is not None:
        # The file ends inside an open fence. Name the opener; if the last
        # non-blank line looks like a closer carrying an info string, say
        # so (R11-F1: the closer typed as a mirror of the opener). An opener
        # that is itself the last line gets the base warning only.
        open_char, _length, open_line = opener
        t = n - 1
        while t > open_line and not lines[t].strip():
            t -= 1
        message = UNCLOSED_FENCE_WARNING
        if t > open_line and _FENCE_INFO_TAIL_RE.match(lines[t]) is not None:
            message += UNCLOSED_FENCE_CLOSER_CAUSE.format(
                text=lines[t].strip(), line=t + 1, fence=open_char * 3
            )
        warnings.append((message + ".", open_line + 1))
    return split_idx, warnings


FENCED_FRONT_MATTER_WARNING = (
    "front matter inside a fenced code block is treated as example text; no "
    "action is needed if this is an example; if a real item was meant here, "
    "check for an unclosed earlier code fence."
)
UNCLOSED_FENCE_WARNING = (
    "unclosed fenced code block: the rest of the file renders as code and any "
    "`---` under this line splits as an item; close the fence with a line of "
    "the same character, at least as long, with nothing after it"
)
UNCLOSED_FENCE_CLOSER_CAUSE = (
    "; the file ends with {text!r} (line {line}), which carries an info "
    "string after its {fence} run -- a closing fence carries no info string, "
    "so that line is the closing fence this file is missing"
)


def md_front_matter_blocks(
    lines: list[str],
) -> tuple[list[tuple[int, int, dict]], list[tuple[str, int]], dict[int, list[DuplicateKey]], list[tuple[str, int]]]:
    """Split Markdown lines into front-matter blocks: (open_i, close_i, parsed).

    The single splitter shared by parse_markdown_file (which builds items
    from the blocks) and revise's write guard (which counts them), so the two
    can never disagree about where an item's front matter is. A fence only
    opens a new item when the line right after it looks like a YAML key and a
    closing fence follows; otherwise it stays a literal horizontal rule in
    the previous item's body. A `---` inside an open fenced code block (see
    _split_and_fences) is literal text and is not a fence at all: a pasted
    front-matter example in a ```yaml fence stays body prose of the item
    that carries it, never a phantom item (R10-X1). Returns (blocks, errors,
    duplicates, fence_warnings) with errors as (message, line) pairs for the
    caller to report and duplicates keyed by the block's `open_i` -- each
    record's lines already shifted onto the file's own numbering, since a
    block is parsed as text of its own. An empty blocks list means no usable
    front matter at all (the conditions that abort parsing).

    fence_warnings -- (message, line) for the caller to *warn* (the lowest
    severity, not an error) -- makes suppression loud, never silent: a
    protected `---` with a key-shaped line after it is exactly the shape of
    an item, and suppression cannot tell a pasted example from an item
    swallowed by an unclosed fence (the two are structurally identical). So
    every suppressed candidate is announced: a deliberate example costs one
    warning, and an item hidden behind an unclosed fence can never vanish
    without a word (PR #331 review: no item that loads today may silently
    stop loading). The same channel carries R11-F1's warning for an opener
    left unclosed at the end of the file, at the opener's line.
    """
    blocks: list[tuple[int, int, dict]] = []
    errors: list[tuple[str, int]] = []
    duplicates: dict[int, list[DuplicateKey]] = {}
    fence_warnings: list[tuple[str, int]] = []
    fence_idx = [i for i, line in enumerate(lines) if FENCE_RE.match(line)]
    if len(fence_idx) < 2 or fence_idx[0] != 0:
        return [], [("no YAML front-matter (file must start with '---')", 1)], duplicates, fence_warnings

    fence_idx, fence_warnings = _split_and_fences(lines, fence_idx)

    close0 = fence_idx[1]
    head_text = "\n".join(lines[1:close0])
    try:
        parsed0, dups0 = _yaml_mapping(head_text)
    except yaml.YAMLError as exc:
        message, err_line = _yaml_error_report(exc, lines, offset=1)
        return [], [(f"invalid YAML front-matter: {message}", err_line)], duplicates, fence_warnings
    if parsed0 is None:
        return [], [("front-matter must be a mapping", 1)], duplicates, fence_warnings
    if dups0:
        duplicates[0] = _shift_duplicates(dups0, 1)
    blocks.append((0, close0, parsed0))

    # Every remaining fence is independently a candidate to open the next item,
    # paired with whichever fence comes right after it -- including a fence that
    # is already serving as the previous item's close, which is what lets one
    # `---` between two back-to-back items do double duty as both.
    for k in range(1, len(fence_idx) - 1):
        open_i = fence_idx[k]
        close_i = fence_idx[k + 1]
        next_line = lines[open_i + 1] if open_i + 1 < len(lines) else ""
        if not KEY_LINE_RE.match(next_line):
            continue
        try:
            parsed, dups = _yaml_mapping("\n".join(lines[open_i + 1 : close_i]))
        except yaml.YAMLError as exc:
            message, err_line = _yaml_error_report(exc, lines, offset=open_i + 1)
            errors.append((f"invalid YAML front-matter: {message}", err_line))
            continue
        if parsed is None:
            errors.append(("front-matter must be a mapping", open_i + 2))
            continue
        if dups:
            duplicates[open_i] = _shift_duplicates(dups, open_i + 1)
        blocks.append((open_i, close_i, parsed))
    return blocks, errors, duplicates, fence_warnings


def _warn_dead_defaults_status(
    project: Project,
    defaults: dict[str, Any],
    out: list[Item],
    rel: str,
    defaults_line: int | None,
) -> None:
    """A `defaults:` block that declares a `status` value no item in the
    file actually carries (candidate parts §6.3) is dead configuration --
    the status field's own strictness already reports a value outside the
    enum, so the remaining trap is a plausibly-typed value that nothing
    inherits because every item overrode it, or no item was written yet.

    Warning, not error: a shortlist mid-editing is a normal state, and the
    fix is a one-line content edit (set an item's status, or drop the
    'status:' key from defaults:). Everything here is content-derived --
    nothing about the file's name or location is read, so a rename, move,
    or reorganisation cannot change what fires (candidate parts §6.1).
    """
    value = defaults.get("status")
    if not isinstance(value, str):
        return
    if any(item.fields.get("status") == value for item in out):
        return
    project.warn(
        f"this file's defaults: declares 'status: {value}' but no item in it "
        f"has that status -- the defaults entry is dead configuration. Set an "
        f"item's status to {value!r}, or drop the 'status:' key from defaults:.",
        file=rel,
        line=defaults_line,
    )


def front_matter_defaults_block(blocks: list[tuple[int, int, dict]]) -> dict | None:
    """A Markdown file's file-wide `defaults:` mapping, or None when it has
    none -- the *first* front-matter block, and only when its one real key is
    `defaults:`. Line bookkeeping (`__line__`) is stripped, so this is the
    mapping items inherit, not the raw parse of it.

    The single reading of that block, shared by `parse_markdown_file` (which
    merges it under every item that follows) and by a caller that needs a
    Markdown file's defaults without building its items -- `serve.edit`
    planning an id for an item it is about to append, which must number it
    under the same prefix the loader will hand the item once it lands. A
    `defaults:` block anywhere but the first is a different thing entirely
    (an error, per `parse_markdown_file`), so returning None for one that is
    not first is the same answer the loader acts on.

    An empty `defaults:` is still a block: `{}` is a mapping, and the item
    still inherits (nothing). None means "no block here", never "an empty
    one" -- the distinction `parse_markdown_file` needs to know that block
    zero was consumed rather than parsed as an item.

    A recognized `split:` manifest block counts as block 0 for this rule
    (docs/design/file-splitting.md §1): a split chunk's `defaults:` block
    follows the manifest, so "first" means "first after any manifest".
    """
    if not blocks:
        return None
    index = 0
    if split_manifest_block(blocks[0][2]) is not None:
        index = 1
        if len(blocks) < 2:
            return None
    parsed = blocks[index][2]
    if not _only_key(parsed, "defaults"):
        return None
    raw = parsed.get("defaults")
    return _strip_lines(raw) if isinstance(raw, dict) else None


def parse_markdown_file(project: Project, path: str) -> list[Item]:
    """Read one or more `---`-fenced item documents from a single .md file.

    A file must open with `---`, YAML, `---` -- exactly today's single-item form,
    matched the same way so a plain file is unaffected byte-for-byte. After that,
    a further `---` only starts a new item if the line right after it looks like a
    YAML key, a closing `---` exists later, and the text between actually parses as
    a YAML mapping. Failing any of those, it is left alone as a literal horizontal
    rule inside the previous item's body -- which is what makes a today-style file
    with a `---` in its prose keep working unmigrated.

    If the first block's only key is `defaults:`, it is not an item -- its mapping
    is merged under every item that follows, the same way `defaults:` works in a
    list file. A `defaults:`-shaped block anywhere else in the file is an error,
    not a second application point (see the error message inline below).

    A block whose only key is `section:` (finding 6) is likewise not an item --
    it asserts a type for every item after it until the next section or end of
    file, the Markdown spelling of a YAML list file's `- section: <type>` entry.
    """
    rel = _relpath(project, path)
    # read_source, not open(): the in-memory overlay must be visible here too
    # -- a candidate edit to a Markdown file (or a file a creation would add)
    # is exactly what the overlay load is meant to show (loader.load_readonly).
    text = read_source(project, path)
    lines = text.split("\n")

    blocks, errors, duplicates, fence_warnings = md_front_matter_blocks(lines)
    for message, err_line in errors:
        project.error(message, file=rel, line=err_line)
    for message, warn_line in fence_warnings:
        project.warn(message, file=rel, line=warn_line)
    for open_i, records in duplicates.items():
        # Judged per block, because the block is what a repeat is a repeat
        # *of*: a `defaults:` or `section:` block is named for what it is
        # rather than as an item, and everything else names the id that block
        # kept. Reported before the items are built -- the values are already
        # resolved by now, which is the whole reason this is an error.
        parsed = next((b[2] for b in blocks if b[0] == open_i), {})
        if _only_key(parsed, "defaults"):
            _report_duplicate_keys(
                project, rel, records, _MARKDOWN_MERGE_REMEDY,
                context=" (in this file's defaults:, so every item here "
                        "inherited it)",
            )
        elif _only_key(parsed, "section"):
            _report_duplicate_keys(
                project, rel, records, _MARKDOWN_MERGE_REMEDY,
                context=" (in a section: block, not an item)",
            )
        else:
            _report_duplicate_keys(
                project, rel, records, _MARKDOWN_MERGE_REMEDY,
                item_id=_entry_item_id(parsed),
            )
    if not blocks:
        return []

    # A `split:` manifest block at the head of a chunk (§1) is consumed
    # here -- it is the tool's own record, never an item. It counts as
    # block 0 for the `defaults:`-must-be-first rule (see
    # `front_matter_defaults_block`), so a chunk's defaults block follows it.
    split_chunk = None
    split_logical = rel
    skip = 0
    if blocks:
        facts = split_manifest_block(blocks[0][2])
        if facts is not None:
            split_chunk = _register_split_manifest(project, rel, facts)
            skip = 1
            if split_chunk is not None:
                split_logical = posixpath.join(
                    posixpath.dirname(rel), split_chunk.file
                )
    raw_defaults = front_matter_defaults_block(blocks)
    if raw_defaults is None:
        # No defaults block, or one that is not the first: block zero is an
        # item. `defaults_line` reads the raw parse for the bookkeeping key
        # the stripped mapping above no longer carries.
        start = skip
        defaults_line = None
        defaults = {}
    else:
        start = skip + 1
        defaults_block = blocks[skip][2]
        defaults_line = defaults_block["defaults"].get("__line__")
        defaults = raw_defaults
    markers_on = project.split.markers_enabled(split_logical)
    default_type = defaults.get("type")

    item_blocks = blocks[start:]
    if not item_blocks:
        project.error("file has no items after 'defaults:'", file=rel, line=1)
        return []

    # `---\nsection: <type>\n---` (finding 6): a marker block, not an item --
    # the Markdown spelling of the same thing `- section: <type>` is in a
    # YAML list file. Asserts the type for every item after it until the next
    # section or end of file; see _resolve_section_marker/_apply_section for
    # why this is stricter than `defaults:` rather than a second spelling of
    # it, and parse_list_file for the identical logic there.
    section_type: str | None = None
    section_line: int | None = None

    out: list[Item] = []
    for index, (open_i, close_i, parsed) in enumerate(item_blocks):
        line = open_i + 2
        body_end = item_blocks[index + 1][0] if index + 1 < len(item_blocks) else len(lines)

        if _only_key(parsed, "defaults"):
            # Only blocks[0] is ever read as file-wide defaults (above). One
            # anywhere else used to be silently misparsed as a malformed item
            # -- reporting "unknown field 'defaults'" on whatever type was
            # already active, then leaving every item after it wrongly typed
            # too, with nothing louder than that one warning to notice by.
            # (A manifest block at the head is consumed above and never
            # reaches this loop, so `blocks[0]` here is the defaults-rule's
            # block 0 with the split manifest's "counts as block 0" rule
            # already applied -- start skips the manifest when there is one.)
            project.error(
                "'defaults:' only applies as the very first block in a file "
                "-- a later one here doesn't take effect. Use "
                "'section: <type>' to change what applies to the items that "
                "follow.",
                file=rel, line=line,
            )
            continue

        if _only_key(parsed, "section"):
            resolved = _resolve_section_marker(project, parsed, default_type, rel, line)
            if resolved is not None:
                section_type = resolved
                section_line = line
            continue

        if split_manifest_block(parsed) is not None:
            # Same posture as a mid-file `defaults:` above: only blocks[0]
            # is a manifest. A mid-chunk one is a hand-edited tool record.
            project.error(
                "a split: manifest block is only valid as the very first "
                "block of a chunk -- a later one here is not read; merge "
                "the split back and re-run 'refdes split' to repair it",
                file=rel, line=line,
            )
            continue

        if split_marker_block(parsed) and markers_on:
            # Manual split marker (§7.4): a break point, not an item --
            # honored only where split.files.<path>.markers is on, so a
            # prose `---` rule stays literal everywhere else.
            continue

        body = "\n".join(lines[close_i + 1 : body_end])
        body_line = close_i + 2
        own_keys = {k for k in parsed if k != "__line__"}
        inherited = frozenset(defaults) - own_keys
        merged: dict[str, Any] = dict(defaults)
        merged.update({k: v for k, v in parsed.items() if k != "__line__"})
        if not _apply_section(project, merged, section_type, section_line, rel, line):
            continue
        item = _build_item(
            project, merged, rel, line=line, body=body,
            inherited=inherited, defaults_line=defaults_line, body_line=body_line,
        )
        if item:
            if split_chunk is not None:
                item.logical_file = split_logical
                item.split_part = split_chunk.part
            out.append(item)
    _warn_dead_defaults_status(project, defaults, out, rel, defaults_line)
    return out


def parse_list_file(project: Project, path: str) -> list[Item]:
    rel = _relpath(project, path)
    text = read_source(project, path)
    # The list-file spelling of the chunk manifest (§1): a tool-comment
    # line, recognized on the raw text -- the structural loader is blind
    # to comments, which is exactly why the manifest is one.
    split_chunk = None
    split_logical = rel
    facts = split_manifest_comment(text)
    if facts is not None:
        split_chunk = _register_split_manifest(project, rel, facts)
        if split_chunk is not None:
            split_logical = posixpath.join(
                posixpath.dirname(rel), split_chunk.file
            )
    markers_on = project.split.markers_enabled(split_logical)
    try:
        raw, duplicates = _load_line_marked(text, _LineLoader) or ({}, [])
    except yaml.YAMLError as exc:
        exc_py = None
        try:
            _load_line_marked(text, _PurePythonLineLoader)
        except yaml.YAMLError as exc_py_inner:
            exc_py = exc_py_inner
        message, err_line = _yaml_error_report(
            exc_py if exc_py is not None else exc, text.split("\n"), offset=0
        )
        project.error(f"invalid YAML: {message}", file=rel, line=err_line)
        return []

    if not isinstance(raw, dict) or "items" not in raw:
        # A repeat in the file's own top-level mapping (`items:` twice, say)
        # is still a repeat: report it before bailing on the shape check, so
        # the diagnostic that explains the file is not the shape error.
        if duplicates:
            _report_duplicate_keys(project, rel, duplicates, _LIST_MERGE_REMEDY)
        project.error("list file must be a mapping with an 'items:' key", file=rel, line=1)
        return []

    raw_defaults = raw.get("defaults") or {}
    defaults_line = raw_defaults.get("__line__")
    defaults = _strip_lines(raw_defaults)
    default_type = defaults.get("type")

    out: list[Item] = []
    entries = raw.get("items") or []
    if not isinstance(entries, list):
        if duplicates:
            _report_duplicate_keys(project, rel, duplicates, _LIST_MERGE_REMEDY)
        project.error("'items:' must be a list", file=rel, line=1)
        return []

    if duplicates:
        # One call per mapping, not per record: the survivor of a repeated
        # `id:` is the mapping's LAST value, and _report_duplicate_keys can
        # only chain to it when it sees the mapping's records together (a
        # 3-way repeat arrives as two consecutive-pair records; reporting
        # them one at a time would chain REQ-001 to REQ-002 -- a value that
        # is itself dropped -- and leave a reference to REQ-001 unnamed).
        # Every record of a mapping resolves to the same entry, so the
        # entry identity is computed once from the group's first record.
        # Grouped by the mapping's structural identity, not its start line
        # alone: an inline-flow `defaults:` on the file's first line and the
        # document's own top-level mapping both start there, and merging
        # their records into one group would let either claim the other's
        # attribution.
        records_by_mapping: dict[tuple[int, bool, bool], list[DuplicateKey]] = {}
        for record in duplicates:
            key = (record.mapping_line, record.is_defaults, record.is_top)
            records_by_mapping.setdefault(key, []).append(record)
        for mapping_records in records_by_mapping.values():
            item_id, context = _duplicate_entry_id(entries, mapping_records[0])
            _report_duplicate_keys(
                project, rel, mapping_records, _LIST_MERGE_REMEDY,
                item_id=item_id, context=context,
            )

    # `- section: <type>` (finding 6): a marker entry, not an item -- asserts
    # the type for every entry after it until the next section or end of
    # list. Interleaving two types under one section is structurally
    # impossible rather than something to lint for after the fact, since an
    # item that names a conflicting type is simply an error (_apply_section).
    section_type: str | None = None
    section_line: int | None = None

    for entry in entries:
        if not isinstance(entry, dict):
            project.error(f"list entry must be a mapping, got {type(entry).__name__}",
                          file=rel, line=1)
            continue
        line = entry.get("__line__", 1)

        if _only_key(entry, "section"):
            resolved = _resolve_section_marker(project, entry, default_type, rel, line)
            if resolved is not None:
                section_type = resolved
                section_line = line
            continue

        if split_marker_block(entry) and markers_on:
            # `- split: true` (§7.4): the list-file spelling of the manual
            # split marker -- honored only where split.files.<path>.markers
            # is on, exactly as in a Markdown chunk.
            continue

        own_keys = {k for k in entry if k != "__line__"}
        inherited = frozenset(defaults) - own_keys
        merged: dict[str, Any] = dict(defaults)
        merged.update({k: v for k, v in entry.items() if k != "__line__"})
        if not _apply_section(project, merged, section_type, section_line, rel, line):
            continue
        item = _build_item(
            project, merged, rel, line=line,
            inherited=inherited, defaults_line=defaults_line,
        )
        if item:
            if split_chunk is not None:
                item.logical_file = split_logical
                item.split_part = split_chunk.part
            out.append(item)
    _warn_dead_defaults_status(project, defaults, out, rel, defaults_line)
    return out


def overlay_key(path: str) -> str:
    """The form a path takes as a `Project.source_overlay` key."""
    return os.path.normcase(os.path.abspath(path))


def read_source(project: Project, path: str) -> str:
    """One item source file's text: the in-memory overlay when it names this
    path, the file on disk otherwise (text mode, so CRLF reads as LF)."""
    overlaid = project.source_overlay.get(overlay_key(path))
    if overlaid is not None:
        # The same line-ending normalization text mode gives the disk read:
        # a CRLF candidate's overlay must parse exactly like the CRLF file
        # it would become on disk.
        return overlaid.replace("\r\n", "\n")
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _is_source_name(name: str) -> bool:
    return not name.startswith(".") and name.endswith((".md", ".yaml", ".yml"))


def source_files(project: Project) -> list[str]:
    items_dir = os.path.join(project.root, "items")
    found: list[str] = []
    if os.path.isdir(items_dir):
        for dirpath, dirnames, filenames in os.walk(items_dir):
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            for name in sorted(filenames):
                if name == "refdes-project.yaml":
                    # A marker inside the item tree is never legitimate, and
                    # the walk's .yaml filter hands it to the item loader --
                    # pre-0.9.1 that surfaced as the cryptic "list file must
                    # be a mapping" parse error. Name the cause (an init run
                    # in a subdirectory writes exactly this) and keep the
                    # build blocked: a tree the builder silently skips is a
                    # tree of items that quietly stop shipping.
                    project.error(
                        f"{os.path.join(dirpath, name)}: a {name} inside the item "
                        f"tree is not an item file (the project marker at the "
                        f"root is the project). A `refdes init` run in a "
                        f"subdirectory writes exactly this -- delete it."
                    )
                    continue
                if _is_source_name(name):
                    found.append(os.path.join(dirpath, name))
    if project.source_overlay:
        # An overlaid path that is not on disk yet is a file the candidate
        # would create; it joins the set exactly where a real one would.
        known = {overlay_key(p) for p in found}
        items_root = overlay_key(items_dir) + os.sep
        for key in project.source_overlay:
            if key in known or not key.startswith(items_root):
                continue
            rel_parts = key[len(items_root):].split(os.sep)
            if any(part.startswith(".") for part in rel_parts) or not _is_source_name(
                rel_parts[-1]
            ):
                continue
            found.append(os.path.join(items_dir, *rel_parts))
    return sorted(found)


def load_items(project: Project, require_ids: bool = True) -> None:
    """Parse every source file into project.items, reporting duplicate IDs.

    Items with no id yet go to project.pending so `refdes id` can allocate
    one -- unless the item declares a non-empty `follows:` (docs/design/
    threads.md §2): a chain entry that names its predecessor is, by
    definition, one that isn't waiting to become a real project member --
    it already is one, and gets a key from minting like any other item.
    `item.links.get("follows")` is read generically, not tied to any
    particular type: whatever this project's schema declares a `follows:`
    link on is what this rule applies to (nothing today ships one; a
    project's own schema, or a later standard version, can).
    """
    for path in source_files(project):
        if path.endswith(".md"):
            items = parse_markdown_file(project, path)
        else:
            items = parse_list_file(project, path)
        for item in items:
            if not item.id:
                if item.id_rejected:
                    # Already reported at parse time (an unquoted, possibly
                    # YAML-mangled number) -- must not enter project.pending,
                    # or `refdes id` would "fix" it by allocating a fresh,
                    # unrelated id and writing it in *alongside* the bad
                    # value instead of replacing it, corrupting the file the
                    # same way Part 0's original bug did.
                    continue
                if item.links.get("follows"):
                    project.add_item(item, item.key or provisional_handle(item))
                    continue
                project.pending.append(item)
                if require_ids:
                    if item.numeric_id_hint:
                        message = (
                            f"id: {item.numeric_id_hint} has no prefix yet -- "
                            f"run 'refdes id' to expand it into a full id"
                        )
                    else:
                        message = "item has no id — run 'refdes id' to allocate one"
                    project.error(message, file=item.source_file, line=item.source_line)
                continue
            existing_key = project.items_by_id.get(item.id)
            if existing_key is not None:
                existing = project.items[existing_key]
                project.error(
                    f"duplicate id {item.id!r} (also defined at "
                    f"{existing.source_file}:{existing.source_line})",
                    file=item.source_file, line=item.source_line, item_id=item.id,
                )
                continue
            handle = project.add_item(item, item.key or provisional_handle(item))
            project.items_by_id[item.id] = handle
