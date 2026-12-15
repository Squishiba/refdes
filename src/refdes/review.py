"""The LLM review workflow: a prompt template and a structured YAML importer.

The loop this module serves is: run ``refdes review template``, paste the
prompt (it carries the live item list) into Claude or any other LLM, get a
YAML block back, save it, and run ``refdes review import`` on it. The import
lands the review as one new ``log`` entry whose ``tasks:`` rows carry the
findings, so a review joins the thread the task pane and ``refdes thread``
already read.

Both entry points are plain functions over a loaded ``Project`` / a project
root, with no CLI and no HTTP in them, so ``cli.py`` and ``serve/api.py``'s
routes (``/api/review/template``, ``/api/review/import``) share one
implementation.

Identity comes from the modules that own it and nowhere else. The import path
is a thin re-implementation of ``serve.edit.create_item``'s locked create
sequence -- the same per-project write locks, the same destination planner
(``edit._resolve_destination``, which is where the file-level ``defaults:``
prefix that the id must number under comes from), the same
``ids.plan_new_id``/``ids.reserve_id`` ledger pair, the same ``keys.mint``
key, the same journal-and-atomic-write transaction, and the same
delta-diagnostic gate (all reused from ``serve.edit``) -- because
``create_item`` itself writes scalar fields only (a ``tasks:`` collection is
refused by its ``_creation_fields``), and a review *is* its tasks. What this
module adds on top of the scalar create is the ``tasks:`` block and the prose
body, emitted as block YAML.

``ReviewError`` collects every validation problem into ``errors`` so a caller
-- the CLI printing them, an HTTP route returning them -- shows the author
all of them at once, never one per round trip.
"""

from __future__ import annotations

import hashlib
import os
import re
from datetime import date, datetime

import yaml

from . import dates, ids, loader, textio
from .model import TASK_STATES, Item, Project
from .serve import edit as edit_mod

#: The severities a review task may carry. Task-row metadata the loader keeps
#: verbatim (extra row keys are not refused), so a project's own tooling can
#: sort findings by it; the vocabulary is fixed so an LLM's output is
#: checkable.
REVIEW_SEVERITIES = ("critical", "major", "minor", "nit", "question")

#: The item type a review imports as. `log` is the type that owns `tasks:` in
#: the bundled standards, and a review is a dated, authored narrative entry.
REVIEW_ITEM_TYPE = "log"

#: Top-level keys a review document may carry. Anything else is a refusal,
#: not a silent drop -- an LLM that invents a `findings:` key gets told,
#: loudly, because a dropped finding is the one failure mode of this loop
#: worth being strict about.
REVIEW_KEYS = ("summary", "author", "date", "status", "board", "workspace", "body", "tags", "tasks")

#: The keys one task row may carry. `id` is optional (auto-numbered when
#: omitted); the rest are what the task pane and `refdes thread` read, plus
#: the review metadata `severity`/`location`/`note`.
REVIEW_TASK_KEYS = ("id", "text", "state", "severity", "location", "note")

#: The item listing in a prompt is capped so a giant project cannot blow the
#: model's window; the note names how many were left out.
CONTEXT_ITEM_CAP = 80

#: A line that opens or closes a Markdown code fence: three backticks (plus
#: any leading spaces) with an optional info string and trailing space.
_FENCE_LINE_RE = re.compile(r"^ {0,3}(?:```|~~~)[ \t]*(?:[A-Za-z0-9._+-]*[ \t]*)?$", re.MULTILINE)


class ReviewError(ValueError):
    """Every validation problem with one review, collected together.

    ``errors`` is a list of complete, self-contained messages; ``str(err)``
    joins them, so a plain ``print`` shows the author all of them."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__("\n".join(self.errors))


# ------------------------------------------------------------------ template


def _context_lines(items: list[Item], cap: int = CONTEXT_ITEM_CAP) -> list[str]:
    """The scoped items as ``ID (type): title`` lines, capped, with a count
    note naming what was left out (the cap guards the model's window; it is
    never a silent truncation)."""
    lines = [f"{item.id} ({item.type}): {item.title}" for item in items[:cap]]
    extra = len(items) - cap
    if extra > 0:
        lines.append(f"... {extra} more item(s) not listed")
    return lines


def _skeleton_entry(
    project: Project, *, board: str | None, workspace: str | None, reviewer: str
) -> dict:
    entry: dict = {
        "summary": "One-line title for this review",
        "author": reviewer,
    }
    if board:
        entry["board"] = board
    if workspace:
        entry["workspace"] = workspace
    # A review is dated today, same as serve/edit's create_item; the
    # project's own clock is the authority, not the model's.
    entry["date"] = dates.format_date(date.today(), project.date_format)  # noqa: DTZ011
    entry["body"] = (
        "What was reviewed, in short, and the overall assessment.\n"
        "Reference items with [[ID]] so each finding points at a live item.\n"
    )
    entry["tags"] = ["review"]
    entry["tasks"] = [
        {
            "id": "T-1",
            "text": "What to fix, naming the item it concerns, e.g. [[LOG-001]].",
            "state": "open",
            "severity": "major",
            "location": "items/logs.md",
            "note": "Optional extra context for the fixer.",
        }
    ]
    return entry


def build_review_template(
    project: Project,
    *,
    board: str | None = None,
    workspace: str | None = None,
    reviewer: str = "claude",
) -> dict:
    """Everything needed to ask an LLM for a review of `project`.

    Validates `board`/`workspace` against the project's registries (an empty
    registry means the project does not use them, so the value is accepted
    and the loader's own board/workspace lint stays the authority), scopes
    the context listing to them, and returns:

    * ``prompt`` -- the copy-pasteable block: instructions, the field rules,
      and the live ``ID (type): title`` listing the model must cite,
    * ``yaml_skeleton`` -- a valid one-entry example of the shape
      :func:`parse_review_yaml` accepts,
    * the ``board``/``workspace`` echoes and the project's ``boards``/
      ``workspaces`` names (sorted),
    * ``item_count`` -- the number of in-scope items (the prompt lists at
      most ``CONTEXT_ITEM_CAP`` of them).
    """
    errors: list[str] = []
    if board and project.boards and board not in project.boards:
        known = ", ".join(sorted(project.boards))
        errors.append(f"unknown board {board!r}; this project declares: {known}")
    if workspace and project.workspaces and workspace not in project.workspaces:
        known = ", ".join(sorted(project.workspaces))
        errors.append(f"unknown workspace {workspace!r}; this project declares: {known}")
    if errors:
        raise ReviewError(errors)

    scoped = [
        item
        for item in project.local_items
        if (not board or item.board == board) and (not workspace or item.workspace == workspace)
    ]
    context = _context_lines(scoped)
    skeleton = yaml.safe_dump(
        _skeleton_entry(project, board=board, workspace=workspace, reviewer=reviewer),
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=76,
    )

    scope_words = []
    if board:
        scope_words.append(f"board {board}")
    if workspace:
        scope_words.append(f"workspace {workspace}")
    scope_note = f" (scoped to {' and '.join(scope_words)})" if scope_words else ""

    prompt = "\n".join(
        [
            (
                f"Review this refdes hardware-design project as {reviewer} "
                f"and reply with YAML only{scope_note}."
            ),
            "",
            (
                "Reply with exactly one YAML document -- no prose around it, no code fences -- "
                "in this shape (a skeleton to edit, not to copy blindly):"
            ),
            "",
            *[f"    {line}" if line else "" for line in skeleton.rstrip("\n").split("\n")],
            "",
            "Field rules:",
            "- summary: required, one line naming the review.",
            "- author: who wrote the review (your name).",
            "- date: YYYY-MM-DD, optional (defaults to today).",
            "- status: optional; a log status such as proposed, in_progress, accepted.",
            "- board / workspace: only if this project declares them and the review is scoped.",
            "- body: the narrative -- what was reviewed, what looks good, what worries you.",
            "- tags: optional list of strings.",
            "- tasks: required, non-empty; one row per finding. A row is:",
            "    id: T-1 (unique; omit and the importer numbers them T-1, T-2, ...),",
            "    text: the finding, in one imperative sentence,",
            f"    state: one of {' | '.join(TASK_STATES)} (open when omitted),",
            f"    severity: one of {' | '.join(REVIEW_SEVERITIES)} (optional),",
            "    location: the file/item the finding sits in (optional),",
            "    note: extra context (optional).",
            "- Cite project items as [[ID]] in text and body, using only ids from the list below.",
            "",
            f"Live items{scope_note}:",
            *context,
            "",
            "The project owner runs the review in with:",
            "    refdes review template [--board B] [--workspace W] [--reviewer NAME] [--json]",
            (
                "    refdes review import review.yaml [--board B] [--workspace W] [--dest PATH] "
                "[--dry-run] [--json]"
            ),
            "    cat review.yaml | refdes review import -   # YAML on stdin",
            "A bad review exits non-zero and prints every validation error.",
        ]
    )

    return {
        "prompt": prompt,
        "yaml_skeleton": skeleton,
        "board": board,
        "workspace": workspace,
        "boards": sorted(project.boards),
        "workspaces": sorted(project.workspaces),
        "item_count": len(scoped),
    }


# -------------------------------------------------------------------- parsing


def strip_markdown_fences(raw_text: str) -> str:
    """Strip a Markdown code fence that wraps the whole document.

    An LLM asked for YAML almost always answers with `` ```yaml ... ``` ``,
    and an LLM asked to stop doing it often does not. The fence is cosmetic,
    so it is removed here rather than made the author's problem -- but only
    when it *wraps* the document: a fence mid-document is content (a review
    body quoting YAML), and content is never eaten.
    """
    stripped = raw_text.strip()
    open_match = _FENCE_LINE_RE.match(stripped)
    if open_match is None:
        return raw_text
    rest = stripped[open_match.end() :].lstrip("\n")
    closers = list(_FENCE_LINE_RE.finditer(rest))
    if not closers:
        return raw_text
    last = closers[-1]
    if rest[last.end() :].strip():
        return raw_text
    return rest[: last.start()]


def parse_review_yaml(raw_text: str) -> dict:
    """Parse and validate one review document; return the normalized mapping.

    Accepts a single mapping (optionally wrapped in a Markdown code fence) or
    a one-element list holding it -- the shapes an LLM answers in. Every
    problem is collected into one :class:`ReviewError`: a document with three
    mistakes reports three errors, not one per round trip.

    Normalized keys: ``summary`` and ``tasks`` are always present; the
    optional keys (``author``, ``date``, ``status``, ``board``, ``workspace``,
    ``body``, ``tags``) appear only when the document carried them. A task
    row always carries ``id`` (auto-numbered ``T-1``-style when the document
    omitted it), ``text`` and ``state``; the optional ``severity``,
    ``location`` and ``note`` appear only when carried.
    """
    text = strip_markdown_fences(raw_text)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        problem = " ".join(str(exc).split())
        raise ReviewError([f"the review is not valid YAML: {problem}"]) from exc

    if isinstance(data, list):
        if len(data) != 1:
            raise ReviewError(
                [
                    (
                        f"a review given as a list must hold exactly one entry, not {len(data)} -- "
                        "import one review document per run"
                    )
                ]
            )
        data = data[0]
    if not isinstance(data, dict):
        raise ReviewError(
            [
                (
                    "a review must be a mapping with a summary: and a tasks: list "
                    f"(a {type(data).__name__} was loaded)"
                )
            ]
        )

    errors: list[str] = []
    for key in data:
        if key not in REVIEW_KEYS:
            errors.append(
                f"unknown key {key!r}: a review carries only {', '.join(REVIEW_KEYS)} "
                "(delete the key or fold its content into body:)"
            )

    summary = data.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        errors.append("summary: is required and must be a non-empty string")

    out: dict = {}
    for name in ("author", "status", "board", "workspace"):
        value = data.get(name)
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{name}: must be a non-empty string when present")
            continue
        out[name] = value.strip()
    if data.get("body") is not None:
        body = data["body"]
        if not isinstance(body, str) or not body.strip():
            errors.append("body: must be a non-empty string when present")
        else:
            out["body"] = body.strip("\n")

    if "date" in data and data["date"] is not None:
        raw_date = data["date"]
        if isinstance(raw_date, date) and not isinstance(raw_date, datetime):
            out["date"] = raw_date.isoformat()
        elif isinstance(raw_date, str) and raw_date.strip():
            normalized = _normalize_date(raw_date.strip())
            if normalized is None:
                errors.append(f"date: {raw_date!r} is not an ISO date (YYYY-MM-DD)")
            else:
                out["date"] = normalized
        else:
            errors.append(f"date: {dates.describe_value(raw_date)} is not a date")

    if "tags" in data and data["tags"] is not None:
        tags = data["tags"]
        if not isinstance(tags, list) or not all(
            isinstance(tag, str) and tag.strip() for tag in tags
        ):
            errors.append("tags: must be a list of non-empty strings")
        else:
            out["tags"] = [tag.strip() for tag in tags]

    if "tasks" not in data:
        errors.append("tasks: is required and must be a non-empty list of findings")
        raw_tasks = None
    else:
        raw_tasks = data["tasks"]
    tasks: list[dict] = []
    if raw_tasks is not None:
        if not isinstance(raw_tasks, list) or not raw_tasks:
            errors.append(
                "tasks: must be a non-empty list -- a review with no findings is not a review"
            )
        else:
            tasks, task_errors = _parse_tasks(raw_tasks)
            errors.extend(task_errors)

    if errors:
        raise ReviewError(errors)

    out["summary"] = summary.strip()
    out["tasks"] = tasks
    return out


def _normalize_date(value: str) -> str | None:
    """Accept the ISO shapes a model replies with and emit plain YYYY-MM-DD."""
    candidate = value.strip().replace("/", "-").replace(".", "-")
    try:
        return date.fromisoformat(candidate).isoformat()
    except ValueError:
        return None


def _parse_tasks(raw_tasks: list) -> tuple[list[dict], list[str]]:
    """Normalize the task rows and collect every row's problems.

    An invalid row is reported and dropped from the returned rows (the
    caller refuses the whole review on any error, so what comes back only
    matters when the list is empty of errors -- and then every row is
    valid). Auto-generated ids are numbered by position, and a collision
    with an explicit id on a later row is a refusal: the fold replaces
    whole task lists across a thread, so a row's id is its identity
    (living-notes §5) and two rows cannot share one.
    """
    tasks: list[dict] = []
    errors: list[str] = []
    seen: dict[str, int] = {}
    for index, row in enumerate(raw_tasks):
        where = f"tasks[{index}]"
        if not isinstance(row, dict):
            errors.append(
                f"{where}: {dates.describe_value(row)} is not a task -- a task is a mapping "
                "with a text: and a state: of open, done or dropped"
            )
            continue
        row_ok = True
        for key in row:
            if key not in REVIEW_TASK_KEYS:
                row_ok = False
                errors.append(
                    f"{where}: unknown key {key!r}: "
                    f"a task row carries only {', '.join(REVIEW_TASK_KEYS)}"
                )

        task: dict = {}

        text = row.get("text")
        if not isinstance(text, str) or not text.strip():
            row_ok = False
            errors.append(f"{where}.text: is required and must be a non-empty string")
        else:
            task["text"] = text.strip()

        raw_id = row.get("id")
        if raw_id is None:
            task_id = f"T-{index + 1}"
            explicit = False
        elif isinstance(raw_id, str) and raw_id.strip():
            task_id = raw_id.strip()
            explicit = True
        else:
            row_ok = False
            errors.append(f"{where}.id: must be a non-empty string when present")
            task_id = None
        if task_id is not None:
            first = seen.get(task_id)
            if first is not None:
                row_ok = False
                errors.append(
                    f"{where}.id: {task_id!r} is already used at tasks[{first}] "
                    "-- task ids must be unique within a review"
                )
            elif not explicit and any(t.get("id") == task_id for t in tasks):
                row_ok = False
                errors.append(
                    f"{where}.id: the generated id {task_id!r} collides with an explicit id "
                    "in this review -- give this row its own id"
                )
            else:
                seen[task_id] = index
                task["id"] = task_id

        state = row.get("state")
        if state is None:
            task["state"] = "open"
        elif state in TASK_STATES:
            task["state"] = state
        else:
            row_ok = False
            errors.append(
                f"{where}.state: {dates.describe_value(state)} is not one of "
                f"{', '.join(TASK_STATES)}"
            )

        severity = row.get("severity")
        if severity is not None:
            if severity in REVIEW_SEVERITIES:
                task["severity"] = severity
            else:
                row_ok = False
                errors.append(
                    f"{where}.severity: {dates.describe_value(severity)} is not one of "
                    f"{', '.join(REVIEW_SEVERITIES)}"
                )

        for name in ("location", "note"):
            value = row.get(name)
            if value is None:
                continue
            if not isinstance(value, str) or not value.strip():
                row_ok = False
                errors.append(f"{where}.{name}: must be a non-empty string when present")
            else:
                task[name] = value.strip()

        if row_ok:
            tasks.append(task)
    return tasks, errors


# --------------------------------------------------------------------- import


def import_review(
    project_root: str,
    raw_text: str,
    *,
    board: str | None = None,
    workspace: str | None = None,
    dest: str | None = None,
    dry_run: bool = False,
    config_path: str | None = None,
) -> dict:
    """Import one review document as a new ``log`` entry with its ``tasks:``.

    An explicit ``board``/``workspace`` argument overrides the document's own
    (the CLI flag wins over the YAML). ``dest`` is a project-relative
    destination under ``items/``; omitted, the destination is the one
    ``serve.edit.suggest_destination`` suggests for a log entry in scope.

    The write is ``serve.edit.create_item``'s transaction exactly -- the same
    in-process and cross-project locks, the same destination planner (so the
    destination file's own ``defaults:`` prefix decides the id series), the
    same id plan and reservation, the same minted surrogate key, the same
    journal + atomic write + destination-moved re-plan, and the same
    delta-diagnostic gate -- extended with the two things a scalar create
    cannot carry: a ``tasks:`` block and a prose body. Nothing is written
    unless the candidate project loads with no newly introduced error, so a
    review that would break ``refdes check`` is refused whole, with the
    gate's own diagnostics as the messages.

    With ``dry_run`` nothing touches disk (the ledger included) and the plan
    comes back: the id the import would mint, the destination, the summary,
    and the normalized tasks. A real import returns the id, the minted key,
    and the destination it landed in. Every problem -- validation, gate,
    lock, filesystem -- comes back as :class:`ReviewError` with all of it in
    ``errors``.
    """
    parsed = parse_review_yaml(raw_text)
    if board is not None:
        parsed["board"] = board
    if workspace is not None:
        parsed["workspace"] = workspace

    root = os.path.abspath(project_root)
    config = (
        os.path.abspath(config_path)
        if config_path
        else os.path.join(root, edit_mod.CONFIG_NAME)
    )

    if dry_run:
        # The plan is pure (`load_readonly` + `ids.plan_new_id`), so a dry
        # run takes no locks at all -- not even the lockfile's own byte.
        return _import_once(config, parsed, dest, True)

    with edit_mod.write_lock_for(root), edit_mod._disk_write_lock(root):
        attempts = max(1, edit_mod.CREATE_DESTINATION_ATTEMPTS)
        for attempt in range(attempts):
            try:
                return _import_once(config, parsed, dest, dry_run)
            except _DestinationMoved as moved:
                if attempt + 1 == attempts:
                    message = (
                        f"{moved.rel} kept changing while this review was being planned "
                        f"({attempts} attempts); nothing was written and no id was reserved "
                        "-- retry the import"
                    )
                    if moved.journal_warning:
                        message = f"{message}; {moved.journal_warning}"
                    raise ReviewError([message]) from None
    raise AssertionError("unreachable: the attempt loop returns or raises")  # pragma: no cover


class _DestinationMoved(Exception):
    """Private signal, mirroring ``edit._DestinationMoved``: the destination
    file's bytes moved between this import's plan and the replace's own read.
    Never escapes :func:`import_review` -- the loop above re-plans from a
    fresh load, and the final attempt turns it into a :class:`ReviewError`."""

    def __init__(self, rel: str, journal_warning: str = ""):
        self.rel = rel
        self.journal_warning = journal_warning
        super().__init__(rel)


def _review_fields(project: Project, spec, parsed: dict) -> tuple[dict, str, list[str]]:
    """The log entry's scalar fields, its prose body, and any problems.

    The scalar field rules follow ``create_item``'s own: a declared ``date``
    field the review left empty is today, spelled the project's way (so a
    review entry is dated like every entry created beside it), and nothing
    here validates the ``status`` value -- the schema is the authority, and
    the delta gate reports an undeclared status with the loader's own
    message."""
    errors: list[str] = []
    fields: dict = {"summary": parsed["summary"]}
    for name in ("author", "status", "board", "workspace"):
        if parsed.get(name):
            fields[name] = parsed[name]

    body = parsed.get("body", "")

    if parsed.get("date"):
        try:
            stamp = dates.parse_date(parsed["date"], project.date_format)
        except ValueError as exc:
            errors.append(f"date: {exc}")
            stamp = None
        if stamp is not None:
            fields["date"] = dates.format_date(stamp, project.date_format)
    else:
        fspec = spec.fields.get("date")
        if fspec is not None and fspec.type == "date":
            # Same as create_item's today-default for a required date field.
            fields["date"] = dates.format_date(date.today(), project.date_format)  # noqa: DTZ011

    tags = parsed.get("tags")
    if tags:
        if "tags" in spec.fields:
            fields["tags"] = tags
        else:
            # The type declares no tags field, and an unknown item key is a
            # load error the gate would refuse the whole review for. Tags
            # are metadata, not the review's content, so they fold into a
            # trailing body line -- lossless and visible, which is more than
            # dropping them is.
            line = "Tags: " + ", ".join(tags)
            body = f"{body}\n\n{line}" if body else line

    return fields, body, errors


def _import_once(config: str, parsed: dict, dest: str | None, dry_run: bool) -> dict:
    """One plan-and-write attempt (see :func:`import_review`'s loop)."""
    try:
        before = loader.load_readonly(config)
    except Exception as exc:
        raise ReviewError([f"the project did not load: {type(exc).__name__}: {exc}"]) from exc

    spec = before.types.get(REVIEW_ITEM_TYPE)
    if spec is None:
        declared = ", ".join(sorted(before.types)) or "no types at all"
        raise ReviewError(
            [
                (
                    f"no item type {REVIEW_ITEM_TYPE!r} in this project; it declares {declared} "
                    "-- a review imports as a log entry, so the project needs one"
                )
            ]
        )

    fields, body, errors = _review_fields(before, spec, parsed)
    if errors:
        raise ReviewError(errors)

    request = edit_mod.CreateRequest(
        who="review",
        type=REVIEW_ITEM_TYPE,
        fields=dict(fields),
        destination=dest,
    )
    rel, planned, reason = edit_mod._resolve_destination(before, request)
    if reason is not None:
        raise ReviewError([reason])

    # The destination's own `defaults.prefix` is the series this entry is
    # about to be numbered under -- `create_item`'s rule, kept identical so
    # `refdes review import` and `refdes id` never disagree about a file.
    dest_defaults = planned.get("defaults") or {}
    new_id, reason = ids.plan_new_id(
        before,
        REVIEW_ITEM_TYPE,
        prefix_hint=str(dest_defaults.get("prefix") or ""),
    )
    if reason is not None:
        raise ReviewError([reason])
    key = edit_mod._fresh_key(before)

    path = os.path.join(before.root, rel.replace("/", os.sep))
    text, original, planned_revision = _planned_text(
        planned, path, new_id, key, fields, body, parsed["tasks"]
    )

    try:
        after = loader.load_readonly(config, overlay={path: text})
    except Exception as exc:
        raise ReviewError(
            [f"the project did not load with the new entry: {type(exc).__name__}: {exc}"]
        ) from exc
    blocking = edit_mod._creation_blocking(before, after, new_id, key)
    if blocking:
        raise ReviewError([str(diagnostic) for diagnostic in blocking])

    summary = parsed["summary"]
    task_count = len(parsed["tasks"])
    if dry_run:
        return {
            "dry_run": True,
            "id": new_id,
            "destination": rel,
            "summary": summary,
            "task_count": task_count,
            "tasks": parsed["tasks"],
        }

    journal_rel = edit_mod._journal_relpath(before.root, path)
    payload = text.encode("utf-8")
    if journal_rel is not None:
        reason = edit_mod._journal_arm(before.root, journal_rel, original, payload)
        if reason is not None:
            raise ReviewError([reason])

    if planned["kind"] == "new-md":
        failure = edit_mod._atomic_create(path, payload)
    else:
        try:
            failure = edit_mod._atomic_replace(path, payload, planned_revision)
        except edit_mod._Moved:
            warning = edit_mod._journal_clear(before.root)
            raise _DestinationMoved(rel, warning or "") from None
    if failure is not None:
        warning = (
            edit_mod._journal_clear_after_failure(before.root, journal_rel, original)
            if journal_rel is not None
            else edit_mod._journal_clear(before.root)
        )
        raise ReviewError([failure if warning is None else f"{failure}; {warning}"])

    try:
        ids.reserve_id(before, new_id)
    except OSError as exc:
        if edit_mod._rollback(path, original):
            warning = edit_mod._journal_clear(before.root)
            reason = (
                f"the id ledger could not be written ({exc}); {rel} was rolled back "
                f"and {new_id} was not reserved"
            )
            raise ReviewError([reason if warning is None else f"{reason}; {warning}"]) from exc
        raise ReviewError(
            [
                (
                    f"the id ledger could not be written ({exc}); {new_id} was not reserved, "
                    f"and {rel} could not be restored: the entry's bytes were not rolled back, "
                    "and the editor transaction journal is kept: run 'refdes recover' to "
                    f"restore {rel}"
                )
            ]
        ) from exc

    journal_warning = edit_mod._journal_clear(before.root)
    result = {
        "dry_run": False,
        "id": new_id,
        "key": key,
        "destination": rel,
        "summary": summary,
        "task_count": task_count,
    }
    if journal_warning:
        result["journal_warning"] = journal_warning
    return result


def _planned_text(
    planned: dict,
    path: str,
    new_id: str,
    key: str,
    fields: dict,
    body: str,
    tasks: list[dict],
) -> tuple[str, bytes | None, str]:
    """The candidate file's full text, its original bytes (None for a new
    file), and the revision of those bytes. The three destination shapes and
    the append-only fidelity contract are ``edit._resolve_destination``'s;
    only the block being appended is this module's, and every existing byte
    stays exactly where it was."""
    entry: dict = {"id": new_id, "key": key}
    if planned["kind"] in ("new-md", "append-md") or planned.get("type") != REVIEW_ITEM_TYPE:
        entry["type"] = REVIEW_ITEM_TYPE
    for name in ("board", "workspace", "date", "summary", "author", "status", "tags"):
        if name in fields:
            entry[name] = fields[name]
    entry["tasks"] = tasks

    if planned["kind"] == "append-yaml":
        if body:
            entry["body"] = body
        raw = _read_bytes(path)
        text = raw.decode("utf-8")
        eol = textio.append_ending(text)
        ind = planned["indent"]
        dumped = _dump([entry], indent=2)
        block = "".join(f"{ind}{line}\n" if line.strip() else "\n" for line in dumped.splitlines())
        head = "" if text.endswith("\n") else eol
        return text + head + block, raw, _revision(raw)

    front = _dump(entry).rstrip("\n")
    if planned["kind"] == "new-md":
        text = "---\n" + front + "\n---\n" + _prose(body)
        return text, None, _revision(b"")

    raw = _read_bytes(path)
    text = raw.decode("utf-8")
    eol = textio.append_ending(text)
    block = eol.join(["---", *front.split("\n"), "---", ""])
    head = "" if text.endswith("\n") else eol
    return text + head + block + _prose(body), raw, _revision(raw)


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def _revision(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _dump(data, indent: int = 2) -> str:
    """One mapping (or one-element list) as block YAML, multi-line strings
    as literal blocks -- the spelling a human edits next is the spelling a
    project's own log files use."""
    return yaml.dump(
        data,
        Dumper=_BlockDumper,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=4096,
        indent=indent,
    )


def _prose(body: str) -> str:
    if not body:
        return ""
    return body.rstrip("\n") + "\n"


class _BlockDumper(yaml.SafeDumper):
    """SafeDumper with multi-line strings emitted as literal blocks, so an
    imported review body lands as readable ``|``-style YAML rather than one
    escaped ``\\n``-joined line."""

    def represent_str(self, data: str):
        style = "|" if "\n" in data else None
        return self.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_BlockDumper.add_representer(str, _BlockDumper.represent_str)
