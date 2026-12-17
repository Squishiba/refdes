"""One validator for every nested block of the two config files.

The top-level settings were validated first: `schema._validate_settings`
rejects an unknown setting by name, with a did-you-mean, and `release_gate:`
extends the same shape one level down. Everything *below* that was read with a
bare `.get()`, so a typo in a nested key was not an error at all -- `site.titel`
quietly left the title at "Design Reference", `standard.preset:` quietly loaded
no preset -- and a wrong-typed block was worse than quiet: `imports: {up: ...}`
raised a raw `AttributeError` out of `load_project`, which `cli.main` only
catches for `SchemaError`, so the user got a traceback.

This module is where both answers live. `BlockChecker.keys` is the one
unknown-key message (block path, the key, the legal keys, a difflib
did-you-mean); `mapping`/`list_of`/`string`/`boolean`/`whole` are the one
wrong-type message, and they replace the coercions that made a wrong type
silently wrong -- a bare string iterated per character (`site.nav`,
`units.preferred`, `include:`), a float `id.width` truncated to an int, a
quoted `"no"` read as true.

Two entry points. `validate_settings` checks the blocks of
`refdes-project.yaml` and returns the resolved values, so `load_project` never
reads a block it has not validated. `validate_overlay` checks the three
namespaces of `refdes-schema.yaml` in the shape `standards.resolve_namespaces`
consumes them.

`check_duplicate_keys` is the third, and the earliest: a key the file spells
twice. YAML resolves that silently by keeping the last value, so a second
`site:` block replaces the first with nothing anywhere saying so -- the same
class of silent loss PR #130 made an error for item files, one diagnostic
family over. It reuses that change's detector (`parse._duplicate_keys`) and its
message rather than growing a second one.

Both check *project-authored* input only. The bundled standard and its presets
flow through the same parsing loop but are not checked here, so a bundle
shipped by a newer refdes can still carry a key an older parser ignores.
"""

from __future__ import annotations

import difflib
from typing import Any

from . import dates as dates_mod
from . import docs_url as docs_url_mod
from . import parse as parse_mod
from . import theme as theme_mod
from .model import (
    ON_CHANGE_LOG_OLD,
    ON_CHANGE_MODES,
    SEALING_MODES,
    SchemaError,
    on_change_log_renamed_message,
)
from .model import (
    SPLIT_TRIGGER_KEYS as _SPLIT_TRIGGER_LIMIT_KEYS,
)
from .parse import DuplicateKey

# What a field's `type:` may be. Derived from the one mapping of declared field
# types (schema_json._FIELD_TYPE_MAP, which `refdes new` and
# `refdes schema --json` both read) plus `enum`, which that map handles
# separately because it needs the field's own choices.
from .schema_json import _FIELD_TYPE_MAP

FIELD_TYPES = frozenset(_FIELD_TYPE_MAP) | {"enum"}
# The same set in *declared* order -- `_FIELD_TYPE_MAP`'s own order, then the
# `enum` that map handles separately. Membership tests use the frozenset above;
# this is what a message names the valid types in, because a human reading
# "one of the field types ..." should get the project's declared order, not an
# alphabetical one (#83's contract: name the values, in the order they are
# declared, never a Python repr).
FIELD_TYPE_ORDER = (*_FIELD_TYPE_MAP, "enum")

SITE_KEYS = frozenset(
    {"title", "out", "version", "pages", "nav", "assets", "theme", "tokens"}
)
ID_KEYS = frozenset({"width", "ledger"})
ON_CHANGE_KEYS = frozenset({"default"})
COVERAGE_KEYS = frozenset({"group_inherited"})
UNITS_KEYS = frozenset({"preferred", "aliases"})
STANDARD_KEYS = frozenset({"base", "version", "presets"})
BOARD_KEYS = frozenset({"label", "token", "path", "conforms_to", "includes"})
WORKSPACE_KEYS = frozenset({"label", "shared", "path"})
IMPORT_KEYS = frozenset({"name", "items", "version"})
TYPE_KEYS = frozenset(
    {
        "prefix",
        "label",
        "plural",
        "include",
        "extends",
        "fields",
        "links",
        "body",
        "preview",
        "append_only",
        "sealing",
        "satisfying_statuses",
        "verifying_statuses",
        "check_severity",
        "coverable",
        "coverable_statuses",
        "doc",
        "differs_from",
    }
)
FIELD_KEYS = frozenset(
    {
        "type",
        "on_change",
        "required",
        "required_when",
        "choices",
        "default",
        "doc",
        "differs_from",
    }
)
SPLIT_KEYS = frozenset({"by_default", "files"})
# The keys a `split:` triggers entry (per-type default or per-file
# override) takes: the four measured triggers from model.py's shared list
# plus `markers`, the per-file manual-marker opt-in (the bool has a real
# default, so it is not in the measured-keys tuple).
SPLIT_TRIGGER_KEYS = frozenset(_SPLIT_TRIGGER_LIMIT_KEYS) | {"markers"}
BODY_KEYS = frozenset({"on_change", "required"})

# A set is a fragment of the type's own spec and carries exactly these
# (docs/design/composition.md §1.7); every other key is a loud error.
_SET_ENTRY_KEYS = frozenset({"fields", "links", "body"})
LINK_TYPE_KEYS = frozenset({"inverse", "label", "trace", "doc", "differs_from"})
EQUATION_KEYS = frozenset({"params", "expr", "note"})

# The page each of the two multi-item blocks is documented in, named in its
# unknown-key error (finding 8). One page each, not one shared page: `boards:`
# is docs/multi-board.md, and `workspaces:` is its own page -- multi-board.md
# mentions workspaces twice but only ever as a link onward, and never names a
# key of the block. Two pointers, not one, because a doc pointer is only worth
# having if the page it names actually documents the block. Published URLs
# rather than repo-relative paths, because the wheel ships no .md files.
BOARDS_DOC = docs_url_mod.MULTI_BOARD_DOCS
WORKSPACES_DOC = docs_url_mod.WORKSPACES_DOCS


def _got(value: Any) -> str:
    """A value as it appears in a diagnostic, shortened when it is a whole mapping."""
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


# The one-line fix for a key a config file spells twice. The item-file twin of
# this remedy leads with a list entry that lost its `- ` marker, which is a
# shape only items have; here the shape is a block or a setting written twice,
# which is what a bad hand-merge or an appended copy leaves behind.
_CONFIG_DUPLICATE_REMEDY = (
    "Usually a hand-merge or a copied block left two spellings of one setting: "
    "keep the one you meant and delete the other."
)


def _duplicate_keys_error(records: list[DuplicateKey], source: str) -> SchemaError:
    """The configuration error for a key a config file spells twice.

    A `SchemaError`, so it stops the load the way every other config problem
    does -- `cli.main` prints `configuration error: <this>` and exits 2, before
    a single item is parsed and before anything is written. That is the whole
    point: in a config file a repeat is resolved by the time the loader reads
    the mapping, and the block it drops is a whole setting (`site:`, `standard:`,
    an `id:` block) rather than one field.

    The line of *each* occurrence is in the message even though no other config
    error carries a line. `parse._duplicate_key_message` is the item-file
    message verbatim -- same detector, same wording, same two line numbers --
    so the same document reads the same way whichever loader read it.

    Every repeat in the file is named in the one error (`keys()`'s rule: one
    read of an error, not one per `refdes check`), with the first one written
    out in full and the rest after it.
    """
    first, rest = records[0], records[1:]
    message = parse_mod._duplicate_key_message(first, _CONFIG_DUPLICATE_REMEDY)
    for record in rest:
        message += (
            " Also: duplicate key "
            f"{record.key!r} in one mapping{parse_mod._duplicate_where(record)}"
            f" -- YAML keeps the last, so "
            f"{parse_mod._duplicate_outcome(record)}."
        )
    return SchemaError(f"{source}: {message}")


def check_duplicate_keys(records: list[DuplicateKey], source: str) -> None:
    """Raise on a repeated mapping key in a hand-authored config file, or return.

    Called from the two places a config file is read, before anything reads the
    mapping it produced: a repeat means the value the loader went on to use is
    not the one the author wrote first, so every validation below it is judging
    a mapping the file does not contain.
    """
    if records:
        raise _duplicate_keys_error(records, source)


class BlockChecker:
    """The messages for one config file. `source` is the file named in each.

    `legacy_log_ok` is the standard-pin answer (model.accepts_old_on_change_log)
    for the pre-v3 `on_change: log` spelling: a project pinned to hardware@1
    or @2 still names the timeline mode `log`, and its own files say so in
    that standard's vocabulary; everywhere else the old spelling is a rename
    error. It is passed in, not computed here, because `standard:` lives in
    the settings file while this checker also reads the overlay, which cannot
    see it.
    """

    def __init__(self, source: str, legacy_log_ok: bool = False) -> None:
        self.source = source
        self.legacy_log_ok = legacy_log_ok

    def error(self, message: str) -> SchemaError:
        return SchemaError(f"{self.source}: {message}")

    def wrong(self, path: str, what: str, value: Any) -> SchemaError:
        return self.error(f"{path} must be {what}, got {_got(value)}")

    def keys(
        self, block: dict, known: frozenset, path: str, what: str, doc: str | None = None
    ) -> None:
        """Reject every key of `block` outside `known`, naming each one's block path.

        All of them at once: a block with two typos is one read of an error,
        not one per `refdes check`.

        `doc` names a page documenting the block, appended to the message when
        given (finding 8). It is opt-in per call site because only some of the
        blocks this one method serves have a page: the message already names
        every legal key, so the page is there for what those keys *mean*, and
        that is only worth pointing at where the page really is.
        """
        unknown = [key for key in block if key not in known]
        if not unknown:
            return
        first, rest = unknown[0], unknown[1:]
        message = (
            f"{path}.{first} is not valid -- {what} takes "
            f"{', '.join(sorted(known))}{self._hint(first, known)}"
        )
        if rest:
            message += " Also unknown: " + "; ".join(
                f"{path}.{key}{self._hint(key, known)}" for key in rest
            )
        if doc:
            # Its own sentence, with its own terminator: the clause before it
            # ends on a bare key name when there was no did-you-mean hint, and
            # already ends in `?` when there was -- without the guard the no-hint
            # case reads "... label, path, token See docs/multi-board.md."
            lead = "" if message.endswith(("?", ".")) else "."
            message += f"{lead} See {doc}."
        raise self.error(message)

    def _hint(self, key: Any, known: frozenset) -> str:
        # 0.6, not difflib's 0.5: at 0.5 `unit` is "close" to `note`, and a
        # wrong suggestion is worse than none -- every real typo this has to
        # catch (`titel`, `labl`, `requird`, `trac`, ...) scores 0.8 or above.
        close = difflib.get_close_matches(str(key), sorted(known), n=1, cutoff=0.6)
        return f". Did you mean {close[0]!r}?" if close else ""

    def mapping(self, value: Any, path: str, what: str) -> dict:
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise self.wrong(path, what, value)
        return value

    def list_of(self, value: Any, path: str, what: str) -> list:
        if value is None:
            return []
        if not isinstance(value, list):
            raise self.wrong(path, what, value)
        return list(value)

    def string_list(self, value: Any, path: str, what: str) -> list[str]:
        """A list of strings. A bare string here is the classic per-character
        bug (`nav: index` becoming i, n, d, e, x), so it is refused, not split."""
        items = self.list_of(value, path, what)
        for item in items:
            if not isinstance(item, str):
                raise self.error(
                    f"{path} must be {what}, got the non-string entry {_got(item)}"
                )
        return items

    def string(self, value: Any, path: str, default: str = "") -> str:
        if value is None:
            return default
        if not isinstance(value, str):
            raise self.wrong(path, "a string", value)
        return value

    def boolean(self, value: Any, path: str, default: bool = False) -> bool:
        """A quoted "no" is a string, and a string is truthy: `shared: "no"`
        meant yes. Only true and false are yes and no here."""
        if value is None:
            return default
        if not isinstance(value, bool):
            raise self.wrong(path, "true or false", value)
        return value

    def whole(self, value: Any, path: str, default: int) -> int:
        """`width: 4.5` truncated to 4 silently; `width: four` was a ValueError
        out of int(). Both are a configuration error now."""
        if value is None:
            return default
        if isinstance(value, bool) or not isinstance(value, int):
            raise self.wrong(path, "a whole number", value)
        return value

    def definition(self, value: Any, path: str) -> str:
        """A `doc:` definition (finding 38): prose, or nothing at all.

        Empty is refused rather than rendered -- `doc:` with no text behind it
        is the shape the completeness lint of chunk 2 has to catch, and a
        mapping or a list is a definition that will render as `{'en': 'x'}`.
        """
        if value is None:
            return ""
        if not isinstance(value, str) or not value.strip():
            raise self.wrong(path, "a non-empty string", value)
        return value

    def differs_from(self, value: Any, path: str) -> dict[str, str]:
        """A `differs_from:` block (vocabulary-review P20): a mapping of other
        term to the one sentence that tells them apart, or nothing at all.

        The same refusal of empty as `definition()`: a block that renders
        nothing is a block that says nothing. Whether a named term actually
        exists is not checked here -- that is a cross-reference into the
        *resolved* schema, which only `schema.load_project` has; it runs there
        next to `required_when` and link-target validation (whose load-error
        posture for a dangling reference in a definition this matches).
        """
        if value is None:
            return {}
        if not isinstance(value, dict) or not value:
            raise self.wrong(
                path,
                "a non-empty mapping of term to the sentence that "
                "distinguishes them",
                value,
            )
        for term, sentence in value.items():
            if not isinstance(term, str) or not term.strip():
                raise self.error(
                    f"{path} names the term {_got(term)}, which is not a "
                    "non-empty term name"
                )
            if not isinstance(sentence, str) or not sentence.strip():
                raise self.wrong(
                    f"{path}.{term}", "a non-empty sentence", sentence
                )
        return {str(k): str(v) for k, v in value.items()}

    def mode(self, value: Any, path: str, default: str) -> str:
        if value is None:
            return default
        if value == ON_CHANGE_LOG_OLD:
            # vocabulary review P9: `log` was renamed to `timeline`. A project
            # pinned below hardware@3 still carries the released spelling in
            # its own files and keeps loading with it (the value passes
            # through; `schema.load_project` is where the pinned standard's
            # vocabulary says which spelling is current); anywhere else it is
            # the rename error, naming the new spelling, the same posture
            # P2 chose for the old `history:` key.
            if self.legacy_log_ok:
                return str(value)
            raise self.error(on_change_log_renamed_message(path))
        if value not in ON_CHANGE_MODES:
            raise self.wrong(path, f"one of {', '.join(ON_CHANGE_MODES)}", value)
        return str(value)

    # ------------------------------------------------------- settings blocks

    def site(self, raw: dict) -> dict:
        block = self.mapping(raw.get("site"), "site", "a mapping of site settings")
        self.keys(block, SITE_KEYS, "site", "site:")
        theme = self.string(block.get("theme"), "site.theme", theme_mod.DEFAULT_THEME)
        try:
            theme_mod.validate_theme_name(theme)
            tokens = theme_mod.validate_token_overrides(block.get("tokens"))
        except SchemaError as exc:
            # The theme module's own messages, in this file's voice: same text,
            # with the config file named in front of it like every other
            # settings diagnostic.
            raise self.error(str(exc)) from None
        return {
            "theme": theme,
            "tokens": tokens,
            "title": self.string(block.get("title"), "site.title", "Design Reference")
            or "Design Reference",
            "out": self.string(block.get("out"), "site.out", "_site") or "_site",
            "version": self.string(block.get("version"), "site.version"),
            "pages": self.string(block.get("pages"), "site.pages", "pages") or "pages",
            "nav": self.string_list(block.get("nav"), "site.nav", "a list of page slugs"),
            "assets": self.string_list(
                block.get("assets"), "site.assets", "a list of asset directories"
            ),
        }

    def id(self, raw: dict) -> dict:
        block = self.mapping(raw.get("id"), "id", "a mapping of id settings")
        self.keys(block, ID_KEYS, "id", "id:")
        return {
            "width": self.whole(block.get("width"), "id.width", 3),
            "ledger": self.string(
                block.get("ledger"), "id.ledger", ".refdes/ids.yaml"
            )
            or ".refdes/ids.yaml",
        }

    def on_change(self, raw: dict) -> dict:
        block = self.mapping(
            raw.get("on_change"), "on_change", "a mapping of change-policy settings"
        )
        self.keys(block, ON_CHANGE_KEYS, "on_change", "on_change:")
        return {"default": self.mode(block.get("default"), "on_change.default", "invalidate")}

    def coverage(self, raw: dict) -> dict:
        block = self.mapping(raw.get("coverage"), "coverage", "a mapping of coverage settings")
        self.keys(block, COVERAGE_KEYS, "coverage", "coverage:")
        group = block.get("group_inherited", True)
        if not isinstance(group, bool):
            raise self.wrong("coverage.group_inherited", "true or false", group)
        return {"group_inherited": group}

    def units(self, raw: dict) -> dict:
        block = self.mapping(raw.get("units"), "units", "a mapping of unit settings")
        self.keys(block, UNITS_KEYS, "units", "units:")
        aliases = self.mapping(block.get("aliases"), "units.aliases", "a mapping of alias to unit")
        for alias, target in aliases.items():
            if not isinstance(target, str):
                raise self.error(
                    f"units.aliases must be a mapping of alias to unit, and "
                    f"{alias!r} maps to the non-string {_got(target)}"
                )
        return {
            "preferred": self.string_list(
                block.get("preferred"), "units.preferred", "a list of unit names"
            ),
            "aliases": dict(aliases),
        }

    def standard(self, raw: dict) -> None:
        """Only the keys of a mapping form: `none`, and a value that is neither
        a mapping nor the escape hatch, are `standards.resolve_namespaces`'s to
        report -- it has the message about what `standard:` may be."""
        block = raw.get("standard")
        if isinstance(block, dict):
            self.keys(block, STANDARD_KEYS, "standard", "standard:")

    def boards(self, raw: dict) -> dict[str, dict]:
        block = self.mapping(raw.get("boards"), "boards", "a mapping of board name to board settings")
        boards: dict[str, dict] = {}
        for name, entry in block.items():
            path = f"boards.{name}"
            spec = self.mapping(entry, path, "a mapping of board settings")
            self.keys(spec, BOARD_KEYS, path, "a boards: entry", doc=BOARDS_DOC)
            boards[name] = {
                "label": self.string(spec.get("label"), f"{path}.label", str(name))
                or str(name),
                "token": self.string(spec.get("token"), f"{path}.token"),
                "path": self.string(spec.get("path"), f"{path}.path"),
                "conforms_to": self._conforms_to(spec.get("conforms_to"), name),
                "includes": self._includes(spec.get("includes"), name),
            }
        return boards

    def _conforms_to(self, value: Any, bname: str) -> list[str]:
        """A board's `conforms_to:` as a list of group ids.

        A bare string here would otherwise be iterated character by character,
        so `conforms_to: GRP-001` produced one "does not exist" error per letter
        -- a screenful of them to explain a missing pair of brackets.
        """
        path = f"boards.{bname} conforms_to"
        if value is None:
            return []
        if not isinstance(value, list):
            raise self.error(
                f"{path} must be a list of group ids, got {_got(value)} -- "
                "write conforms_to: [GRP-001]"
            )
        return self.string_list(value, path, "a list of group ids")

    def _includes(self, value: Any, bname: str) -> list[str]:
        """A board's `includes:` as a list of group ids -- validated exactly like
        `conforms_to:` (finding 33): a bare string is a configuration error, not
        a per-character list of one-letter groups."""
        path = f"boards.{bname} includes"
        if value is None:
            return []
        if not isinstance(value, list):
            raise self.error(
                f"{path} must be a list of group ids, got {_got(value)} -- "
                "write includes: [GRP-001]"
            )
        return self.string_list(value, path, "a list of group ids")

    def workspaces(self, raw: dict) -> dict[str, dict]:
        block = self.mapping(
            raw.get("workspaces"), "workspaces", "a mapping of workspace name to workspace settings"
        )
        workspaces: dict[str, dict] = {}
        for name, entry in block.items():
            path = f"workspaces.{name}"
            spec = self.mapping(entry, path, "a mapping of workspace settings")
            self.keys(
                spec, WORKSPACE_KEYS, path, "a workspaces: entry", doc=WORKSPACES_DOC
            )
            workspaces[name] = {
                "label": self.string(spec.get("label"), f"{path}.label", str(name))
                or str(name),
                "shared": self.boolean(spec.get("shared"), f"{path}.shared"),
                "path": self.string(spec.get("path"), f"{path}.path"),
            }
        return workspaces

    def split(self, raw: dict) -> dict:
        """The `split:` block of docs/design/file-splitting.md §2.

        Returns the two mappings in model.SplitSettings's shape: per-type
        defaults and per-file overrides, each entry a resolved triggers dict
        (absent keys stay absent -- "no limit" is the absence of the key,
        not zero). Enforcement is permanently report + command (§7.2), so
        there is nothing here beyond shape.
        """
        block = self.mapping(
            raw.get("split"), "split", "a mapping of splitting settings"
        )
        self.keys(block, SPLIT_KEYS, "split", "split:")
        by_default_block = self.mapping(
            block.get("by_default"),
            "split.by_default",
            "a mapping of item type to split triggers",
        )
        by_default = {
            str(tname): self._split_triggers(entry, f"split.by_default.{tname}")
            for tname, entry in by_default_block.items()
        }
        files_block = self.mapping(
            block.get("files"),
            "split.files",
            "a mapping of logical file path to split triggers",
        )
        files = {
            str(fpath): self._split_triggers(entry, f"split.files.{fpath}")
            for fpath, entry in files_block.items()
        }
        return {"by_default": by_default, "files": files}

    def _split_triggers(self, entry: Any, path: str) -> dict:
        spec = self.mapping(entry, path, "a mapping of split triggers")
        self.keys(spec, SPLIT_TRIGGER_KEYS, path, "a split triggers entry")
        triggers: dict[str, Any] = {}
        for key in ("max_entries", "max_lines", "number_range"):
            value = spec.get(key)
            if value is None:
                continue
            whole = self.whole(value, f"{path}.{key}", 1)
            if whole < 1:
                raise self.error(
                    f"{path}.{key} must be at least 1, got {whole} -- no "
                    "chunk can satisfy a limit of zero entries"
                )
            triggers[key] = whole
        if spec.get("date_span") is not None:
            span = self.string(spec.get("date_span"), f"{path}.date_span")
            if dates_mod.parse_span(span) is None:
                raise self.error(
                    f"{path}.date_span must be a span like 30d, 8w, 3mo, 1y, "
                    f"got {_got(span)}"
                )
            triggers["date_span"] = span
        triggers["markers"] = self.boolean(spec.get("markers"), f"{path}.markers")
        return triggers

    def imports(self, raw: dict) -> list[dict]:
        entries = self.list_of(raw.get("imports"), "imports", "a list of entries")
        specs: list[dict] = []
        for index, entry in enumerate(entries):
            path = f"imports[{index}]"
            spec = self.mapping(entry, path, "a mapping with 'name' and 'items'")
            self.keys(spec, IMPORT_KEYS, path, "an imports: entry")
            if not spec.get("name") or not spec.get("items"):
                raise self.error(f"{path} needs 'name' and 'items'")
            specs.append(
                {
                    "name": self.string(spec.get("name"), f"{path}.name"),
                    "items": self.string(spec.get("items"), f"{path}.items"),
                    "version": (
                        self.string(spec.get("version"), f"{path}.version")
                        if spec.get("version") is not None
                        else None
                    ),
                }
            )
        return specs

    # -------------------------------------------------------- overlay blocks

    def field_spec(self, spec: Any, path: str) -> dict | None:
        """One field definition, as it appears under a type's `fields:` or a
        set's own mapping. None is a deletion of an inherited field."""
        if spec is None:
            return None
        block = self.mapping(spec, path, "a mapping of settings")
        self.keys(block, FIELD_KEYS, path, "a field spec")
        declared = block.get("type", "text")
        if declared not in FIELD_TYPES:
            raise self.wrong(
                f"{path}.type",
                f"one of the field types {', '.join(FIELD_TYPE_ORDER)}",
                declared,
            )
        if "choices" in block:
            self.string_list(block.get("choices"), f"{path}.choices", "a list of choices")
        if "required" in block:
            self.boolean(block.get("required"), f"{path}.required")
        if "doc" in block:
            self.definition(block.get("doc"), f"{path}.doc")
        if "differs_from" in block:
            self.differs_from(block.get("differs_from"), f"{path}.differs_from")
        return block

    def field_map(self, value: Any, path: str) -> dict:
        fields = self.mapping(value, path, "a mapping of field name to field spec")
        for fname, fspec in fields.items():
            self.field_spec(fspec, f"{path}.{fname}")
        return fields

    def sets(self, raw: dict) -> None:
        block = self.mapping(
            raw.get("sets"), "sets", "a mapping of set name to its contents"
        )
        for name, entry in block.items():  # the set names themselves are the project's own
            path = f"sets.{name}"
            if entry is None:
                continue
            spec = self.mapping(
                entry, path, "a mapping of set contents: fields, links and body"
            )
            # A set is a type-spec fragment carrying exactly three keys
            # (docs/design/composition.md §1). Anything else -- include,
            # coverable, prefix, or a bare field name from the pre-rename
            # direct form -- is named, not passed through.
            for key in spec:
                if key not in _SET_ENTRY_KEYS:
                    raise self.error(
                        f"{path} may not declare {key!r}: a set carries fields, "
                        "links and body only"
                    )
            if "fields" in spec:
                self.field_map(spec["fields"] or {}, f"{path}.fields")
            if "links" in spec:
                links = self.mapping(
                    spec["links"], f"{path}.links", "a mapping of link name to allowed target types"
                )
                for lname, targets in links.items():
                    self.string_list(
                        targets, f"{path}.links.{lname}", "a list of target type names"
                    )
            if "body" in spec:
                body = self.mapping(spec["body"], f"{path}.body", "a mapping of body settings")
                self.keys(body, BODY_KEYS, f"{path}.body", "a body: block")
                if "on_change" in body:
                    self.mode(body.get("on_change"), f"{path}.body.on_change", "invalidate")

    def link_types(self, raw: dict) -> None:
        block = self.mapping(
            raw.get("link_types"), "link_types", "a mapping of link type name to its settings"
        )
        for name, entry in block.items():
            path = f"link_types.{name}"
            if entry is None:
                continue
            spec = self.mapping(entry, path, "a mapping of link type settings")
            self.keys(spec, LINK_TYPE_KEYS, path, "a link_types: entry")
            self.string(spec.get("inverse"), f"{path}.inverse")
            self.string(spec.get("label"), f"{path}.label")
            self.boolean(spec.get("trace"), f"{path}.trace", True)
            self.definition(spec.get("doc"), f"{path}.doc")
            self.differs_from(spec.get("differs_from"), f"{path}.differs_from")

    def types(self, raw: dict) -> None:
        block = self.mapping(raw.get("types"), "types", "a mapping of type name to its settings")
        for name, entry in block.items():
            # `types.<name>: null` removes an inherited type, so None is legal here.
            if entry is None:
                continue
            self.type_entry(entry, f"types.{name}")

    def type_entry(self, entry: Any, path: str) -> None:
        spec = self.mapping(entry, path, "a mapping of type settings")
        self.keys(spec, TYPE_KEYS, path, "a types: entry")
        self.string(spec.get("prefix"), f"{path}.prefix")
        if "extends" in spec:
            self.string(spec.get("extends"), f"{path}.extends")
        self.string(spec.get("label"), f"{path}.label")
        self.string(spec.get("plural"), f"{path}.plural")
        self.definition(spec.get("doc"), f"{path}.doc")
        self.differs_from(spec.get("differs_from"), f"{path}.differs_from")
        if "include" in spec:
            self.string_list(spec.get("include"), f"{path}.include", "a list of set names")
        self.field_map(spec.get("fields") or {}, f"{path}.fields")
        links = self.mapping(spec.get("links"), f"{path}.links", "a mapping of link name to allowed target types")
        for lname, targets in links.items():
            self.string_list(targets, f"{path}.links.{lname}", "a list of target type names")
        body = self.mapping(spec.get("body"), f"{path}.body", "a mapping of body settings")
        self.keys(body, BODY_KEYS, f"{path}.body", "a body: block")
        if "on_change" in body:
            self.mode(body.get("on_change"), f"{path}.body.on_change", "invalidate")
        self.boolean(spec.get("append_only"), f"{path}.append_only")
        if spec.get("sealing") is not None and spec.get("sealing") not in SEALING_MODES:
            raise self.wrong(f"{path}.sealing", f"one of {', '.join(SEALING_MODES)}", spec.get("sealing"))
        if spec.get("coverable") is not None:
            self.boolean(spec.get("coverable"), f"{path}.coverable")
        self.string_list(spec.get("preview"), f"{path}.preview", "a list of field names")
        for key in ("satisfying_statuses", "verifying_statuses", "coverable_statuses"):
            if spec.get(key) is not None:
                self.string_list(spec.get(key), f"{path}.{key}", "a list of status values")


def validate_settings(
    raw: dict[str, Any], source: str, *, legacy_log_ok: bool = False
) -> dict[str, Any]:
    """Validate every nested block of the project settings file.

    Returns the resolved values -- defaults filled, types checked -- so
    `load_project` builds its objects from these and never re-reads a block
    unvalidated. `standard:` is checked for keys only and resolved by
    `standards.resolve_namespaces`, which owns what it may be. `legacy_log_ok`
    (see `BlockChecker`) is the caller's standard-pin answer for the
    pre-v3 `on_change: log` spelling.
    """
    check = BlockChecker(source, legacy_log_ok=legacy_log_ok)
    check.standard(raw)
    return {
        "site": check.site(raw),
        "id": check.id(raw),
        "on_change": check.on_change(raw),
        "coverage": check.coverage(raw),
        "units": check.units(raw),
        "boards": check.boards(raw),
        "workspaces": check.workspaces(raw),
        "imports": check.imports(raw),
        "split": check.split(raw),
    }


def validate_overlay(
    raw: dict[str, Any], source: str, *, legacy_log_ok: bool = False
) -> None:
    """Validate the project's own `types:`/`link_types:`/`sets:`.

    Structure only: the merged result still goes through `load_project`'s
    parsing loop, which owns the cross-checks (an unknown link name, a
    `required_when:` pointing at a field that is not there). `legacy_log_ok`
    is `validate_settings`'s answer for the pre-v3 `on_change: log` spelling,
    passed through by `load_project`, which is the only place that can see
    both files at once.
    """
    check = BlockChecker(source, legacy_log_ok=legacy_log_ok)
    check.sets(raw)
    check.link_types(raw)
    check.types(raw)
