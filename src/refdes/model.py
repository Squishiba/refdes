"""Core object model.

Everything downstream -- validation, calc, checks, rendering, and eventually the
git history layer -- reads these structures and nothing else.
"""

from __future__ import annotations

import errno
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from .calc import Equation

# on_change modes. Only `invalidate` does anything today: compute_hashes()
# (build.py) is the sole consumer and only checks for INVALIDATE, so `timeline`
# and `ignore` are currently indistinguishable -- both are excluded from the
# content hash and neither is written anywhere. `timeline` is reserved for a
# future field-level timeline layer; until that exists it behaves exactly like
# `ignore`. (It used to be spelled `log`; vocabulary review P9 renamed it
# because the name collided with the `log` item type. hardware@3 ships the new
# spelling; the released v1/v2 standards still carry the old one.)
INVALIDATE = "invalidate"  # feeds the content hash and suspect-link invalidation
TIMELINE = "timeline"      # reserved for a future history layer -- behaves as ignore today
IGNORE = "ignore"          # excluded from the content hash
ON_CHANGE_MODES = (INVALIDATE, TIMELINE, IGNORE)

# The old spelling of `timeline`, kept only so projects pinned to a pre-v3
# standard keep loading: v1/v2 base.yaml name the mode `log`, and the rename
# belongs to hardware@3. Everywhere else the old spelling is a load error
# naming the new one (schema.py for settings/annotations, parse.py for item
# front matter), the same hard-error posture vocabulary review P2 chose for
# the `history:` key.
ON_CHANGE_LOG_OLD = "log"


def on_change_log_renamed_message(where: str) -> str:
    """The one rename-error wording for the pre-v3 `log` spelling of the
    timeline mode. configcheck (project-authored blocks) and schema (the
    resolved schema) both raise exactly this, so the two paths cannot
    drift; tests pin the wording."""
    return (
        f"{where}: on_change mode {ON_CHANGE_LOG_OLD!r} was renamed to "
        f"{TIMELINE!r} -- the mode marks a change for the future field-level "
        "timeline, not the `log` item type; rename it"
    )


def accepts_old_on_change_log(standard_version: int | None) -> bool:
    """Whether a project may still spell the mode `log`.

    True only for a project pinned to a bundled standard older than v3 --
    the released standards name the mode that way in their own yaml. A
    project pinned at v3 or later, or with no standard pin at all (its own
    overlay references the engine's mode names directly), must use
    `timeline`.
    """
    return standard_version is not None and standard_version < 3


# Diagnostic severities, in descending order of consequence.
ERROR = "error"      # blocks the build
WARNING = "warning"  # visible by default; worth a look
INFO = "info"        # default-hidden; the normal state of an incomplete project
DIAGNOSTIC_LEVELS = (ERROR, WARNING, INFO)

# What backs an append-only type's guarantee (`ItemType.sealing`, living-notes
# plan §H5). "sealed" names only the build-time lock and its legacy-seal
# markers; the history-backed state is "captured" (vocabulary review P5).
SEALING_BUILD = "build"      # the build-time hash lock: an edit is a build error
SEALING_HISTORY = "history"  # captured history: an edit is a warning, never an error
SEALING_MODES = (SEALING_BUILD, SEALING_HISTORY)

# `Diagnostic.code` values. A check that ran and produced a violating result
# is a finding *about the design*, not a defect in the document -- the tool
# working, not failing -- and it is a state a real project sits in for weeks.
# Anything that needs to act on that distinction rather than just print the
# message looks for this. Today that is one caller: `refdes revise` and
# `refdes standard upgrade`, which must not be blocked by it.
CHECK_VIOLATION = "check_violation"
# A calc line using the retired `name : unit = expression` spelling. Errors
# with this code are what `refdes calc-rewrite` exists to fix, so the
# rewrite's pre-flight validation tolerates them -- no other error may hide
# behind that exemption.
RETIRED_UNIT_SPELLING = "retired_unit_spelling"
# refdes-project.yaml: project-level presentation/behaviour settings, distinct
# from refdes-project.yaml's schema. See schema.py's loader for validation.
# "flat" is today's items/<board>/; "workspace" adds one more path segment,
# items/<workspace>/<board>/ -- a fixed choice, not a path template, so the
# tool never has to promise arbitrary nesting depth. See boards.py/workspaces.py
# and docs/workspaces.md.
ITEM_LAYOUTS = ("flat", "workspace")
BASELINE_IDENTITIES = ("os_user", "git_identity")

# The configurable release-gate rules from docs/design/lifecycle.md §1
# (unaccepted_workspace_moves added alongside its board-move counterpart,
# open_tasks/captured_edits from living-notes §H8; see
# docs/lifecycle.md), with their
# shipped (release, revision) defaults.
RELEASE_GATE_DEFAULTS: dict[str, dict[str, bool]] = {
    "draft_items":                {"release": True,  "revision": False},
    "unpinned_citations":         {"release": True,  "revision": False},
    "missing_kept_copies":         {"release": True,  "revision": False},
    "uncovered_requirements":     {"release": True,  "revision": False},
    "unverified_requirements":    {"release": False, "revision": False},
    "info_check_failures":        {"release": False, "revision": False},
    "unaccepted_board_moves":     {"release": True,  "revision": False},
    # Same default as unaccepted_board_moves -- a silent workspace change is
    # the same class of drift a release shouldn't ship past unnoticed.
    "unaccepted_workspace_moves": {"release": True,  "revision": False},
    # Living notes H8: both off by default -- an opt-in tightening through the
    # release_gate: overlay, not a new floor.
    "open_tasks":                   {"release": False, "revision": False},
    "captured_edits":               {"release": False, "revision": False},
}


def _default_release_gate() -> dict[str, dict[str, bool]]:
    return {name: dict(rule) for name, rule in RELEASE_GATE_DEFAULTS.items()}


class SchemaError(Exception):
    """Raised for any configuration-time problem in refdes-project.yaml, refdes-project.yaml,
    or the standard library bundle -- never for a per-item build-time diagnostic,
    which goes through Project.error() instead. Defined here, not in schema.py or
    standards.py, so both can raise it without importing each other."""


@dataclass
class Diagnostic:
    """A validation message. `where` is rendered as file:line for editors."""

    level: str  # "error" | "warning" | "info"
    message: str
    file: str | None = None
    line: int | None = None
    item_id: str | None = None
    # A stable machine-readable tag for the *kind* of finding, set only where
    # something needs to reason about a diagnostic rather than print it.
    # Today those are `CHECK_VIOLATION`, which `refdes revise` and
    # `refdes standard upgrade` must be able to tell apart from a project
    # that does not parse or validate; and `RETIRED_UNIT_SPELLING`, which
    # `refdes calc-rewrite` tolerates. Everything else leaves it None rather
    # than growing a taxonomy nothing reads.
    code: str | None = None

    @property
    def where(self) -> str:
        if self.file and self.line:
            return f"{self.file}:{self.line}"
        if self.file:
            return self.file
        return self.item_id or "<project>"

    def __str__(self) -> str:
        head = f"{self.where}"
        if self.item_id and self.file:
            head += f" [{self.item_id}]"
        return f"{self.level.upper():7} {head} — {self.message}"


@dataclass
class FieldSpec:
    name: str
    type: str = "text"
    on_change: str = INVALIDATE
    required: bool = False
    choices: list[str] | None = None
    default: Any = None
    # Conditional requiredness: {other_field_or_"links": value_or_[values]}, ANDed
    # across keys, ORed within a key's value list. Mutually exclusive with
    # `required` -- see docs/design/standard-library.md §2 "Conditional
    # requiredness". None means unconditional (ordinary `required:` behavior only).
    required_when: dict[str, Any] | None = None
    # The field's own definition, written next to its declaration (finding 38).
    # "" means undeclared, never rendered: a project that writes no `doc:` keys
    # exports exactly what it exported before this key existed.
    doc: str = ""
    # Vocabulary-review P20: how this term differs from other terms it is
    # confusable with -- {term: one sentence}, rendered as fact lines on the
    # generated vocabulary page. {} means undeclared, never rendered.
    differs_from: dict[str, str] = field(default_factory=dict)


# The `FieldSpec.type` values whose values are *collections*, not scalars.
#
# It lives here, in the model, because it is a fact about the shape of a
# declared field, and both halves of the tool need it: the editor's creation
# path (`serve/edit.py`) refuses to write one of these from a scalar, and the
# loader (`parse.py`) refuses to *read* one that was written as a scalar. They
# used to disagree -- the editor said "collections are not created here" while
# the loader silently kept `tags: "power, analog"` as a single tag, green build
# and all -- which is the wrong way round for a value whose whole point is
# being queried element by element.
#
# Deliberately *not* about link fields. A link verb takes a bare scalar as a
# one-element target list (`satisfies: REQ-001` is one edge, not a
# mis-written list), and that leniency is intended and unchanged -- a scalar
# there loses nothing, since one target is what was written.
NON_SCALAR_FIELD_TYPES = frozenset(
    {"list", "checks", "citations", "options", "tasks"}
)

# The complete state vocabulary of a `tasks:` row (living-notes.md §5, plan
# phase H6; vocabulary-review P6: the noun is always `task`). Shared here
# because both halves of the tool spell it: `build.validate_items` reports a
# state outside it, and `schema_json._FIELD_TYPE_MAP` puts it in the editor's
# completion -- a drift between the two would make the editor offer words the
# build rejects. The hardware@3 standard's `doc:` prose and the fold's tests
# name the same three words.
TASK_STATES = ("open", "done", "dropped")


@dataclass
class LinkType:
    name: str
    inverse: str
    label: str
    # Whether this verb participates in a {{cascade}} block's default `via`
    # set. Schema-declared metadata, exactly like check_severity or
    # satisfying_statuses -- a fact about the verb, set once, not something
    # an author composes per-block. True by default: every link traces
    # unless its schema explicitly opts it out (amends/records/supersedes/
    # addresses in the bundled standard, none of which is "this item's
    # correctness is justified by that one").
    trace: bool = True
    # The verb's own definition (finding 38); "" when undeclared.
    doc: str = ""
    # Vocabulary-review P20 (see FieldSpec.differs_from); {} when undeclared.
    differs_from: dict[str, str] = field(default_factory=dict)


@dataclass
class BoardSpec:
    """One entry in the opt-in `boards:` registry.

    A board's items are matched by the first path segment under `items/`, unless
    `path` says that segment is spelled differently from the board's own key --
    or, under `item_layout: workspace`, the second segment (see WorkspaceSpec).
    """

    name: str
    label: str
    token: str = ""  # optional; checked for consistency against item id prefixes
    path: str = ""   # alias for the items/ path segment; defaults to `name`
    # Group item ids (`GRP-...`, hardware@3's `group` type) whose members this
    # board owes a per-board coverage obligation to -- "every board conforms to
    # the debug-header contract" (docs/design/backlog.md finding 24). A name
    # that does not resolve to a group item is a hard error, never a silently
    # empty obligation set.
    conforms_to: list[str] = field(default_factory=list)
    # Group item ids whose `contains` members this board DISPLAYS on its scoped
    # pages without owning them (docs/design/backlog.md finding 33): a shared
    # component both boards buy appears on each board's parts/document pages,
    # labelled shared. Display only -- counts, coverage, seals, the manifest and
    # the release gate never consult this; ownership stays `item.board`.
    includes: list[str] = field(default_factory=list)

    @property
    def path_segment(self) -> str:
        return self.path or self.name


@dataclass
class WorkspaceSpec:
    """One entry in the opt-in `workspaces:` registry -- an ownership boundary
    one level above boards. A workspace holds everything used only by that
    workspace; it's the seam along which a project would later split, so
    extracting it is a folder move, not a renumbering. Matched by the first
    path segment under `items/` when `item_layout: workspace`, unless `path`
    says that segment is spelled differently from the workspace's own key.

    `shared: true` means any workspace may depend on this one -- see
    workspaces.py's cross-workspace reference lint, which otherwise flags an
    authored link crossing from one workspace into another as a hidden
    dependency that would make the source workspace harder to extract later.
    """

    name: str
    label: str
    shared: bool = False
    path: str = ""  # alias for the items/ path segment; defaults to `name`

    @property
    def path_segment(self) -> str:
        return self.path or self.name


@dataclass
class ItemType:
    name: str
    prefix: str
    label: str
    # Former display prefixes retained by a merged type. New ids still use
    # `prefix`; existing ids keep their spelling through standard upgrades.
    legacy_prefixes: list[str] = field(default_factory=list)
    plural: str = ""
    # The one type this extends (docs/design/extends.md), "" when it extends
    # nothing. Single level: never a type that itself extends. A subtype
    # satisfies every link target list naming its parent -- see is_subtype().
    extends: str = ""
    fields: dict[str, FieldSpec] = field(default_factory=dict)
    links: dict[str, list[str]] = field(default_factory=dict)  # link name -> allowed target types
    preview: list[str] = field(default_factory=list)
    body_on_change: str = INVALIDATE
    # hardware@3: true on requirement/bound, whose one content field is now
    # body: -- folded in from the old text:, a field unification distinct
    # from (and not) finding 3's own proposal. Enforced as a warning, not an
    # error (see build.validate_items()): a requirement with no statement
    # isn't one, but a stub still needs to be able to exist while it's being
    # drafted. False everywhere else, including test (method: folded in too,
    # but was never required itself, so folding it into body must not make
    # body required there either).
    body_required: bool = False
    append_only: bool = False  # sealed after first build; corrections go in new entries
    # What backs an append-only type's guarantee (living-notes plan §H5, Q1):
    # SEALING_BUILD (the default) is the build-time hash lock -- an edit is a
    # build error. SEALING_HISTORY drops that lock: an edit is the history
    # store's "edited after captured" warning, and existing seal files are read
    # only as legacy-seal markers. Meaningful only on an append_only type.
    sealing: str = SEALING_BUILD
    # Which `status` values count as "settled" when this type satisfies a
    # requirement or constraint. None means unconfigured: every link counts, same
    # as before this existed, so existing projects see no behavior change.
    satisfying_statuses: list[str] | None = None
    # Diagnostic level a failing `checks:` entry is reported at for items of this
    # type. A decision either meets its constraints or it doesn't, so ERROR is
    # the default; a type whose items are still candidates being compared (e.g.
    # "option") can set this to INFO so a failed criterion is a finding, not a
    # build-blocking defect.
    # docs/design/candidate-parts.md §4: either a scalar (applies to every item
    # of the type, unchanged behaviour) or a mapping from `status` values to
    # levels, resolved per item by build._severity_for. A mapping must cover
    # every declared status or declare a `default:` key (schema validation);
    # extends/overlay replacement is wholesale, never a merge.
    check_severity: str | dict[str, str] = ERROR
    # Engine-level coverage-participation flags -- schema language, not standard
    # content (docs/design/standard-library.md §2). None means "not declared":
    # compute_coverage() falls back to the pre-existing name-based convention
    # (requirement/constraint are coverable) with a one-time warning, so a project
    # written before these existed sees no behavior change.
    coverable: bool | None = None
    # Statuses at which an item of this type actually counts as coverable, e.g.
    # [active] to exclude both draft and retired. None means unconfigured: falls
    # back to excluding `status == "retired"` if a status field exists, and
    # excluding nothing otherwise -- see compute_coverage().
    coverable_statuses: list[str] | None = None
    # Statuses at which a verifier item (one that declares a `verifies`-family
    # link) actually counts as having verified something, mirroring
    # satisfying_statuses. None means every link counts, same as before this
    # existed.
    verifying_statuses: list[str] | None = None
    # The type's own definition (finding 38); "" when undeclared.
    doc: str = ""
    # Vocabulary-review P20 (see FieldSpec.differs_from); {} when undeclared.
    differs_from: dict[str, str] = field(default_factory=dict)


def build_subtype_map(types: dict[str, "ItemType"]) -> dict[str, set[str]]:
    """{parent: {child, ...}} for every `extends:` edge (docs/design/extends.md §3.3).

    Built from `extends:` edges only: two types sharing an included set are
    unrelated here (composition.md §5)."""
    sub: dict[str, set[str]] = {}
    for tname, spec in types.items():
        if spec.extends:
            sub.setdefault(spec.extends, set()).add(tname)
    return sub


def is_subtype(child: str, parent: str, subtype_map: dict[str, set[str]]) -> bool:
    """True when `child` is `parent` or extends it -- what every ALLOW consumer
    (link-target validation, schema completion, group tests) asks instead of
    comparing type names for equality. Single level, so no closure is walked."""
    return child == parent or child in subtype_map.get(parent, ())


@dataclass
class CheckResult:
    """One `checks:` entry, evaluated."""

    value_name: str
    against: str                 # target item id
    ok: bool | None = None       # None => could not evaluate
    detail: str = ""
    actual: str = ""
    limit: str = ""
    margin: float | None = None  # fractional slack; negative means violated

    @property
    def margin_pct(self) -> float | None:
        return None if self.margin is None else self.margin * 100.0


@dataclass
class CitationSpec:
    """One entry of a `citations:`-typed field -- declared intent only.

    Computed provenance (hash, fetch time, kept-copy flag) is never stored here or
    on the item; it lives in the `.refdes/citations.yaml` lockfile, keyed by path,
    so that re-fetching a datasheet can never retroactively mark a sealed log
    entry -- or any other suspect-link consumer of an item's content hash -- as
    edited.
    """

    field: str
    index: int
    # Where the document is: an http(s) URL (fetched, hashed, optionally
    # kept) or a project-root-relative path (never fetched, hashed from
    # the local bytes at build time). One field, dispatched on scheme --
    # "where the document is" is one idea (finding 25 Part 2).
    path: str
    rev: str = ""
    page: str = ""
    # A human-written outline title from the document itself (finding 23 Part 2),
    # resolved to a page number at `refdes fetch` time from the pinned bytes'
    # PDF outline -- never during a build, which stays hermetic. The resolved
    # page lands in the lockfile record under `sections:`, not here: this is
    # still declared intent only.
    section: str = ""
    part_number: str = ""
    # Keep a local copy of the fetched bytes under `.refdes/copies/`. Named
    # `keep_copy:`, not `vendor:` -- a hardware engineer reads `vendor` in the same
    # mapping as `part_number:` as the company that makes the part (see
    # docs/design/vocabulary-review.md S1).
    keep_copy: bool = False
    # Optional, project-wide-unique (finding 19 Part B) -- what `[[cite:<id>]]`
    # in prose resolves to. "" when the entry declares none, which is most of
    # them: giving a citation an id is only worth doing when something needs to
    # reference this specific entry rather than the item that declares it.
    id: str = ""


@dataclass
class CitationStatus:
    """One citation, resolved against the lockfile at build/check time."""

    spec: CitationSpec
    item_id: str
    # "missing" is local-only: the cited repo file does not exist on disk.
    state: str = "ok"  # "ok" | "unpinned" | "cache_missing" | "hash_mismatch" | "missing"
    detail: str = ""
    sha256: str = ""
    fetched: str = ""
    kept_copy: bool = False
    # False for a repo-local citation (finding 25 Part 2); the templates use
    # this to decide whether the primary link goes upstream or to the
    # published copy under assets/ -- a repo path is not a site URL.
    remote: bool = True
    # Path to the published copy, relative to `assets/` (e.g.
    # "datasheets/<sha256>.pdf") -- set when the citation is kept AND
    # Project.publish_datasheets is on, and always for a local citation
    # (content-addressed under "citations/"); empty otherwise, which is also
    # how the rendered citation link knows to point upstream instead of to a
    # local copy.
    local_path: str = ""
    # The page `spec.section` resolved to in the lockfile (finding 23 Part 2),
    # as a string ready for the `#page=N` fragment; "" when the citation has no
    # `section:`, or when it has one with no resolved page (never fetched, or
    # resolution failed) -- which `verify()` reports, never silently.
    section_page: str = ""


@dataclass
class PartUsage:
    """Everything that names one exact part-number string -- indexed by the
    literal string, no normalization (docs/design/standard-library.md §10).
    `components` is every local item with a field literally named
    `part_number` (regardless of declared type or item type) holding this
    string; `citers` is every `(item, CitationStatus)` whose citation's own
    nested `part_number` matches. A part cited but never made into a
    component item has `components == []`; one made into a component but
    never cited has `citers == []`.
    """

    part_number: str
    components: list["Item"] = field(default_factory=list)
    citers: list[tuple["Item", CitationStatus]] = field(default_factory=list)

    @property
    def boards(self) -> list[str]:
        return sorted(
            {i.board for i in self.components if i.board}
            | {i.board for i, _status in self.citers if i.board}
        )

    @property
    def workspaces(self) -> list[str]:
        return sorted(
            {i.workspace for i in self.components if i.workspace}
            | {i.workspace for i, _status in self.citers if i.workspace}
        )


@dataclass
class CalcLine:
    """One line of a ```calc block, evaluated."""

    name: str
    expression: str
    result: str = ""        # formatted nominal, e.g. "0.298 W"
    bounds: str = ""        # formatted interval when the value has tolerance
    comment: str = ""
    error: str | None = None
    annotation: str = ""    # declared unit, e.g. "W" in `P_diss : W = ...`
    # Which spelling declared it: "|" for `P_diss = ... | W`, ":" for the
    # retired `P_diss : W = ...`. Renderers echo the author's own marker.
    unit_style: str = ":"
    # Absolute 1-indexed source line this assignment was written on, or None
    # when the owning item's body has no known position (see Item.body_line).
    # What lets an editor match a calc result to *its* line rather than the
    # first line that happens to share its name.
    line: int | None = None
    # Set when the right-hand side is a cross-item reference
    # (`V_in = DEC-PWR-001.V_in`): the reference text as authored. Renderers
    # show it in place of the raw expression so the table reads as the
    # dependency it is; "" for an ordinary expression.
    reference: str = ""
    # Set on a `source("path", "key")` line: the canonical cited path, the key,
    # and the value the lockfile pinned ("" when none resolved). What the
    # rendered row shows as its provenance badge (docs/design/calc-sources.md §6).
    source_path: str = ""
    source_key: str = ""
    source_locked: str = ""
    # Non-empty when the cited file no longer matches its pin: the loud
    # drift text (file, key, locked vs current value, the accept command).
    # Set by citations.verify(); the build keeps using `source_locked`.
    source_drift: str = ""
    # The owning block's fence name (`id="..."`, docs/design/named-calc-blocks.md
    # §3.6), or "" for an unnamed block. What lets a renderer caption and
    # anchor a named block's table -- and later `{{calcblock}}` pick its rows
    # -- without a second walk of the source. A label on the rendering, not a
    # scope: `env` and `origins` stay item-wide (§3.5).
    block: str = ""

    @property
    def display_expression(self) -> str:
        """The expression as a reader should see it: for a cross-item
        reference, the target's display half and the name, with the tool-
        maintained key half hidden (docs/design/keys.md §3 -- rendering never
        shows raw composite text). Ordinary expressions are unchanged."""
        if not self.reference:
            return self.expression
        target, _, name = self.reference.rpartition(".")
        return f"{target.partition('@')[0] or target}.{name}"


@dataclass
class Navi:
    """One hand-authored Navi marker scanned out of an item body (Navis
    design §3). A Navi is one closed, single-line `<!--navi:...-->` comment;
    the containing item is its source, so it carries no item reference.

    `key` is the marker's own 11-character identity -- "" for a keyless
    marker (for example, when mint refuses its source shape; §5/§7.2).
    `text` is the reminder, single line. `line_offset`
    is 0-indexed within `Item.body` (add `Item.body_line` for the absolute
    source line, the line-offset pattern calc diagnostics use).
    """

    text: str = ""
    key: str = ""
    line_offset: int = 0


@dataclass
class Item:
    id: str
    type: str
    # Opaque, immutable surrogate identity (docs/design/keys.md) -- "" until
    # `keys.mint_missing()` assigns one. Reserved like `id`/`former_ids`, never
    # a schema field a type can declare: identity must not be shadowable.
    key: str = ""
    fields: dict[str, Any] = field(default_factory=dict)
    body: str = ""
    # Raw target text exactly as authored/stored -- a bare display id, or,
    # once links.expand_missing() has run, a `DISPLAY-ID@key` composite
    # (docs/design/keys.md §3). This is what build.compute_hashes() and any
    # write-back reads; nothing that merely *traverses* the graph should
    # read it directly (see resolved_links below).
    links: dict[str, list[str]] = field(default_factory=dict)
    # Every link target's resolved reference: its display id when it has one,
    # otherwise its surrogate key. build.resolve_links() populates this once
    # per build from links above (build.resolve_link_target handles composites).
    # The reference is collision-free: display ids contain "-<digits>" and
    # keys never contain "-", so item_by_ref() can resolve either spelling.
    # Every graph consumer (blocked.py, blocks.py's cascade walker, coverage,
    # workspaces.py's cross-workspace lint, stub_tests.py, and render.py)
    # reads this, not raw links -- raw links can carry DISPLAY@key text.
    # Targets that fail to resolve or have a disallowed type are absent here,
    # exactly as resolve_links() already reports them.
    resolved_links: dict[str, list[str]] = field(default_factory=dict)
    # Inverse edges using the same resolved-reference representation as
    # resolved_links. This keeps an id-less entry reachable in both directions.
    backlinks: dict[str, list[str]] = field(default_factory=dict)
    source_file: str = ""
    source_line: int = 1
    # docs/design/file-splitting.md §1: for an item carried in a split chunk,
    # the project-relative path of the chunk-1 file (the logical file
    # identity) and the `part:` of this chunk's manifest; ""/0 for an item
    # in a not-split file. Entry order is manifest `part:` order, then file
    # order within a chunk (§4).
    logical_file: str = ""
    split_part: int = 0
    # Absolute 1-indexed line of body's own first line in source_file -- distinct
    # from source_line (the front-matter's), since calc diagnostics and the
    # editor extension need to point *inside* the body. None when body did not
    # come from a markdown file's own text (a list file's `body:` key has no
    # cheap per-line position without deeper YAML-loader surgery), in which case
    # calc line numbers fall back to source_line rather than guessing.
    body_line: int | None = None
    # Populated during build:
    calcs: list[CalcLine] = field(default_factory=list)
    # The item's Navis, scanned out of `body` by navis.scan() during build
    # (design §3). Deliberately not in build._hash_payload -- which reads
    # type/fields/links/body, never this -- so a scan-side change can never
    # move a content hash, seal, or history digest (§7).
    navis: list[Navi] = field(default_factory=list)
    checks: list[CheckResult] = field(default_factory=list)
    body_html: str = ""
    on_change_override: dict[str, Any] = field(default_factory=dict)  # item-level change policy
    calc_values: dict[str, str] = field(default_factory=dict)  # name -> formatted result
    prefix_hint: str = ""  # 'prefix:' override -- own key or file/block defaults:, used by the ID allocator
    # A bare-numeric `id:` value (finding 8 Part 1), e.g. "042" from a
    # *quoted* `id: "042"` -- unquoted is never trusted here (an unquoted
    # leading zero is octal in YAML: `id: 042` parses to 34, not 42; see
    # id_rejected below). `item.id` stays "" until `refdes id` expands this
    # into the full `<prefix>-<digits>` form and writes it back, in place.
    numeric_id_hint: str = ""
    # `id:` was an unquoted number (int/float) YAML may have already silently
    # mangled -- item.id is "" like a genuinely blank id, but this item must
    # never enter project.pending: it isn't safe for `refdes id` to allocate
    # into or expand, only for a human to fix by hand. The error is already
    # reported at parse time; this just keeps the allocator away from it.
    id_rejected: bool = False
    content_hash: str = ""  # over `invalidate` fields only; drives suspect links
    external: bool = False  # imported from another project: read-only here
    origin: str = ""        # name of the import it came from
    board_hint: str = ""    # explicit `board:` override, item value beats file defaults
    board: str = ""         # resolved board key; "" if boards: is unused or no match
    workspace_hint: str = ""  # explicit `workspace:` override, same precedence as board_hint
    workspace: str = ""       # resolved workspace key; "" if workspaces: is unused or no match
    citations: list[CitationStatus] = field(default_factory=list)  # populated during build
    # IDs this item replaces after a renumbering (finding 12) -- reserved like
    # `id:`/`board:`, not a schema field, so it works on any type. [[old_id]]
    # and a bare old_id in prose resolve to this item with a visible "formerly"
    # marker; see ids.collect_former_ids for collision handling and burning.
    former_ids: list[str] = field(default_factory=list)
    # Finding 6: field names whose value came from the file's defaults:
    # block rather than this item's own keys, and the source line of that
    # defaults: block -- so a validation failure on one of them can say so
    # and point there, instead of reporting it identically to a value the
    # item actually wrote itself. Empty/None when the item overrode every
    # inherited key, or the file has no defaults: at all.
    inherited_fields: frozenset[str] = field(default_factory=frozenset)
    defaults_line: int | None = None
    # Living notes H8: source lines of the rows of a field whose type is
    # `tasks`, captured in `_build_item` from parse's own `__line__` mapping
    # tagging (the project's existing position tracker -- this stores what
    # it already computes, it is not a second scanner). `{field name: one
    # line per row, 1-indexed, None where no line could be had}` -- a row
    # inherited from a `defaults:` block (already line-stripped before the
    # merge) or a malformed non-mapping row. Deliberately NOT inside
    # `fields`: `_strip_lines` exists precisely because a `__line__` key
    # left in a field value poisons the history digest, which hashes
    # `fields` verbatim -- and for a field in `invalidate` mode it would
    # poison the content hash too. The `tasks` field tagged here is
    # `timeline` mode, so only the digest half bites for it. Consumed only
    # by the `open_tasks` gate rule's offender, which points at the task
    # row it names; an item built without parse (an import) has none and
    # the offender falls back to the entry's own line.
    field_lines: dict[str, list[int | None]] = field(default_factory=dict)

    @property
    def title(self) -> str:
        # `summary` is what a log entry calls its one-line description, and `name`
        # what a component calls it. `text` stays in the chain for a hand-rolled
        # project schema still free to declare a field by that name (hardware@3
        # dropped it from requirement/bound, folding its role into body: below,
        # but this fallback chain is engine-level, not standard-specific).
        for key in ("title", "text", "summary", "name"):
            value = self.fields.get(key)
            if value:
                text = str(value).strip()
                return text if len(text) <= 90 else text[:87].rstrip() + "…"
        # A requirement/bound with no title: falls back here -- body is the
        # sentence itself once text: no longer exists to hold it (hardware@3).
        # `title`, when present, still wins above: a caption is meant to be
        # the short label, not competing with the full sentence for the slot.
        # Navis marker bytes are stripped first: the body render removes them
        # (docs/markdown.md, "the marker's bytes never appear in the rendered
        # HTML"), and the title is the body projected, so it must not be the
        # one place they reappear (run-14 F14-4). `strip_markers` returns the
        # *same* string object for a marker-free body, so a project with no
        # markers titles exactly as before. Deferred import: navis imports
        # this module for `Item`, so the cycle is broken at the call site.
        from . import navis as _navis
        if self.body:
            text = _navis.strip_markers(self.body).strip()
            if text:
                return text if len(text) <= 90 else text[:87].rstrip() + "…"
        return self.id

    @property
    def slug(self) -> str:
        # docs/design/threads.md §2: an item that will never get a display id
        # (a chain entry declaring `follows:` but no `id:`) still needs a page
        # filename -- its surrogate key, the one durable name it does have.
        return self.id.lower() if self.id else self.key

    def on_change_for(self, field_name: str, spec: ItemType, default: str) -> str:
        """Precedence: item override > schema field > project default."""
        override = (self.on_change_override or {}).get("fields", {}).get(field_name)
        if override in ON_CHANGE_MODES:
            return override
        whole = (
            self.on_change_override.get("mode")
            if isinstance(self.on_change_override, dict)
            else None
        )
        if whole in ON_CHANGE_MODES:
            return whole
        fs = spec.fields.get(field_name)
        if fs:
            return fs.on_change
        return default


def provisional_handle(item: Item) -> str:
    """A never-written, in-memory-only dict key for an item with no
    surrogate key yet (docs/design/threads.md §2) -- a keyless import from a
    pre-key artifact, a local item parsed before `keys.mint_missing()` runs
    (in particular anything under `--no-write`), or a permanently id-less
    chain entry before its first writable build.

    Prefixed with `~`, which is outside the key alphabet (`keys.ALPHABET`),
    so this can never collide with, or be mistaken for, a real minted key --
    Layer 1-3 key lint, `refdes keys adopt`, seals, baselines, and the board
    manifest all key off `item.key` (empty here), never off this handle, so
    none of them ever see it. Stable only for the lifetime of one parse: an
    item keeps this handle only until the next reparse after minting gives
    it a real key, and it is never persisted anywhere.
    """
    if item.origin:
        return f"~{item.origin}:{item.id}"
    return f"~{item.source_file}:{item.source_line}"


@dataclass
class Page:
    """A narrative markdown page: prose, not an item.

    Pages have no ID, no fields, no links, and no coverage. They exist because a
    project needs somewhere to put a board overview or a "how to read this" note
    that is not a requirement. They can reference items by ID and get the same
    hover previews as anywhere else.
    """

    slug: str
    title: str
    body: str
    source_file: str
    order: int = 100
    in_nav: bool = True
    board: str = ""  # optional `board:` tag; groups this page under that board's nav entry
    workspace: str = ""  # optional `workspace:` tag; groups this page under that workspace's nav entry
    body_html: str = ""
    headings: list[tuple[int, str, str]] = field(default_factory=list)  # level, text, anchor
    front_matter_lines: int = 0  # lines the front matter occupies in the file (0 if none/invalid)


@dataclass
class ImportSpec:
    name: str
    items_path: str
    version: str | None = None


@dataclass
class Coverage:
    """Five stages of 'done' (`open` plus four evidence lists) for one requirement or constraint."""

    item_id: str
    addressed_by: list[str] = field(default_factory=list)   # log entries
    claimed_by: list[str] = field(default_factory=list)     # decisions/components, not yet settled
    satisfied_by: list[str] = field(default_factory=list)   # decisions/components, settled
    verified_by: list[str] = field(default_factory=list)    # tests

    @property
    def stage(self) -> str:
        if self.verified_by:
            return "verified"
        if self.satisfied_by:
            return "satisfied"
        if self.claimed_by:
            return "claimed"
        if self.addressed_by:
            return "addressed"
        return "open"


@dataclass
class BlockedChain:
    """One direct `blocked_by:` edge, resolved to its structural root
    (docs/design/standard-library.md §9). The declared edge is direct; this
    is the transitive resolution -- naming the root cause, not just the
    nearest link in the chain, is the whole point of building this.

    `path` is the full walk from the declaring item to the root, both ends
    inclusive: `[item_id, ..., root_id]`. `len(path) == 2` for a direct
    block with no further chain of its own.
    """

    item_id: str
    path: list[str]
    root_id: str
    root_status: str | None
    # Whether path[1] (the *direct* target, not necessarily the root) has
    # reached a settled status while this edge is still declared -- a fact
    # about this one edge, independent of how deep the chain runs past it.
    stale: bool


#: The stem of the one sentence this codebase reports a refused write with.
#: Every site that tries a write and is stopped by the filesystem says it the
#: same way -- the load-time pair (`schema_json.write_schema`,
#: `revise._refuse_unwritable`) and the deeper build-time ones
#: (`seal.verify`, `boards.verify`) alike -- because a CI log filter is written
#: against the string, and two spellings of one condition is how a user grepping
#: for one misses the other (user-sim run 3, finding N2).
READ_ONLY_REFUSAL = "could not write this file (read-only tree?)"

#: The stem of the *other* shape, for a write the user explicitly asked for
#: (a baseline stamp, a history snapshot, a carried-forward seal, an id
#: write-back, an item-file rewrite). Those name the destination first and then
#: say what the refused write was for, because the user has to be told which
#: path would have held the thing they asked for -- `cli`'s stamp refusal,
#: `history._store_refusal`, `revise`'s two `Refused` sites.
#:
#: It is a separate stem from `READ_ONLY_REFUSAL` rather than a variant of it
#: because the two arrive in genuinely different places (a per-file diagnostic
#: vs. a command's own refusal line), but both carry `(read-only tree?)` for
#: the failures that could be one, and that is the substring a CI filter
#: matches on -- see docs/cli-reference.md#matching-a-read-only-refusal-in-a-log.
#: A refusal built *with* the failing `OSError` (see `destination_refusal`)
#: carries the operating system's own reason instead when the errno could not
#: be a read-only tree -- a full disk is not a tree that is read-only, and
#: claiming otherwise sends the user hunting for a permission (DIAG-WORD-008).
DESTINATION_REFUSAL = "cannot write {path} (read-only tree?)"

#: The errnos for which `(read-only tree?)` is a claim refdes is entitled to
#: make: the tree or filesystem refused the write itself.
READ_ONLY_ERRNOS = frozenset({errno.EACCES, errno.EPERM, errno.EROFS})


def could_be_read_only(exc: OSError) -> bool:
    """Whether `exc` is a write failure that a read-only tree could explain.

    ENOSPC says the disk is full, EIO says the device is failing, ENAMETOOLONG
    says the name is too long -- none of those is permission, and printing
    `(read-only tree?)` for them is the false hint this predicate exists to
    stop (DIAG-WORD-008: the real cause was confirmed by injecting
    `OSError(ENOSPC)` into `textio.atomic_write_text` on a writable tree).

    The errno, when there is one, is the specific fact and outranks the
    exception class: `PermissionError(ENOSPC, ...)` is a full disk wearing a
    permission label, and the class is only the label. The class decides only
    for an OSError built with no errno at all -- which is exactly the shape of
    `textio.atomic_write_text`'s read-only guards (`PermissionError("file is
    read-only: ...")`), so those keep the marker.
    """
    errno_value = getattr(exc, "errno", None)
    if errno_value is not None:
        return errno_value in READ_ONLY_ERRNOS
    return isinstance(exc, PermissionError)


def write_refusal_reason(exc: OSError) -> str:
    """The operating system's own reason for `exc`, the way `sources`,
    `citations` and `cli`'s site refusal already report it: `strerror` when
    the OSError carries one, the bare errno when it has an errno but no
    message, and the exception's own text -- its class name when it was built
    empty -- when it has neither, because an OSError built from a message
    alone has no errno to name and `OS error None` blames nothing."""
    reason = getattr(exc, "strerror", None)
    if reason:
        return reason
    errno_value = getattr(exc, "errno", None)
    if errno_value is not None:
        return f"OS error {errno_value}"
    return str(exc) or type(exc).__name__


def read_only_refusal(consequence: str = "") -> str:
    """`READ_ONLY_REFUSAL`, plus what the refused write was for.

    `consequence` is what the caller knows that this sentence does not: which
    record did not land, and what is therefore unprotected. Kept as a separate
    argument rather than baked into the stem so that a site with nothing to add
    gets the load-time wording byte for byte.
    """
    stem = READ_ONLY_REFUSAL if not consequence else f"{READ_ONLY_REFUSAL} -- {consequence}"
    return f"{stem}; run with --no-write to silence this"


def destination_refusal(path: str, consequence: str, cause: OSError | None = None) -> str:
    """`DESTINATION_REFUSAL` for `path`, plus what the refused write was for.

    The explicit-write counterpart to `read_only_refusal`: a load nobody asked
    for degrades, but a write somebody did ask for either happened or did not,
    and the report has to name the file that would have held it.

    Pass `cause` when the refusal is built from a caught `OSError`: the
    parenthetical then stays `(read-only tree?)` only while the failure could
    be one (see `could_be_read_only`), and becomes the operating system's own
    reason -- "(No space left on device)", not a permission hunt -- when it
    cannot. A caller with no exception in hand keeps the marker.
    """
    if cause is not None and not could_be_read_only(cause):
        stem = f"cannot write {path} ({write_refusal_reason(cause)})"
    else:
        stem = DESTINATION_REFUSAL.format(path=path)
    return f"{stem} -- {consequence}"


@dataclass
class LoadWrites:
    """What this run's own load wrote into the source tree, as a side effect
    of loading rather than as the command the user asked for (docs/design/
    keys.md §2): keys minted, and bare/stale reference texts rewritten into
    `DISPLAY-ID@key` composites -- link targets, `checks: against:`, cross-item
    calc references and anchored `follows:` edges, all counted together, plus
    images frozen to concrete project paths.

    Filled in by `loader.load_tree` and read by any command whose own verdict
    would otherwise contradict it -- `refdes id` answering "no items are
    missing an id" over files it just edited. Stays all-zero (and therefore
    falsy) when nothing was written, which is the steady state: `write=False`
    (`--no-write`/`--dry-run`) makes every one of those steps return nothing,
    so a reader gated on this prints nothing on a read-only run without having
    to know about the flag at all.

    The counts are of writes that *landed*. A filesystem that refuses one
    (a read-only checkout, a frozen CI tree) is reported in `blocked` instead,
    with a warning naming the file: counting a write that never happened would
    be the same dishonesty this struct exists to fix, pointed the other way.
    """

    minted_keys: int = 0
    #: Navi marker keys written into `<!--navi:...-->` markers by
    #: `navis.mint_keys()` (Navis design §5/§7.2) -- counted apart from
    #: `minted_keys` because they land in bodies (visible body edits), not
    #: in front matter.
    minted_navi_keys: int = 0
    #: Continuation display ids minted by `ids.mint_continuations()` during
    #: this load (docs/design/log-entry-ids.md §2): sequential ids for the
    #: `follows:`-declaring entries that used to be permanently id-less.
    #: Counted apart from `minted_keys` because they burn ledger numbers.
    minted_ids: int = 0
    rewritten_targets: int = 0
    rewritten_images: int = 0
    #: Project-relative paths this load tried to write and could not, in the
    #: order they were refused. `refdes check` reads it to keep its
    #: `.refdes/schema.json` trip-wire from saying "refreshed" about a file it
    #: failed to write.
    blocked: list[str] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(
            self.minted_keys
            or self.minted_navi_keys
            or self.minted_ids
            or self.rewritten_targets
            or self.rewritten_images
        )


# The trigger keys a split: entry (per-type default or per-file override)
# takes -- the one list shared by configcheck's validation and
# SplitTriggers.merge, so the two can never disagree about what a limit is.
SPLIT_TRIGGER_KEYS = ("max_entries", "max_lines", "date_span", "number_range")


@dataclass
class SplitTriggers:
    """One split-trigger set: a `split.by_default.<type>` or `split.files.<path>`
    entry of refdes-project.yaml (docs/design/file-splitting.md §2).

    Absent (None) means the trigger is off; `markers` is a bool because
    §7.4 makes the manual marker a per-file opt-in with a real default
    (off, so prose `---` rules stay literal).
    """

    max_entries: int | None = None
    max_lines: int | None = None
    date_span: str | None = None  # span token, e.g. "3mo" (dates.parse_span)
    number_range: int | None = None
    markers: bool = False

    def merge(self, over: SplitTriggers) -> SplitTriggers:
        """`self` with every key `over` sets replacing it -- the per-file
        override over the per-type default (§2's precedence), key by key."""
        kwargs = {}
        for key in SPLIT_TRIGGER_KEYS:
            value = getattr(over, key)
            kwargs[key] = value if value is not None else getattr(self, key)
        kwargs["markers"] = over.markers or self.markers
        return SplitTriggers(**kwargs)

    def active(self) -> bool:
        """Whether this set plans any cuts at all (markers alone counts)."""
        return any(
            getattr(self, key) is not None for key in SPLIT_TRIGGER_KEYS
        ) or self.markers


@dataclass
class SplitSettings:
    """The resolved `split:` block of refdes-project.yaml (§2).

    Default-empty: the default posture is "no splitting" -- adopting the
    feature never reorganizes a project that did not ask (§2).
    """

    by_default: dict[str, SplitTriggers] = field(default_factory=dict)
    files: dict[str, SplitTriggers] = field(default_factory=dict)

    def triggers_for(self, logical_rel: str, item_types: set[str]) -> SplitTriggers:
        """The effective triggers for one logical file: per-type defaults of
        the types present (most restrictive per key, so a mixed-type file
        honors its tightest declared limit), overridden per key by the
        `files.<path>` entry. `logical_rel` is the chunk-1 path, slash-form.
        """
        merged = SplitTriggers()
        for type_name in sorted(item_types):
            base = self.by_default.get(type_name)
            if base is not None:
                merged = merged.merge(base)
        over = self.files.get(logical_rel)
        if over is not None:
            merged = merged.merge(over)
        return merged

    def markers_enabled(self, logical_rel: str) -> bool:
        """§2: manual `split: true` markers are honored only where
        `files.<path>.markers` is on (off by default, everywhere)."""
        over = self.files.get(logical_rel)
        return bool(over and over.markers)


class SplitChunk(NamedTuple):
    """One chunk's `split:` manifest, as recognized by the parser
    (docs/design/file-splitting.md §1): md front-matter block, yaml
    tool-comment line. Registered on `Project.split_chunks`, keyed by the
    chunk's project-relative path, for the check cross-check and the
    split engine.

    `file` is the chunk-1 basename (the logical identity, §1); `part` is
    authoritative order, `of` the warn-only cross-check. `split_of` is the
    sha256 of the pre-split bytes every chunk of one split carries (§5).
    `manifest`/`preamble` record the byte lengths of every region the tool
    inserted at the chunk head -- the manifest region itself, and (md
    chunks 2..N: the copied defaults head; yaml chunks 2..N: the copied
    preamble) -- which is what makes the merge pure byte arithmetic (§5).
    """

    file: str
    part: int
    of: int
    split_of: str
    manifest: int = 0
    preamble: int = 0

    @property
    def logical_name(self) -> str:
        return self.file


@dataclass
class Project:
    title: str
    out_dir: str
    types: dict[str, ItemType]
    link_types: dict[str, LinkType]
    inverse_of: dict[str, str]
    default_on_change: str
    id_width: int
    id_ledger: str
    preferred_units: list[str]
    date_format: str
    unit_aliases: dict[str, str] = field(default_factory=dict)
    # `equations:` from refdes-project.yaml, keyed by name. Evaluation reads calc.EQUATIONS
    # (the live registry load_project installs); this is the loaded definition, for
    # anything that reports on the project's vocabulary.
    equations: dict[str, Equation] = field(default_factory=dict)
    # The `sets:` namespace as resolved base -> presets -> project.
    # `include:` is expanded into each type's `fields:` and popped, so this is
    # the only place the namespace survives resolution -- vocabulary.py reports
    # on it. Plain dicts, in refdes-schema.yaml's own shape.
    sets: dict[str, dict] = field(default_factory=dict)
    # Keyed by surrogate key (docs/design/threads.md §2) -- or, for an item
    # that has neither a key nor a display id yet (a keyless import, a
    # keyless local item under `--no-write`, or a permanently id-less chain
    # entry, §2's "pending vs. permanently id-less" rule), a provisional
    # in-memory handle from `provisional_handle()` below. That handle is
    # never written anywhere, never a valid key spelling, and never accepted
    # as a link target -- every consumer that treats a string as *the* key
    # reads `item.key` (empty for a provisional entry), never a dict key here.
    items: dict[str, Item] = field(default_factory=dict)
    # Whether coverage reports render a subtype's items under its parent's
    # section (docs/design/extends.md §4.1). `coverage.group_inherited` in
    # refdes-project.yaml; true by default for every project.
    group_inherited: bool = True
    # Display id -> the same dict key `items` uses for that item (surrogate
    # key or provisional handle). The reverse index a "look up by display id"
    # site uses (item_by_id() below); items itself is no longer keyed by
    # display id, so a lookup that means "the item people call REQ-001" must
    # go through this, not `items[...]` directly.
    items_by_id: dict[str, str] = field(default_factory=dict)
    pages: list[Page] = field(default_factory=list)
    # Project-relative paths of pages whose invalid front matter has already
    # been warned about this run. Pages load twice on a writable run (the
    # load's image-freeze step, then build() reloading to pick up its disk
    # rewrites), and pages._read_page guards the per-page
    # `invalid page front-matter:` warning on this so the double load is
    # not a double report. One Project is one run -- the set lives and dies
    # with it.
    front_matter_warned: set[str] = field(default_factory=set)
    pages_dir: str = "pages"
    nav_order: list[str] = field(default_factory=list)
    pending: list[Item] = field(default_factory=list)  # parsed but not yet allocated an id
    diagnostics: list[Diagnostic] = field(default_factory=list)
    root: str = "."
    version: str = ""
    imports: list[ImportSpec] = field(default_factory=list)
    # `imports.load_imports()` absorbs the pinned artifact once per parsed
    # project. The CLI needs imported keyed targets before source write-back
    # expands a bare link; build() shares that same loaded graph afterward.
    imports_loaded: bool = False
    # The source writes `load_tree` itself performed during this load -- see
    # `LoadWrites`. Empty (falsy) for a project that was loaded without any
    # incidental write, which is every steady-state run and every `--no-write`
    # one.
    load_writes: LoadWrites = field(default_factory=LoadWrites)
    # In-memory replacement source text, keyed by normalized absolute path
    # (`parse.overlay_key`). parse reads a listed file from here instead of
    # disk, and a listed path that does not exist yet still joins the source
    # set -- how the browser editor builds and validates a candidate edit
    # before anything is written (docs/design/browser-editor.md, Slice 0).
    # Empty for every ordinary command.
    source_overlay: dict[str, str] = field(default_factory=dict)
    # In-memory replacement for `.refdes/citations.yaml`: `citations.load_lockfile`
    # reads from here instead of disk, so the browser editor can build and
    # validate a candidate accept -- whose new `source()` line resolves against
    # the lockfile the accept is about to write -- before that lockfile exists
    # (docs/design/editor-source-picker.md §4). None for every ordinary command;
    # only `load_tree`/`load_readonly` set it, and only on a read-only load.
    lockfile_overlay: str | None = None
    # Project-relative paths of the item files whose parse reported a duplicate
    # mapping key -- `parse._report_duplicate_keys` fills this in, and
    # `revise.write_rewrites_verified` refuses to rewrite anything in these
    # files, so the evidence (and the hand edit that caused it) survives the
    # load instead of being normalised away by key minting and link expansion.
    # Empty for every project whose sources parse cleanly, which is every
    # ordinary one.
    duplicate_key_files: set[str] = field(default_factory=set)
    # Ids lost to an `id:` duplicate key, for whoever has to report what the
    # rest of the load then did with them: `parse._report_duplicate_keys`
    # records `{lost id: (surviving id, file of the duplicate)}` (only where
    # the two lines' values differ -- a repeat that agrees loses nothing), and
    # `links.warn_repointed_by_duplicate_key` uses it to name every file
    # whose composite references this load repointed at the surviving item
    # because of a collision. Empty for every project whose sources parse
    # cleanly.
    duplicate_id_losses: dict[str, tuple[str, str]] = field(default_factory=dict)
    coverage: dict[str, Coverage] = field(default_factory=dict)
    # Per-(item, board) coverage for the members of the groups named in a
    # board's `conforms_to:` -- {(item_id, board_name): Coverage}. Stays empty
    # for a project with no `conforms_to:` anywhere, which is what keeps such a
    # project's coverage output exactly as it was (finding 24).
    board_coverage: dict[tuple[str, str], Coverage] = field(default_factory=dict)
    blocked_chains: list[BlockedChain] = field(default_factory=list)
    # {name: preset_name} for every type/link_type any bundled preset at this
    # project's base@version declares, regardless of which presets are
    # currently selected -- lets an unknown-type/unknown-link diagnostic name
    # the specific preset a since-removed name used to come from
    # (docs/design/standard-library.md §8). Empty when standard: none.
    preset_provided_types: dict[str, str] = field(default_factory=dict)
    preset_provided_links: dict[str, str] = field(default_factory=dict)
    seal_violations: list[str] = field(default_factory=list)
    boards: dict[str, BoardSpec] = field(default_factory=dict)
    # (item_id, previous_board, current_board), for items whose board changed
    # since the last time `.refdes/boards.yaml` was written.
    board_moves: list[tuple[str, str, str]] = field(default_factory=list)
    workspaces: dict[str, WorkspaceSpec] = field(default_factory=dict)
    # Same shape as board_moves, for workspace membership -- recorded in the
    # same `.refdes/boards.yaml` manifest, under its own `workspaces:` key.
    workspace_moves: list[tuple[str, str, str]] = field(default_factory=list)
    # Every local file that must be copied into `_site/assets/`: source path
    # (project-root-relative) -> destination path (relative to assets/).
    # Populated by resolved local `<img>` references (hashed leaf filename,
    # docs/design/index-blocks.md §10) and by `site.assets:` directories
    # (identity mapping -- an author's own hand-typed href to one of those
    # files must keep working unrewritten, so those never hash). Keyed by
    # source so the same image referenced from many items/pages hashes once.
    assets: dict[str, str] = field(default_factory=dict)
    # site.assets:, confined to the project root and canonicalized at load
    # (schema._confined_asset_dirs); every asset walk reads this list and
    # re-checks each file's real path at walk time (build.walk_site_assets).
    asset_dirs: list[str] = field(default_factory=list)
    # Per-item image resolution results, recorded as a side effect of the
    # build's own `_process_images` pass (no second search, no new
    # evaluation): item id -> [{"src": as written, "ok": bool, "rel":
    # project-root-relative source path or None, "dest": assets/-relative
    # destination or None}]. The rendered HTML alone cannot say which
    # `<img>` failed -- an unresolved src passes the rewrite untouched --
    # so the preview decorator (docs/design/thread-workbench.md W2) reads
    # this instead of re-running the asset search.
    image_results: dict[str, list[dict]] = field(default_factory=dict)
    # Source paths this build's `_process_images` pass probed readable
    # (IMAGE-ASSET-007): fed by the digest read and by the probe on a
    # `site.assets:`-registered reference, so a file referenced from many
    # items costs one open per file, not one per reference, and
    # `check_registered_assets_readable` skips what the reference gate
    # already read.
    readable_probe: set[str] = field(default_factory=set)
    # Source paths this build refused as unreadable (IMAGE-ASSET-007),
    # keyed project-root-relative like `assets`: recorded by the reference
    # gate and by `check_registered_assets_readable` (whose probe is the
    # gate for a registered file no reference gates), so a referenced
    # unreadable file is reported once -- at the reference -- and the
    # registration check does not add the "remove it from site.assets:"
    # sentence an author of a live reference must not follow.
    unreadable_assets: set[str] = field(default_factory=set)
    # `site.theme:` -- the built-in theme this project selects -- and
    # `site.tokens:`, its own token overrides merged over that theme. Both are
    # validated at load by theme.py; `render_site` turns the merged overrides
    # into the generated `assets/theme.css`. `theme_tokens` is per palette --
    # `{"light": {...}, "dark": {...}}`, a flat `site: tokens:` pair landing
    # in both -- and load also contrast-checks the resolved palettes, warning
    # (never blocking) on any failing semantic pair. The default theme with no
    # overrides writes no file at all, which is what keeps an un-themed
    # project's output byte-identical to a pre-theming build.
    theme: str = "default"
    theme_tokens: dict[str, dict[str, str]] = field(default_factory=dict)
    # Figure id -> (owner label for a collision message, source file, source
    # line or None) -- one flat, project-wide namespace, the same posture
    # item ids already have (docs/design/index-blocks.md §9). Populated by
    # _apply_figure_attrs as each `{id="..."}` is seen; a second use of the
    # same id is a build error naming both locations.
    figures: dict[str, tuple[str, str, int | None]] = field(default_factory=dict)
    # Citation id -> (owning item id, source file, source line) -- the same
    # flat, project-wide namespace `figures` above already uses, minted from a
    # citation entry's own optional `id:` (finding 19 Part B). Populated by
    # build.validate_items as each entry is seen; a second use of the same id
    # is a build error naming both locations. Unlike a figure, a citation
    # always belongs to exactly one item and is never deferred to render time:
    # every citation is known from parsed data alone, before any body renders.
    citation_ids: dict[str, tuple[str, str, int | None]] = field(default_factory=dict)
    # Local datasheet copies to publish into the site: {dest path relative to
    # assets/ (flattened, e.g. "datasheets/<sha256>.pdf") -> absolute source
    # path in the local copies dir}. Populated by citations.verify() only when
    # publish_datasheets is on; copied by render.render_site(). Unlike `assets`
    # above, source and destination paths differ (flattened, not mirrored), so
    # this can't reuse that set.
    datasheet_assets: dict[str, str] = field(default_factory=dict)

    # refdes-project.yaml settings -- see schema.py's loader. Every default here
    # matches today's behaviour except `publish_datasheets` (see its own field)
    # and `sigfigs`/`baseline_identity`, which had no prior behaviour to match.
    sigfigs: int = 4
    # The resolved `split:` block of refdes-project.yaml (schema.py wires
    # it from configcheck's validation) -- docs/design/file-splitting.md §2.
    # Default-empty: adopting the feature never reorganizes a project that
    # did not ask.
    split: SplitSettings = field(default_factory=SplitSettings)
    # Every chunk's recognized manifest, keyed by the chunk's project-relative
    # path (`SplitChunk`). Filled by parse during `load_items`, cleared at the
    # start of every parse pass; empty for a project with no split files.
    split_chunks: dict[str, SplitChunk] = field(default_factory=dict)
    item_layout: str = "flat"  # "flat" | "workspace" -- see model.ITEM_LAYOUTS
    baseline_identity: str = "os_user"  # "os_user" | "git_identity"
    require_rejection_rationale: bool = True  # decision.rationale required_when toggle
    # Whether verify() copies local citation PDFs into _site/. Default false:
    # manufacturer datasheets are generally copyrighted, and publishing them is
    # a redistribution question a project must opt into, not one this tool
    # should decide by default -- a deliberate change from pre-config behaviour,
    # which copied unconditionally.
    publish_datasheets: bool = False
    # Finding 11: opt-in, following lint_tokens()'s own precedent -- an
    # "untagged item" lint fires on nothing (tags: is almost always set once
    # in a file's defaults: and inherited by everything in it), so the
    # signal that actually means something is an item with no tags: *of its
    # own*, which plenty of projects will reasonably not want the noise
    # from. Default false: tags: is optional by design
    # (sets.provenance, no required:), so this can't be an
    # unconditional check.
    lint_own_tags: bool = False
    release_gate: dict[str, dict[str, bool]] = field(default_factory=_default_release_gate)
    # Diagnostic level for an authored link crossing from one workspace into a
    # non-shared one (workspaces.py's cross-workspace lint). Configurable
    # because how strictly a project wants this enforced varies; defaults to
    # warning, not error, so adopting workspaces never breaks an existing build.
    cross_workspace_severity: str = WARNING
    # Old id -> current item id, one entry per declared `former_ids:` across
    # every local item. Populated by ids.collect_former_ids() (build.py calls
    # it early, before rendering); consulted by _linkify so [[old_id]] and a
    # bare old_id keep resolving after a renumbering, and by `refdes audit`.
    former_ids: dict[str, str] = field(default_factory=dict)
    # standard: {base, version} exactly as this load resolved it -- "" / None
    # when standard: none or absent. Distinct from `version` above (that's
    # site.version, this project's own document version) and from
    # lifecycle.Baseline.refdes_version (the tool's own version). Recorded so
    # a stamped baseline can carry its own standard.version forward (revise.py),
    # which nothing before this needed: no other reader of Project cared which
    # pinned version produced the types/link_types it already has in hand.
    standard_base: str = ""
    standard_version: int | None = None
    # Types this project's own `refdes-schema.yaml` opted back into
    # `sealing: build` over the standard's `sealing: history` -- sorted names,
    # empty for the overwhelming majority of projects. The resolved `types:`
    # cannot tell the two states apart (both read `sealing == 'build'`), and
    # the difference is a decision the author made in a file, so it is recorded
    # at the one moment both sides are in hand: `standards.build_sealing_optins`,
    # through `resolve_namespaces`. `check` and `build` say it out of that --
    # run-5 F3, where an overlay that changes what an edit to a log entry costs
    # reported nothing, and a forgotten overlay was indistinguishable from a
    # deliberate history-backed project.
    sealing_optins: list[str] = field(default_factory=list)

    @property
    def subtype_map(self) -> dict[str, set[str]]:
        """{parent: {child, ...}} over this project's `extends:` edges."""
        return build_subtype_map(self.types)

    def is_subtype(self, child: str, parent: str) -> bool:
        return is_subtype(child, parent, self.subtype_map)

    def accepts_type(self, actual: str, allowed: list[str]) -> bool:
        """Whether an item of type `actual` satisfies a link target list:
        an empty list is unrestricted, otherwise `actual` must be one of the
        named types or a subtype of one (docs/design/extends.md §3)."""
        if not allowed:
            return True
        sub = self.subtype_map
        return any(is_subtype(actual, name, sub) for name in allowed)

    @property
    def local_items(self) -> list[Item]:
        """Items authored here -- imports are read-only and not our problem."""
        return [i for i in self.items.values() if not i.external]

    def item_by_id(self, display_id: str) -> Item | None:
        """Look up an item by its *display* id -- never a surrogate key.

        `items` is keyed by surrogate key (or a provisional handle), so a
        site that means "the item people call REQ-001" resolves through
        `items_by_id` first. Returns None for an unknown, blank, or
        never-assigned display id, exactly as a plain dict `.get()` would.
        """
        key = self.items_by_id.get(display_id)
        return self.items.get(key) if key is not None else None

    def item_by_ref(self, ref: str) -> Item | None:
        """Look up a derived-link reference: display id first, then key.

        `resolved_links` and `backlinks` use this form so id-less entries
        remain graph nodes rather than collapsing to ``""``. The two forms
        cannot collide: display ids contain "-<digits>" and surrogate keys
        never contain "-".
        """
        if not ref:
            return None
        return self.item_by_id(ref) or self.items.get(ref)

    def add_item(self, item: Item, handle: str) -> str:
        """Add `item` to `items` under `handle`, without ever silently
        dropping another item that happens to compute the same handle.

        A hand-duplicated `key:` line (the exact corruption keys.validate()'s
        Layer 2 exists to catch) would otherwise collide two items on the
        same real key, and a plain dict assignment would silently keep only
        the second -- the first vanishes from `items.values()` before
        keys.validate() ever gets a chance to compare them and report it. On
        a genuine collision the second item is stored under a disambiguated
        handle instead (never a valid key spelling, never written anywhere),
        so both stay reachable and the Layer 2 diagnostic still fires.
        Returns the handle actually used.
        """
        if handle in self.items and self.items[handle] is not item:
            handle = f"{handle}!dup:{item.source_file}:{item.source_line}"
        self.items[handle] = item
        return handle

    def error(self, message: str, **kw: Any) -> None:
        self.diagnostics.append(Diagnostic(ERROR, message, **kw))

    def warn(self, message: str, **kw: Any) -> None:
        self.diagnostics.append(Diagnostic(WARNING, message, **kw))

    def info(self, message: str, **kw: Any) -> None:
        self.diagnostics.append(Diagnostic(INFO, message, **kw))

    @property
    def errors(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.level == ERROR]

    @property
    def warnings(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.level == WARNING]

    @property
    def infos(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.level == INFO]
