"""Load a project's two config files into a Project.

`refdes-project.yaml` is the project marker and holds every project setting;
`refdes-schema.yaml` is the optional overlay holding only the project's own
`types:`/`link_types:`/`sets:`. `refdes.yaml` is retired -- a project
carrying one gets an error naming both replacements, never a silent ignore.
"""

from __future__ import annotations

import difflib
import os
import posixpath
from typing import Any

from . import calc, dates, standards, theme as theme_mod
from . import configcheck
from .configcheck import EQUATION_KEYS, BlockChecker, validate_overlay, validate_settings
from .model import (
    BASELINE_IDENTITIES,
    DIAGNOSTIC_LEVELS,
    ERROR,
    ITEM_LAYOUTS,
    NON_SCALAR_FIELD_TYPES,
    ON_CHANGE_LOG_OLD,
    ON_CHANGE_MODES,
    RELEASE_GATE_DEFAULTS,
    SplitSettings,
    SplitTriggers,
    accepts_old_on_change_log,
    on_change_log_renamed_message,
    SEALING_BUILD,
    SEALING_HISTORY,
    SEALING_MODES,
    WARNING,
    BoardSpec,
    FieldSpec,
    ImportSpec,
    ItemType,
    LinkType,
    Project,
    SchemaError,
    WorkspaceSpec,
)
from .parse import OVERRIDABLE, RESERVED, yaml_safe_load_checked

# The project marker: every project setting lives here, and finding this file
# is what makes a directory a refdes project.
PROJECT_SETTINGS_NAME = "refdes-project.yaml"

# The project's own schema overlay -- `types:`, `link_types:`, `sets:`
# only. Optional: most projects take their whole vocabulary from the bundled
# standard and never need one.
SCHEMA_NAME = "refdes-schema.yaml"

# Retired. A project still carrying it gets LEGACY_CONFIG_ERROR, never a
# silent ignore: a setting left behind in it would stop applying quietly.
LEGACY_CONFIG_NAME = "refdes.yaml"

# Back-compatible alias: CONFIG_NAME now names the marker.
CONFIG_NAME = PROJECT_SETTINGS_NAME

# The three namespaces the overlay file owns.
SCHEMA_KEYS = frozenset({"types", "link_types", "sets"})

# The setting keys that moved here from the retired refdes.yaml.
_PROJECT_SETTING_KEYS = {
    "site",
    "id",
    "boards",
    "workspaces",
    "units",
    "date_format",
    "on_change",
    "coverage",
    "standard",
    "equations",
    "imports",
}

_KNOWN_SETTINGS = {
    "sigfigs",
    "item_layout",
    "baseline_identity",
    "require_rejection_rationale",
    "publish_datasheets",
    "lint_own_tags",
    "release_gate",
    "cross_workspace_severity",
    # docs/design/file-splitting.md §2: the split triggers. Enforcement is
    # report + command forever (§7.2) -- this block configures the warning
    # and `refdes split`, and gates nothing.
    "split",
} | _PROJECT_SETTING_KEYS

LEGACY_CONFIG_ERROR = (
    f"{LEGACY_CONFIG_NAME} is retired. Split it into the two files it became: "
    f"move every project setting (site:, id:, boards:, workspaces:, units:, "
    f"on_change:, standard:, equations:, imports:, and the process settings like "
    f"sigfigs: and release_gate:) into {PROJECT_SETTINGS_NAME}, which is now the "
    f"project marker, and move any schema overlay (types:, link_types:, "
    f"sets:) into {SCHEMA_NAME}, which is optional -- omit it entirely if "
    f"the project declares no types of its own. Then delete {LEGACY_CONFIG_NAME}: "
    f"nothing is read from it any more, so a key left behind there is a setting "
    f"that silently stops applying."
)


def _legacy_config_error() -> SchemaError:
    return SchemaError(LEGACY_CONFIG_ERROR)


def _settings_error(message: str) -> SchemaError:
    return SchemaError(f"{PROJECT_SETTINGS_NAME}: {message}")


def _confined_asset_dirs(assets: list[str], root: str) -> list[str]:
    """`site.assets:` directories, confined to the project root (IMAGE-ASSET-006).

    This is the configuration half of a two-layer rule: every asset reader
    walks `Project.asset_dirs` -- the build's bulk copy
    (`collect_static_assets`) and bare-name image search, the serve poller's
    revision hashes (`serve.state.asset_files`), the upload search-path
    check -- so refusing an escaping entry here is what stops a project from
    *declaring* the outside, while `build.walk_site_assets` re-checks each
    walked file's real path, which is what catches a symlink retargeted in
    the tree after the load. The rule here is `citations.classify`'s (src/
    refdes/citations.py): a declared directory is slash-separated,
    project-relative, free of traversal, and lands inside the root *by real
    path*, which is what a symlink actually names at load time. A
    not-yet-created directory passes -- its absence is the build's own
    `not a directory` warning -- and a symlink that lands inside the root
    is an interior detail, not an escape. The root itself is refused in
    either spelling (`.`, or a symlink resolving to it): it would walk the
    output directory back into the assets. Entries come back canonicalized,
    so `./a` and `a/../b` reach the readers as `a` and `b`.
    """
    confined: list[str] = []
    root_real = os.path.realpath(root)
    for rel_dir in assets:
        if "\\" in rel_dir:
            raise _settings_error(
                f"site.assets entry {rel_dir!r} contains a backslash; asset "
                "directories are project-relative and slash-separated"
            )
        if rel_dir.startswith("/"):
            raise _settings_error(
                f"site.assets entry {rel_dir!r} is absolute; asset directories "
                "must be relative to the project root"
            )
        canon = posixpath.normpath(rel_dir)
        if canon == ".":
            raise _settings_error(
                f"site.assets entry {rel_dir!r} is the project root itself; "
                "declare a directory under it"
            )
        if canon == ".." or canon.startswith("../"):
            raise _settings_error(
                f"site.assets entry {rel_dir!r} escapes the project root; "
                "declare a directory under it"
            )
        resolved = os.path.realpath(os.path.join(root, canon))
        if resolved == root_real:
            raise _settings_error(
                f"site.assets entry {rel_dir!r} resolves to the project root "
                "itself (via a symlink?); declare a directory under it"
            )
        if not resolved.startswith(root_real + os.sep):
            raise _settings_error(
                f"site.assets entry {rel_dir!r} resolves outside the project "
                "root (via a symlink?)"
            )
        confined.append(canon)
    return confined


def _standard_pin(raw: dict[str, Any]) -> tuple[str, int | None]:
    """The project's pinned standard base and version, without resolving it.

    `load_project` needs the pin before it has a resolved standard, because
    one setting's legal values depend on it (the pre-v3 `on_change: log`
    spelling). Anything malformed about `standard:` is still
    `standards.resolve_namespaces`'s to report -- this reads only what is already
    plain: a known base and a plain integer version.
    """
    standard_cfg = raw.get("standard")
    if isinstance(standard_cfg, dict) and standard_cfg.get("base") in standards.known_bases():
        version = standard_cfg.get("version")
        if isinstance(version, int) and not isinstance(version, bool):
            return str(standard_cfg["base"]), version
    return "", None


def _on_change_log_renamed(where: str) -> SchemaError:
    """The load error for the pre-v3 `log` spelling of the timeline mode."""
    return SchemaError(on_change_log_renamed_message(where))


# The front-matter keys the engine itself reads: the strictly reserved ones
# and the ones a *declared field* can take over (#184: `on_change:` is a
# per-item change-policy override, and `prefix:`/`board:`/`workspace:` carry
# per-item hints). A link verb may not be named like any of them: front
# matter spells that key for the engine, never for the link, so the verb
# could never be written on an item. The whole class is one check, not a
# per-key list -- parse.py owns the two sets, and this guard reads them
# instead of restating them, so a future reserved key is guarded the day it
# is added.
def _reject_reserved_link_verb(name: Any, where: str) -> None:
    if str(name) in RESERVED or str(name) in OVERRIDABLE:
        raise SchemaError(
            f"{where}: the link verb {str(name)!r} collides with the engine's "
            f"reserved front-matter key {str(name)!r} -- items spell "
            f"{str(name)}: for the engine's own reading, so this verb could "
            "never be written on an item; rename the verb"
        )


def _validate_settings(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate a project settings mapping and resolve every default.

    A setting left at its default behaves exactly as pre-config behaviour did --
    except `publish_datasheets`, whose default is a deliberate change (see
    `Project.publish_datasheets`'s docstring).
    """
    for key in raw:
        if key in SCHEMA_KEYS:
            raise _settings_error(
                f"{key} does not belong here -- the project's own schema overlay "
                f"lives in {SCHEMA_NAME}, which holds types:, link_types: and "
                f"sets: and nothing else"
            )
        if key == "history":
            raise _settings_error(
                "history: was renamed to on_change: -- it set the default "
                "on_change mode, not the history store; rename it in "
                f"{PROJECT_SETTINGS_NAME}"
            )
        if key not in _KNOWN_SETTINGS:
            import difflib

            close = difflib.get_close_matches(str(key), sorted(_KNOWN_SETTINGS), n=1, cutoff=0.5)
            hint = f" Did you mean {close[0]!r}?" if close else ""
            raise _settings_error(f"unknown setting {key!r}.{hint}")

    date_format = raw.get("date_format", dates.DEFAULT_DATE_FORMAT)
    try:
        dates.validate_format(date_format)
    except (TypeError, ValueError) as exc:
        raise _settings_error(f"date_format {exc}, got {date_format!r}") from exc

    sigfigs = raw.get("sigfigs", 4)
    if isinstance(sigfigs, bool) or not isinstance(sigfigs, int) or not (1 <= sigfigs <= 15):
        raise _settings_error(
            f"sigfigs must be an integer between 1 and 15, got {sigfigs!r}"
        )

    item_layout = raw.get("item_layout", "flat")
    if item_layout not in ITEM_LAYOUTS:
        raise _settings_error(
            f"item_layout must be one of {', '.join(ITEM_LAYOUTS)}, "
            f"got {item_layout!r}"
        )

    baseline_identity = raw.get("baseline_identity", "os_user")
    if baseline_identity not in BASELINE_IDENTITIES:
        raise _settings_error(
            f"baseline_identity must be one of "
            f"{', '.join(BASELINE_IDENTITIES)}, got {baseline_identity!r}"
        )

    require_rejection_rationale = raw.get("require_rejection_rationale", True)
    if not isinstance(require_rejection_rationale, bool):
        raise _settings_error(
            f"require_rejection_rationale must be true or false, got "
            f"{require_rejection_rationale!r}"
        )

    publish_datasheets = raw.get("publish_datasheets", False)
    if not isinstance(publish_datasheets, bool):
        raise _settings_error(
            f"publish_datasheets must be true or false, got {publish_datasheets!r}"
        )

    lint_own_tags = raw.get("lint_own_tags", False)
    if not isinstance(lint_own_tags, bool):
        raise _settings_error(
            f"lint_own_tags must be true or false, got {lint_own_tags!r}"
        )

    cross_workspace_severity = raw.get("cross_workspace_severity", WARNING)
    if cross_workspace_severity not in DIAGNOSTIC_LEVELS:
        raise _settings_error(
            f"cross_workspace_severity must be one of "
            f"{', '.join(DIAGNOSTIC_LEVELS)}, got {cross_workspace_severity!r}"
        )

    release_gate = {name: dict(rule) for name, rule in RELEASE_GATE_DEFAULTS.items()}
    overlay = raw.get("release_gate") or {}
    if not isinstance(overlay, dict):
        raise _settings_error(
            "release_gate must be a mapping of rule name to {release, revision}"
        )
    for rule_name, rule_cfg in overlay.items():
        if rule_name not in RELEASE_GATE_DEFAULTS:
            import difflib

            # The vendor: -> keep_copy: rename (vocabulary-review.md S1) renamed
            # this rule too; name the rename instead of leaning on a fuzzy
            # did-you-mean that may not fire across the word swap.
            _renamed = {"missing_vendored_copies": "missing_kept_copies"}
            if str(rule_name) in _renamed:
                raise _settings_error(
                    f"release_gate.{rule_name} was renamed to "
                    f"{_renamed[str(rule_name)]!r} when the citation field "
                    f"vendor: became keep_copy: -- rename it in "
                    f"{PROJECT_SETTINGS_NAME}"
                )

            close = difflib.get_close_matches(
                str(rule_name), sorted(RELEASE_GATE_DEFAULTS), n=1, cutoff=0.5
            )
            hint = f" Did you mean {close[0]!r}?" if close else ""
            raise _settings_error(
                f"release_gate.{rule_name} is not a known rule "
                f"(one of {', '.join(RELEASE_GATE_DEFAULTS)}).{hint}"
            )
        rule_cfg = rule_cfg or {}
        if not isinstance(rule_cfg, dict):
            raise _settings_error(
                f"release_gate.{rule_name} must be a mapping with 'release' "
                f"and/or 'revision' keys, got {rule_cfg!r}"
            )
        for key, value in rule_cfg.items():
            if key not in ("release", "revision"):
                raise _settings_error(
                    f"release_gate.{rule_name}.{key} is not valid -- only "
                    f"'release' and 'revision' are recognized"
                )
            if not isinstance(value, bool):
                raise _settings_error(
                    f"release_gate.{rule_name}.{key} must be true or false, "
                    f"got {value!r}"
                )
            release_gate[rule_name][key] = value

    return {
        "date_format": date_format,
        "sigfigs": sigfigs,
        "item_layout": item_layout,
        "baseline_identity": baseline_identity,
        "require_rejection_rationale": require_rejection_rationale,
        "publish_datasheets": publish_datasheets,
        "lint_own_tags": lint_own_tags,
        "release_gate": release_gate,
        "cross_workspace_severity": cross_workspace_severity,
    }


def _load_schema_overlay(root: str) -> dict[str, Any]:
    """Load the project's own `refdes-schema.yaml`, or {} when it has none.

    Optional by design: a project taking its whole vocabulary from the bundled
    standard declares nothing here and the file simply does not exist. It owns
    exactly three keys -- anything else in it is a setting that belongs in
    `refdes-project.yaml`, and saying so is what keeps a half-migrated project
    from losing a setting in silence.
    """
    path = os.path.join(root, SCHEMA_NAME)
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        loaded, duplicates = yaml_safe_load_checked(fh)
    raw = loaded or {}
    # Before the key check below, and before anything reads the mapping: a
    # second `types:` block replaces the first, and the error the author would
    # get for a *missing* type is a long way from the two lines that caused it.
    configcheck.check_duplicate_keys(duplicates, SCHEMA_NAME)
    if not isinstance(raw, dict):
        raise SchemaError(f"{SCHEMA_NAME}: must be a mapping of schema key to value")
    for key in raw:
        if key in SCHEMA_KEYS:
            continue
        if key == "field_sets":
            raise SchemaError(
                f"{SCHEMA_NAME}: field_sets: was renamed to sets: -- the key "
                "changed when sets widened beyond fields (docs/design/"
                "composition.md); rename it in place, the entries themselves "
                "are unchanged"
            )
        what = "a project setting" if key in _KNOWN_SETTINGS else "not a schema key"
        raise SchemaError(
            f"{SCHEMA_NAME}: {key!r} is {what} -- this file holds only types:, "
            f"link_types: and sets:; every setting lives in "
            f"{PROJECT_SETTINGS_NAME}"
        )
    return raw


def _load_equations(raw: dict[str, Any]) -> dict[str, calc.Equation]:
    """Load and validate the project's `equations:` block.

    A project-wide vocabulary of named expressions callable from any calc block
    (docs/math.md), sitting alongside `units:` because it plays the same role:
    project-wide vocabulary that fixes how an expression is read.

    Structure is checked here because that is where a bad definition has a file and
    a name to report against; the two semantic rules (no built-in shadowing, no
    cycles) are `calc.validate_equations`'s, and run again inside
    `calc.set_equations` so nothing can install a registry that skipped them.
    """
    check = BlockChecker(PROJECT_SETTINGS_NAME)
    block = raw.get("equations") or {}
    if not isinstance(block, dict):
        raise SchemaError(
            "equations must be a mapping of equation name to its definition"
        )

    equations: dict[str, calc.Equation] = {}
    for name, spec in block.items():
        spec = spec or {}
        if not isinstance(spec, dict):
            raise SchemaError(
                f"equations.{name} must be a mapping with 'params' and 'expr'"
            )
        check.keys(spec, EQUATION_KEYS, f"equations.{name}", "an equations: entry")

        params = spec.get("params") or []
        if not isinstance(params, list):
            raise SchemaError(
                f"equations.{name}.params must be a list of parameter names"
            )
        params = [str(p) for p in params]
        for param in params:
            if not calc.EQUATION_NAME_RE.match(param):
                raise SchemaError(
                    f"equations.{name}.params names {param!r}, which is not a "
                    "usable name (letters, digits, underscores)"
                )
        if len(set(params)) != len(params):
            raise SchemaError(
                f"equations.{name}.params lists a parameter twice -- a parameter "
                "can only be bound once"
            )

        expr = spec.get("expr")
        if not isinstance(expr, str) or not expr.strip():
            raise SchemaError(
                f"equations.{name}.expr must be a non-empty expression"
            )
        try:
            calc.parse_expression(expr)
        except calc.CalcError as exc:
            raise SchemaError(f"equations.{name}.expr: {exc}") from exc

        equations[str(name)] = calc.Equation(
            str(name), params, expr.strip(), str(spec.get("note") or "")
        )

    try:
        calc.validate_equations(equations)
    except calc.CalcError as exc:
        raise SchemaError(f"equations: {exc}") from exc
    return equations


def _ancestor_markers(config_path: str) -> list[str]:
    """Markers of the same name found in directories ABOVE the project root.

    The builder stops its upward walk at the project root, so these are
    invisible to every load path -- which is exactly why a nested stub reads
    as "my project is empty". Cheap: one isfile per level, on load.
    """
    here = os.path.dirname(os.path.abspath(config_path))
    found: list[str] = []
    while True:
        parent = os.path.dirname(here)
        if parent == here:
            break
        here = parent
        candidate = os.path.join(here, PROJECT_SETTINGS_NAME)
        if os.path.isfile(candidate):
            found.append(candidate)
    return found


def find_config(start: str = ".") -> str:
    """Walk up from `start` looking for the project marker, refdes-project.yaml.

    A directory holding only the retired refdes.yaml is not a project: the walk
    reports the split rather than the generic "not found", because that error is
    how a user discovers the change.
    """
    here = os.path.abspath(start)
    legacy: str | None = None
    while True:
        candidate = os.path.join(here, PROJECT_SETTINGS_NAME)
        if os.path.isfile(candidate):
            return candidate
        if legacy is None and os.path.isfile(os.path.join(here, LEGACY_CONFIG_NAME)):
            legacy = os.path.join(here, LEGACY_CONFIG_NAME)
        parent = os.path.dirname(here)
        if parent == here:
            break
        here = parent
    if legacy is not None:
        raise _legacy_config_error()
    raise SchemaError(
        f"no {PROJECT_SETTINGS_NAME} found in {os.path.abspath(start)} or any parent "
        f"directory -- that file is the project marker, and holds every project "
        f"setting; {SCHEMA_NAME} is the optional overlay holding only types:, "
        f"link_types: and sets:"
    )


def _validate_required_when(types: dict[str, ItemType]) -> None:
    """Cross-validate every `required_when:` against the fully merged schema.

    Runs after base, presets, and the project overlay have all been applied --
    only the final resolved schema matters (docs/design/standard-library.md §2).
    An override that drops an enum value or a link a `required_when:` still
    references fails the build here, naming both sides, rather than silently
    leaving a dead condition in the merged schema.
    """
    for tname, spec in types.items():
        for fname, fspec in spec.fields.items():
            if not fspec.required_when:
                continue
            for key, raw_values in fspec.required_when.items():
                values = raw_values if isinstance(raw_values, list) else [raw_values]
                if key == "links":
                    for lname in values:
                        if lname not in spec.links:
                            close = difflib.get_close_matches(
                                str(lname), sorted(spec.links), n=1, cutoff=0.5
                            )
                            hint = f" Did you mean {close[0]!r}?" if close else ""
                            raise SchemaError(
                                f"types.{tname}.fields.{fname}.required_when.links "
                                f"names {lname!r}, which is not a declared link on "
                                f"{tname}.{hint}"
                            )
                    continue
                if key == fname:
                    raise SchemaError(
                        f"types.{tname}.fields.{fname}.required_when cannot name "
                        "itself"
                    )
                cond_field = spec.fields.get(key)
                if cond_field is None:
                    close = difflib.get_close_matches(
                        str(key), sorted(spec.fields), n=1, cutoff=0.5
                    )
                    hint = f" Did you mean {close[0]!r}?" if close else ""
                    raise SchemaError(
                        f"types.{tname}.fields.{fname}.required_when references "
                        f"field {key!r}, which is not declared on {tname}.{hint}"
                    )
                if cond_field.type != "enum":
                    raise SchemaError(
                        f"types.{tname}.fields.{fname}.required_when references "
                        f"{key!r}, which is type {cond_field.type!r} -- "
                        "required_when condition fields must be type: enum"
                    )
                choices = cond_field.choices or []
                for value in values:
                    if value not in choices:
                        raise SchemaError(
                            f"types.{tname}.fields.{fname}.required_when "
                            f"references {key}: {value!r}, which is not among "
                            f"{key}'s declared choices: {', '.join(choices)}. "
                            "Update or remove the required_when clause."
                        )


def _validate_link_targets(types: dict[str, ItemType]) -> None:
    """A link's declared target types must still exist after any override.

    An empty target list means "unrestricted" (docs/design/standard-library.md
    §9) and is exempt. This is what turns `types.component: null` into a hard,
    specific error when something still declares `selects: [component]`,
    instead of a silent no-op at build time.
    """
    for tname, spec in types.items():
        for lname, targets in spec.links.items():
            for target in targets:
                if target not in types:
                    raise SchemaError(
                        f"types.{tname}.links.{lname} names target type "
                        f"{target!r}, which is not declared (removed by an "
                        "override?)"
                    )


def _doc_text(value: Any, path: str) -> str:
    """A resolved `doc:` definition (finding 38), checked for the one shape it
    may take.

    `configcheck` already refuses a bad one in a project's own overlay; this is
    the same rule for the bundled standard and its presets, which flow through
    here without going through that validator.
    """
    if value is None:
        return ""
    if not isinstance(value, str) or not value.strip():
        raise SchemaError(f"{path} must be a non-empty string, got {value!r}")
    return value


def _differs_from(value: Any, path: str) -> dict[str, str]:
    """A resolved `differs_from:` block (vocabulary-review P20), checked for
    the one shape it may take.

    The twin of `_doc_text` for the bundle path: `configcheck` checks the
    project's own overlay, and the bundled standard and its presets flow
    through here without going through it. Whether a named term exists is
    `_validate_differs_from`'s -- it needs the resolved namespaces.
    """
    if value is None:
        return {}
    if not isinstance(value, dict) or not value:
        raise SchemaError(
            f"{path} must be a non-empty mapping of term to the sentence "
            f"that distinguishes them, got {value!r}"
        )
    resolved: dict[str, str] = {}
    for term, sentence in value.items():
        if not isinstance(term, str) or not term.strip():
            raise SchemaError(
                f"{path} names the term {term!r}, which is not a non-empty "
                "term name"
            )
        if not isinstance(sentence, str) or not sentence.strip():
            raise SchemaError(
                f"{path}.{term} must be a non-empty sentence, got {sentence!r}"
            )
        resolved[term] = sentence
    return resolved


def _validate_differs_from(
    types: dict[str, ItemType],
    link_types: dict[str, LinkType],
    sets: dict[str, Any],
    inverse_of: dict[str, str],
) -> None:
    """Every `differs_from:` term name must resolve in the merged schema.

    Runs after base, presets and the overlay have all been applied, like
    `_validate_required_when` and `_validate_link_targets`, and with the same
    posture: a dangling reference in a standard *definition* is a load-time
    configuration error naming both sides, never a warning an author would
    read as decoration. A term resolves to a type, a link verb (under its own
    or its inverse name), a set, or a field declared on the referencing type
    -- the namespaces the vocabulary page actually renders.
    """
    def _check(
        owner: str,
        differs_from: dict[str, str],
        sibling_fields: set[str],
        resolves_to: str,
    ) -> None:
        if not differs_from:
            return
        known = (
            set(types)
            | set(link_types)
            | set(inverse_of)
            | set(sets)
            | sibling_fields
        )
        for term in differs_from:
            if term in known:
                continue
            close = difflib.get_close_matches(str(term), sorted(known), n=1, cutoff=0.5)
            hint = f" Did you mean {close[0]!r}?" if close else ""
            raise SchemaError(
                f"{owner}.differs_from names {term!r}, which is not a declared "
                f"{resolves_to}.{hint}"
            )

    for tname, spec in types.items():
        fields = set(spec.fields)
        _check(
            f"types.{tname}",
            spec.differs_from,
            fields,
            "type, link type, set, or field of this type",
        )
        for fname, fspec in spec.fields.items():
            _check(
                f"types.{tname}.fields.{fname}",
                fspec.differs_from,
                fields,
                "type, link type, set, or field declared on the same type",
            )
    for lname, lt in link_types.items():
        _check(
            f"link_types.{lname}",
            lt.differs_from,
            set(),
            "type, link type, or set",
        )
    # Shape-check the fields of *every* resolved set, not just the ones some
    # type `include:`s. A set no type includes never becomes FieldSpecs, so
    # the parse loop's `_differs_from` above never saw it -- and the
    # vocabulary page renders raw set dicts (vocabulary.py's sets section),
    # where a malformed block would surface as a ValueError in `dict(...)`
    # at page-render time. Same load-time posture, same path in the message,
    # as every other differs_from; the bundle path has no configcheck to
    # catch it first.
    for sname, sspec in sets.items():
        for fname, fspec in ((sspec or {}).get("fields") or {}).items():
            if isinstance(fspec, dict):
                _differs_from(
                    fspec.get("differs_from"),
                    f"sets.{sname}.fields.{fname}.differs_from",
                )


def _parse_check_severity(
    tname: str, tspec: dict[str, Any], fields: dict[str, FieldSpec]
) -> str | dict[str, str]:
    """One type's `check_severity:` (docs/design/candidate-parts.md §4.3).

    Scalar: today's rule, unchanged -- a level from DIAGNOSTIC_LEVELS. Mapping:
    status value (or `default:`) to level, which must declare a `status` field,
    use only declared choices as keys, and cover every declared choice or
    declare `default:` (§4.4: an unlisted status with no default is a load
    error, never a silent `error` at the worst possible moment).
    """
    raw = tspec.get("check_severity", ERROR)
    if not isinstance(raw, dict):
        if raw not in DIAGNOSTIC_LEVELS:
            raise SchemaError(
                f"types.{tname}.check_severity must be one of "
                f"{', '.join(DIAGNOSTIC_LEVELS)}, got {raw!r}"
            )
        return raw

    status_field = fields.get("status")
    if status_field is None:
        raise SchemaError(
            f"types.{tname}.check_severity is a mapping but type '{tname}' declares "
            "no 'status' field. Write check_severity: error, or declare status."
        )
    choices = [str(c) for c in (status_field.choices or [])]

    resolved: dict[str, str] = {}
    for key, level in raw.items():
        if key != "default" and key not in choices:
            raise SchemaError(
                f"types.{tname}.check_severity key {key!r} is not a declared status. "
                f"Declared choices: {', '.join(choices)}."
            )
        if level not in DIAGNOSTIC_LEVELS:
            raise SchemaError(
                f"types.{tname}.check_severity[{key}] must be one of "
                f"{', '.join(DIAGNOSTIC_LEVELS)}, got {level!r}"
            )
        resolved[str(key)] = str(level)

    if "default" not in resolved:
        for choice in choices:
            if choice not in resolved:
                raise SchemaError(
                    f"types.{tname}.check_severity does not cover status "
                    f"{choice!r}. Add it, or add default: <level>."
                )
    return resolved


def _split_settings(cfg: dict[str, Any]) -> SplitSettings:
    """The resolved `split:` block (configcheck validated it) as the
    `model.SplitSettings` the check warning and the split engine read
    (docs/design/file-splitting.md §2)."""
    return SplitSettings(
        by_default={
            str(tname): SplitTriggers(**triggers)
            for tname, triggers in (cfg.get("by_default") or {}).items()
        },
        files={
            str(fpath): SplitTriggers(**triggers)
            for fpath, triggers in (cfg.get("files") or {}).items()
        },
    )


def load_project(config_path: str | None = None, start: str = ".") -> Project:
    path = config_path or find_config(start)
    if os.path.basename(os.path.abspath(path)) == LEGACY_CONFIG_NAME:
        raise _legacy_config_error()
    with open(path, "r", encoding="utf-8") as fh:
        loaded, duplicates = yaml_safe_load_checked(fh)
    raw: dict[str, Any] = loaded or {}
    # The very first thing said about this file, before the legacy-config check
    # and before any setting is read: a key spelled twice has already been
    # resolved by the time the loader got here, so every check below is judging
    # a mapping the file does not contain.
    configcheck.check_duplicate_keys(duplicates, PROJECT_SETTINGS_NAME)
    if not isinstance(raw, dict):
        raise _settings_error("must be a mapping of setting name to value")

    root = os.path.dirname(os.path.abspath(path))
    # Checked against the resolved root, not just the path we were handed: a
    # project carrying both files is half-migrated, and reading only one of
    # them is the silent partial load this split exists to make impossible.
    if os.path.isfile(os.path.join(root, LEGACY_CONFIG_NAME)):
        raise _legacy_config_error()

    # Settings are validated first, against the settings file's own keys: a
    # `types:` left in refdes-project.yaml is a half-migration, and merging
    # before checking would let it pass as a schema key instead of naming it.
    settings = _validate_settings(raw)
    overlay = _load_schema_overlay(root)
    # The standard pin, extracted before the blocks are validated: which
    # spelling of the `on_change` timeline mode a file may use is decided by
    # the standard the project is pinned to (model.accepts_old_on_change_log),
    # and validation is the first place that answer is needed.
    standard_base, standard_version = _standard_pin(raw)
    legacy_log_ok = accepts_old_on_change_log(standard_version)
    # Every nested block of both files is validated here, before anything reads
    # it: an unknown key is a configuration error naming its block path, and a
    # wrong-typed block is one naming what it expected. Nothing below this line takes a
    # config value on trust -- see configcheck.py.
    blocks = validate_settings(raw, PROJECT_SETTINGS_NAME, legacy_log_ok=legacy_log_ok)
    validate_overlay(overlay, SCHEMA_NAME, legacy_log_ok=legacy_log_ok)
    # The two are disjoint by validation, so one dict is all
    # standards.resolve_namespaces needs: `standard:` from the settings, the
    # project's own types:/link_types:/sets: from the overlay.
    raw = {**raw, **overlay}

    equations = _load_equations(raw)

    site = blocks["site"]
    # Not a filesystem check of existence -- a confinement check: every asset
    # walk takes its directories from Project.asset_dirs, so refusing an
    # escaping entry here is what keeps the build's copies, the poller's
    # hashes, and the upload search path from ever being pointed at the
    # outside (build.walk_site_assets re-checks the tree itself per file).
    site["assets"] = _confined_asset_dirs(site["assets"], root)
    id_cfg = blocks["id"]
    units = blocks["units"]
    default_on_change = blocks["on_change"]["default"]

    # standard: {base, version, presets} resolves fresh, here, on every load --
    # never a scaffold copy. See standards.py and docs/design/standard-library.md
    # §3. `resolved_link_types`/`resolved_types` are plain dicts in exactly the
    # shape refdes-schema.yaml's own link_types:/types: would use, already merged across
    # base -> presets -> this project's own overlay, with `include:` resolved
    # into `fields:` -- everything below reads them exactly as it always read
    # raw.get("link_types")/raw.get("types") directly.
    resolved_sets, resolved_link_types, resolved_types, schema_warnings, sealing_optins = (
        standards.resolve_namespaces(raw, settings["require_rejection_rationale"])
    )

    link_types: dict[str, LinkType] = {}
    inverse_of: dict[str, str] = {}
    for name, spec in resolved_link_types.items():
        spec = spec or {}
        _reject_reserved_link_verb(name, f"link_types.{name}")
        if spec.get("inverse") is not None:
            _reject_reserved_link_verb(spec["inverse"], f"link_types.{name}.inverse")
        inverse = spec.get("inverse", f"{name}_by")
        link_types[name] = LinkType(
            name=name,
            inverse=inverse,
            label=spec.get("label", name),
            trace=bool(spec.get("trace", True)),
            doc=_doc_text(spec.get("doc"), f"link_types.{name}.doc"),
            differs_from=_differs_from(
                spec.get("differs_from"), f"link_types.{name}.differs_from"
            ),
        )
        inverse_of[name] = inverse

    # A link may be declared from either end -- a requirement's `verified_by` and a
    # test's `verifies` are the same edge -- so the map has to resolve both ways.
    for name, inverse in list(inverse_of.items()):
        inverse_of.setdefault(inverse, name)

    types: dict[str, ItemType] = {}
    for tname, tspec in resolved_types.items():
        tspec = tspec or {}
        fields: dict[str, FieldSpec] = {}
        for fname, fspec in (tspec.get("fields") or {}).items():
            fspec = fspec or {}
            on_change = fspec.get("on_change", default_on_change)
            if on_change == ON_CHANGE_LOG_OLD:
                if not legacy_log_ok:
                    raise _on_change_log_renamed(f"types.{tname}.fields.{fname}")
                # Pre-v3 pin: keep the standard's own spelling in the resolved
                # schema -- audit output and the vocabulary page show what the
                # pinned standard says, and `log` behaves as `ignore` either
                # way, so nothing downstream can tell the difference.
            elif on_change not in ON_CHANGE_MODES:
                raise SchemaError(
                    f"types.{tname}.fields.{fname}.on_change must be one of "
                    f"{', '.join(ON_CHANGE_MODES)}, got {on_change!r}"
                )
            required = bool(fspec.get("required", False))
            required_when = fspec.get("required_when")
            if required_when is not None:
                if not isinstance(required_when, dict) or not required_when:
                    raise SchemaError(
                        f"types.{tname}.fields.{fname}.required_when must be a "
                        "mapping of field or link name to the value(s) that make "
                        "this field required"
                    )
                if required:
                    raise SchemaError(
                        f"types.{tname}.fields.{fname} declares both "
                        "'required: true' and 'required_when:' -- unconditional "
                        "requiredness already implies every condition; use one "
                        "or the other"
                    )
            # A collection-shaped field needs a collection-shaped default.
            # parse.py refuses the same mismatch written on an item
            # (`_reject_scalar_collection`), but until now nothing checked the
            # schema's own `default:` -- a scalar one was copied verbatim into
            # every item that omitted the field (parse.py copies
            # `fspec.default` with no shape test), so `refdes check` stayed
            # green and `refdes ls --tag analog` "found" items holding the
            # single tag `"power, analog"`. The schema is where the author
            # has to fix it, so that is where it fails -- once, at config
            # load, not per item at build time.
            field_type = fspec.get("type", "text")
            default = fspec.get("default")
            if (
                default is not None
                and field_type in NON_SCALAR_FIELD_TYPES
                and not isinstance(default, list)
            ):
                # Same posture as parse._reject_scalar_collection: name the
                # comma consequence only when there is one -- a substring
                # search for the value itself can still find e.g. a bare
                # scalar, so claiming otherwise would put a second wrong
                # thing in a message whose job is to be believed.
                consequence = (
                    " -- the comma is part of the value, so a search for "
                    "either of those values matches only by substring"
                    if isinstance(default, str) and "," in default
                    else ""
                )
                raise SchemaError(
                    f"types.{tname}.fields.{fname}.default on the {field_type} "
                    f"field {fname!r} must be a list, got {default!r} -- write "
                    f"it as default: [first, second]. A scalar default is never "
                    f"split: every item that omits the field stores it as one "
                    f"entry{consequence}."
                )
            fields[fname] = FieldSpec(
                name=fname,
                type=field_type,
                on_change=on_change,
                required=required,
                choices=fspec.get("choices"),
                default=default,
                required_when=required_when,
                doc=_doc_text(fspec.get("doc"), f"types.{tname}.fields.{fname}.doc"),
                differs_from=_differs_from(
                    fspec.get("differs_from"),
                    f"types.{tname}.fields.{fname}.differs_from",
                ),
            )

        links: dict[str, list[str]] = {}
        for lname, targets in (tspec.get("links") or {}).items():
            if lname not in link_types and lname not in inverse_of.values():
                raise SchemaError(
                    f"types.{tname}.links.{lname} is not a declared link_type"
                )
            links[lname] = list(targets or [])

        body_cfg = tspec.get("body") or {}
        body_on_change = body_cfg.get("on_change", default_on_change)
        if body_on_change == ON_CHANGE_LOG_OLD:
            if not legacy_log_ok:
                raise _on_change_log_renamed(f"types.{tname}.body")
            # Pre-v3 pin: keep the standard's own spelling, as in the field
            # loop above.
        elif body_on_change not in ON_CHANGE_MODES:
            raise SchemaError(
                f"types.{tname}.body.on_change must be one of "
                f"{', '.join(ON_CHANGE_MODES)}"
            )
        body_required = bool(body_cfg.get("required", False))

        satisfying_statuses = tspec.get("satisfying_statuses")
        if satisfying_statuses is not None:
            if "status" not in fields:
                raise SchemaError(
                    f"types.{tname}.satisfying_statuses requires a 'status' field "
                    f"on {tname}"
                )
            satisfying_statuses = [str(s) for s in satisfying_statuses]

        check_severity = _parse_check_severity(tname, tspec, fields)

        sealing = tspec.get("sealing", SEALING_BUILD)
        if sealing not in SEALING_MODES:
            raise SchemaError(
                f"types.{tname}.sealing must be one of {', '.join(SEALING_MODES)}, "
                f"got {sealing!r}"
            )
        if sealing == SEALING_HISTORY and not tspec.get("append_only", False):
            raise SchemaError(
                f"types.{tname}.sealing is {SEALING_HISTORY!r}, but {tname} is not "
                "append_only: sealing only says what backs an append-only type's "
                "guarantee, so it needs append_only: true"
            )

        coverable_raw = tspec.get("coverable")
        coverable = None if coverable_raw is None else bool(coverable_raw)

        coverable_statuses = tspec.get("coverable_statuses")
        if coverable_statuses is not None:
            coverable_statuses = [str(s) for s in coverable_statuses]

        verifying_statuses = tspec.get("verifying_statuses")
        if verifying_statuses is not None:
            verifying_statuses = [str(s) for s in verifying_statuses]

        types[tname] = ItemType(
            name=tname,
            prefix=tspec.get("prefix", tname[:3].upper()),
            label=tspec.get("label", tname.title()),
            legacy_prefixes=list(tspec.get("legacy_prefixes") or []),
            plural=tspec.get("plural", "") or f"{tspec.get('label', tname.title())}s",
            extends=str(tspec.get("extends") or ""),
            fields=fields,
            links=links,
            preview=list(tspec.get("preview") or []),
            body_on_change=body_on_change,
            body_required=body_required,
            append_only=bool(tspec.get("append_only", False)),
            sealing=sealing,
            satisfying_statuses=satisfying_statuses,
            check_severity=check_severity,
            coverable=coverable,
            coverable_statuses=coverable_statuses,
            verifying_statuses=verifying_statuses,
            doc=_doc_text(tspec.get("doc"), f"types.{tname}.doc"),
            differs_from=_differs_from(
                tspec.get("differs_from"), f"types.{tname}.differs_from"
            ),
        )

    if not types:
        raise SchemaError(
            f"{path} declares no item types -- add a standard: block, or a "
            f"types: block in {SCHEMA_NAME}"
        )

    _validate_required_when(types)
    _validate_link_targets(types)
    _validate_differs_from(types, link_types, resolved_sets, inverse_of)

    import_specs = [
        ImportSpec(
            name=entry["name"],
            items_path=entry["items"],
            version=entry["version"],
        )
        for entry in blocks["imports"]
    ]

    boards: dict[str, BoardSpec] = {}
    path_owner: dict[str, str] = {}
    for bname, bspec in blocks["boards"].items():
        spec = BoardSpec(
            name=bname,
            label=bspec["label"],
            token=bspec["token"],
            path=bspec["path"],
            conforms_to=bspec["conforms_to"],
            includes=bspec["includes"],
        )
        segment = spec.path_segment
        if segment in path_owner:
            raise SchemaError(
                f"boards.{bname} and boards.{path_owner[segment]} both map to "
                f"items/{segment}/ — path segments must be unique"
            )
        path_owner[segment] = bname
        boards[bname] = spec

    # Own path-segment namespace -- a workspace is a different level under
    # items/ than a board (items/<workspace>/<board>/), so a workspace's
    # segment never collides with a board's own.
    workspaces: dict[str, WorkspaceSpec] = {}
    workspace_path_owner: dict[str, str] = {}
    for wname, wspec in blocks["workspaces"].items():
        spec = WorkspaceSpec(
            name=wname,
            label=wspec["label"],
            shared=wspec["shared"],
            path=wspec["path"],
        )
        segment = spec.path_segment
        if segment in workspace_path_owner:
            raise SchemaError(
                f"workspaces.{wname} and workspaces.{workspace_path_owner[segment]} "
                f"both map to items/{segment}/ — path segments must be unique"
            )
        workspace_path_owner[segment] = wname
        workspaces[wname] = spec

    # A board and a workspace share one generated-filename namespace
    # (`<report>-<key>.html`, and `<report>-<key>` in the drift manifest), so a
    # name used for both would collide there even though their path levels
    # don't collide above.
    name_collision = set(boards) & set(workspaces)
    if name_collision:
        clashing = sorted(name_collision)[0]
        raise SchemaError(
            f"{clashing!r} is declared as both a board and a workspace — boards "
            f"and workspaces share one namespace for generated report names "
            f"(e.g. coverage-{clashing}.html); rename one of them"
        )

    preset_provided_types: dict[str, str] = {}
    preset_provided_links: dict[str, str] = {}
    if standard_base and standard_version is not None:
        preset_provided_types, preset_provided_links = standards.preset_providers(
            standard_base, standard_version
        )

    project = Project(
        title=site["title"],
        out_dir=site["out"],
        version=site["version"],
        pages_dir=site["pages"],
        nav_order=site["nav"],
        asset_dirs=site["assets"],
        theme=site["theme"],
        theme_tokens=site["tokens"],
        imports=import_specs,
        types=types,
        link_types=link_types,
        inverse_of=inverse_of,
        sets=resolved_sets,
        default_on_change=default_on_change,
        id_width=id_cfg["width"],
        id_ledger=id_cfg["ledger"],
        preferred_units=units["preferred"],
        unit_aliases=units["aliases"],
        equations=equations,
        root=root,
        boards=boards,
        workspaces=workspaces,
        group_inherited=blocks["coverage"]["group_inherited"],
        date_format=settings["date_format"],
        sigfigs=settings["sigfigs"],
        item_layout=settings["item_layout"],
        baseline_identity=settings["baseline_identity"],
        require_rejection_rationale=settings["require_rejection_rationale"],
        publish_datasheets=settings["publish_datasheets"],
        lint_own_tags=settings["lint_own_tags"],
        release_gate=settings["release_gate"],
        cross_workspace_severity=settings["cross_workspace_severity"],
        split=_split_settings(blocks["split"]),
        preset_provided_types=preset_provided_types,
        preset_provided_links=preset_provided_links,
        standard_base=standard_base,
        standard_version=standard_version,
        sealing_optins=sealing_optins,
    )
    # Install the equation registry alongside the unit config. Loading a project
    # is what fixes how its expressions read, and build.py applies unit aliases
    # the same way -- a project with no `equations:` resets it to empty.
    calc.set_equations(equations)
    # An include that contributes nothing that survives the merge is a smell,
    # not a mistake -- deliberate shadowing is legitimate (docs/design/
    # composition.md §6.3). Loud enough to see in build output, not loud
    # enough to stop the build.
    for message in schema_warnings:
        project.warn(message)
    # A project marker above the chosen root means this project is NESTED in
    # another one. The common way that happens is not a monorepo: `refdes
    # init` run inside a project directory writes a blank stub, and every
    # command from that directory builds the stub and ignores the real
    # project (owner report, 2026-12-18 -- a whole site rendered from a stub
    # and the 404 hunt began there). init itself refuses to clobber, so the
    # stub is always the nested file, never the outer one. A warning, never
    # a block: deliberate nesting (monorepo) is legitimate.
    for marker in _ancestor_markers(path):
        project.warn(
            f"{PROJECT_SETTINGS_NAME} also exists above this project: {marker} -- "
            f"this command builds the nested project rooted at {root}, and the "
            f"marker above is ignored. A `refdes init` run inside a project "
            f"directory writes exactly this kind of stub: delete it to restore "
            f"the outer project, or run refdes in the directory of the project "
            f"you mean."
        )
    # Finding 34 step 2b: the resolved theme's semantic pairs are contrast-
    # checked in both palettes. A warning, never a block -- see theme.py.
    theme_mod.warn_project_theme(project, project.theme, project.theme_tokens)
    return project
