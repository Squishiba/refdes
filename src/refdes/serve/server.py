"""The stdlib HTTP server behind `refdes serve`.

Routing, in order of what a request must clear:

1. `Host` must be an accepted loopback host:port -- before anything else, so a
   DNS-rebinding request reveals nothing, not even a 404 shape;
2. `/api/*` needs the launch token in `X-Refdes-Token` (reads too); a POST also
   needs a matching `Origin`, an accepted content type (`application/json`, or
   `application/octet-stream` on the one upload route `/api/assets`), and a
   bounded body -- 1 MiB for JSON, the larger `MAX_ASSET_BYTES` for uploads;
   both bounds are on the header, checked before any byte is read;
3. every other surface (`/preview/`, `/edit/`) needs the session cookie, which
   only the launch URL (`/?token=...`) sets -- `SameSite=Strict`, `HttpOnly`,
   then a redirect that strips the token from the address bar.

No endpoint takes a filesystem path from the client. Preview and static files
are found by segment-checked lookup below fixed roots only.
"""

from __future__ import annotations

import contextlib
import errno
import html as html_mod
import json
import mimetypes
import os
import re
import signal
import socket
import stat
import tempfile
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlencode, urlsplit

from .. import calc, render, task_pane
from ..build import INLINE_VALUE_RE, image_src_from_html
from . import api, edit, security
from .preview import PreviewManager
from .state import Poller, ProjectState
from .upload import MAX_ASSET_BYTES

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
MAX_BODY_BYTES = 1024 * 1024
# The bounds of the lingering close in `_Server.shutdown_request`: after a
# refusal is sent, the socket's write half is closed (FIN) and the client's
# still-arriving body is read-and-discarded for at most LINGER_SECONDS and
# LINGER_BYTES, so the close is clean (FIN) rather than a reset (RST).
LINGER_SECONDS = 0.25
LINGER_BYTES = 2 * MAX_BODY_BYTES
# The upload cap is `MAX_ASSET_BYTES` (imported above, defined in `upload.py`):
# deliberately its own, larger number than MAX_BODY_BYTES, because a full-page
# schematic screenshot clears 1 MiB routinely and raising the shared JSON cap for
# images would raise it for everything. Like MAX_BODY_BYTES it is checked against
# Content-Length before a byte is read; `store_asset` then checks the bytes it is
# handed, so a lying Content-Length buys neither an unbounded read nor an
# oversized write (design §6).
_STATIC_TYPES = {
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".svg": "image/svg+xml",
}
_BAR_HEAD = '<link rel="stylesheet" href="/edit/static/bar.css">'


def _reload_probe(token: str, serial: int) -> str:
    """The W1 auto-reload probe (docs/design/thread-workbench.md): the serial
    of the snapshot being served, the launch token (the same meta the editor
    shell carries -- the page is already cookie-gated on that token), and the
    module that polls /api/revision and reloads when the serial moves. Like
    the toolbar, this lives only in the HTTP response, never in the rendered
    files."""
    return (
        f'<meta name="refdes-token" content="{html_mod.escape(token, quote=True)}">'
        f'<meta name="refdes-serial" content="{int(serial)}">'
        '<script type="module" src="/edit/static/preview.js"></script>'
    )


_IMG_TAG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_SRC_ATTR_RE = re.compile(r'\bsrc="([^"]*)"', re.IGNORECASE)
# The content-hash segment `_hashed_leaf` appends: 16 hex digits before the
# extension of the assets/-relative destination.
_HASH_LEAF_RE = re.compile(r"\.([0-9a-f]{16})\.[^.]+$")


def _decorate_images(page: str, project, item) -> str:
    """Thread workbench W2 (D2): image provenance on the previewed item's own
    `<img>` tags, from the results `build._process_images` already recorded.
    A resolved image gets its source path and content hash as hover-visible
    attributes; one the build could not resolve (missing or ambiguous) gets a
    visible inline marker instead of rendering as a silent broken image
    (docs/design/thread-workbench.md §1, "Images are queries, not paths").
    Response-only, like the toolbar: the generation on disk stays the
    published page. Nothing here resolves anything -- it reads what the
    build decided."""
    results = project.image_results.get(item.id)
    if not results:
        return page
    provenance = {}
    failed = set()
    for r in results:
        if r["ok"]:
            provenance["assets/" + r["dest"]] = r["rel"]
        else:
            failed.add(r["src"])

    def swap(match: re.Match) -> str:
        tag = match.group(0)
        src_attr = _SRC_ATTR_RE.search(tag)
        if src_attr is None:
            return tag
        # The page carries the escaped spelling; `image_results` records the
        # canonical token spelling (`build._process_images`) -- canonicalise
        # before comparing, or an `a&b.png` src matches neither side.
        src = image_src_from_html(src_attr.group(1))
        if src in failed:
            return tag + (
                '<span class="refdes-squiggle bad mono small">'
                f"refdes: image {html_mod.escape(repr(src), quote=False)} did not resolve"
                " — see the Diagnostics panel</span>"
            )
        rel = provenance.get(src)
        if rel is None:
            return tag
        digest = _HASH_LEAF_RE.search(src.rpartition("/")[2])
        shown = f"{rel} · {digest.group(1)}" if digest else rel
        attrs = (
            f' data-refdes-src="{html_mod.escape(rel, quote=True)}"'
            f' title="{html_mod.escape(shown, quote=True)}"'
        )
        end = src_attr.end()
        return tag[:end] + attrs + tag[end:]

    return _IMG_TAG_RE.sub(swap, page)


_CODE_ELEM_RE = re.compile(r"<code\b[^>]*>.*?</code>", re.DOTALL)
_PRE_REGION_RE = re.compile(r"<pre\b[\s\S]*?</pre>", re.IGNORECASE)
_CALC_TABLE_RE = re.compile(r'<table class="calc"[\s\S]*?</table>', re.IGNORECASE)


def _esc_code(text: str) -> str:
    # What markdown-it leaves inside an inline code span: only these three
    # characters are escaped there, so this is the comparison the W3 walk needs.
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _diagnostics_panel(project, item) -> str:
    """Thread workbench W2 (D3): this item's own build diagnostics, rendered
    in the response of its preview page. Filtered to the item by id or by its
    own source file -- the same file:line-shaped data `refdes build` prints
    and the index page lists, in the index page's own markup
    (`templates/index.html.j2`). Response-only decoration like everything
    else here."""
    diags = [
        d
        for d in project.diagnostics
        if d.item_id == item.id or (d.file and d.file == item.source_file)
    ]
    if not diags:
        return ""
    lis = "".join(
        f'<li class="{"bad" if d.level == "error" else "warn"}">'
        f"{html_mod.escape(d.level)} — {html_mod.escape(d.where)}"
        + (f" [{html_mod.escape(d.item_id)}]" if d.item_id else "")
        + f": {html_mod.escape(d.message)}</li>"
        for d in diags
    )
    return (
        '<section class="refdes-diags panel">'
        "<h2>Diagnostics for this item</h2>"
        f'<ul class="tight mono small">{lis}</ul>'
        "</section>"
    )


# The W3 toggle: one button per calc table, shown only when the page carries
# at least one value attribution. `preview.js` flips `refdes-values-off` on
# the root element; `bar.css` does the hiding. No semantics -- the badge
# content was decided by the build; the toggle only flips visibility.
_VALUES_TOGGLE = (
    '<button type="button" class="refdes-values-toggle" aria-pressed="true">'
    "values</button>"
)


def _add_values_toggle(page: str) -> str:
    out = []
    last = 0
    for match in _CALC_TABLE_RE.finditer(page):
        out.append(page[last : match.start()])
        table = match.group(0)
        if 'class="calc-caption"' in table:
            table = table.replace("</caption>", _VALUES_TOGGLE + "</caption>", 1)
        else:
            open_end = table.index(">") + 1
            caption = '<caption class="calc-caption refdes-only">' + _VALUES_TOGGLE + "</caption>"
            table = table[:open_end] + caption + table[open_end:]
        out.append(table)
        last = match.end()
    out.append(page[last:])
    return "".join(out)


def _decorate_calc_values(page: str, item) -> str:
    """Thread workbench W3 (D1, docs/design/thread-workbench.md §7.1): the
    published page already renders every `{{name}}` prose reference as its
    evaluated value -- as a bare <code> span with the name destroyed. The
    pane puts the name back beside the value (D1's "name as attribution"),
    plus the owning block's name for free from `CalcLine.block`
    (docs/design/named-calc-blocks.md §5.5). Response-only like every other
    decoration here; the values come from `item.calc_values`, the strings
    the build already formatted -- nothing is evaluated or re-evaluated.

    Identification is a parallel walk, not a guess: the build substituted
    INLINE_VALUE_RE over the body in document order, so the k-th surviving
    reference's value is the k-th matching <code> element in the page. The
    walk only advances on an exact text match, so an author's own code span
    (any text that is not the current expected value) is left untouched.
    `{{name | unit}}` references are deliberately skipped: their rendered
    text is a build-time conversion stored nowhere, and recomputing it would
    be re-evaluation. A code span whose text coincides with the current
    expected value can be decorated; the attribution it shows is still a
    real build fact."""
    body = calc.CALC_BLOCK_RE.sub("", item.body)
    refs = [
        m.group(1)
        for m in INLINE_VALUE_RE.finditer(body)
        if not (m.group(2) or "").strip() and m.group(1) in item.calc_values
    ]
    if not refs:
        return page
    blocks = {}
    for line in item.calcs:
        blocks.setdefault(line.name, line.block)
    pre_regions = [m.span() for m in _PRE_REGION_RE.finditer(page)]
    cursor = [0]
    decorated = [0]

    def swap(match: re.Match) -> str:
        i = cursor[0]
        if i >= len(refs):
            return match.group(0)
        name = refs[i]
        tag = match.group(0)
        open_end = tag.index(">") + 1
        inner = tag[open_end:-len("</code>")]
        if inner != _esc_code(item.calc_values[name]):
            return tag
        cursor[0] += 1
        decorated[0] += 1
        block = blocks.get(name, "")
        title = f"{name} = {item.calc_values[name]}"
        if block:
            title += f" (block: {block})"
        attrs = (
            f' data-refdes-calc="{html_mod.escape(name, quote=True)}"'
            f' title="{html_mod.escape(title, quote=True)}"'
        )
        badge = ""
        if not any(start <= match.start() < end for start, end in pre_regions):
            label = f"{name} · {block}" if block else name
            badge = f'<span class="refdes-calc-attr">{html_mod.escape(label)}</span>'
        return tag[: open_end - 1] + attrs + ">" + tag[open_end:] + badge

    page = _CODE_ELEM_RE.sub(swap, page)
    if decorated[0]:
        page = _add_values_toggle(page)
    return page


#: W5b.3 (docs/design/thread-workbench-w5b-plan.md §4, gates Q9/Q6/Q4): the
#: tick module's tag, response-only like the reload probe, and the span of
#: the pane's own markup (the toggle item.html.j2 emits, through the pane's
#: `</aside>`), which the decoration replaces wholesale. A preview page's
#: pane markup has exactly one `</aside>` (no nested asides), so the
#: non-greedy span is exactly the pane.
_TICKS_TAG = '<script type="module" src="/edit/static/taskpane-ticks.js"></script>'
_TICKS_STYLE_START = "<style>"
_TICKS_STYLE_END = "</style>"
_HEAD_END_RE = re.compile(r"</head>", re.IGNORECASE)
_BODY_END_RE = re.compile(r"</body>", re.IGNORECASE)
_PANE_SPAN_RE = re.compile(
    r'<button type="button" class="refdes-taskpane-toggle".*?</aside>', re.DOTALL
)


def _pane_save_context(project, pane, hashes: dict[str, str]) -> None:
    """Thread workbench W5b.4a: name each tip panel's save identity, in the
    interactive (response-only) pane model.

    `tip_key` is the tip item's artifact key (docs/design/keys.md): stable
    across renames, which the panel's display id (`data-refdes-tip`) is not
    -- a draft that outlives a reload must name the thread by the key.
    `tip_revision` is the tip's source file hash recorded in the SNAPSHOT
    this page's rows were built from (`state.content_hashes`: the same
    sha256 spelling `edit.file_revision` uses), NOT a disk read at response
    time. The rows and the revision must describe the same bytes: a disk
    read at render time pairs a fresh revision with rows folded from the
    previous snapshot, so an external edit that changes a task lets an
    author draft against the old list and save against the new bytes with
    no Conflict (tests/test_task_pane_stale_revision.py). The endpoint
    compares sha256 of the file `_item_path` gives for the tip, so naming
    the snapshot's hash of that same file keeps markup and save honest: a
    page built from old bytes names the old revision, and the save against
    it is a Conflict; the poller's rebuild restores the fresh pair.

    A tip with no key (no composite for the save's `follows:`), one with no
    display id (F16-2's half: the snapshot's tip carries no id, so the pane
    labels it by key; docs/design/log-entry-ids.md §2 minted that id inside
    the continue transaction, so the gate is satisfiable from the snapshot
    that carries the mint), one whose file escapes the root, one whose file
    is unreadable, or one the snapshot never hashed, names no context: a
    panel naming a save the endpoint refuses is the UI lying. The template
    renders the attributes only for a tab carrying `tip_key`, and the build's
    model never sets one -- the built page stays byte-identical (R3/Q9)."""
    by_label = {}
    for candidate in project.items.values():
        by_label.setdefault(task_pane.label(candidate), candidate)
    for tab in pane["tabs"]:
        tip = by_label.get(tab["tip"])
        if tip is None or not tip.key or not tip.id:
            continue
        path = edit._item_path(project, tip)
        revision = ""
        if path is not None:
            rel = os.path.relpath(path, project.root).replace("\\", "/")
            revision = hashes.get(rel, "")
        if revision:
            tab["tip_key"] = tip.key
            tab["tip_revision"] = revision


def _decorate_task_ticks(page: str, project, item, hashes: dict[str, str]) -> str:
    """Thread workbench W5b.3: the pane's tick checkboxes, in the preview
    response only. `hashes` is the snapshot's per-file content hash (the
    bytes this page's model was built from), which names each panel's save
    revision -- never a disk read at response time. The pane model is
    rebuilt from the projection with
    `interactive=True` (the pane is a pure client of it -- the same call
    render.py makes per site, per page here) and, when it has a declared
    task list to tick, the pane's markup is re-rendered from the pane's own
    template with that model and swapped into the response; the tag of the
    module behind the ticks rides to `</head>` beside the probe. The file on
    disk in the preview generation is the page build wrote -- R3's
    byte-identical pair, and the read-only site Q9 keeps.

    No pane, no declared list, nothing to tick: the page is returned
    untouched, module tag and all. An empty checkbox row would name a list
    the fold refused (tests/test_task_pane_ticks.py), and a write-capable
    module on a page with no control is code shipping a verb no markup
    uses."""
    panes = task_pane.panes_by_entry(task_pane.thread_views(project), interactive=True)
    pane = panes.get(task_pane.label(item))
    if pane is None:
        return page
    if not any(row["tick"] for tab in pane["tabs"] for row in tab["tasks"]["rows"]):
        return page
    # W5b.4a: after the gate -- a pane with no tickable row has no save to
    # name, and pays for no file hashes.
    _pane_save_context(project, pane, hashes)
    swapped, spans = _PANE_SPAN_RE.subn(
        lambda _match: render.render_taskpane_fragment(pane), page, count=1
    )
    if not spans:
        return page
    head_extra = (
        _TICKS_STYLE_START
        + render.preview_taskpane_css()
        + _TICKS_STYLE_END
        + _TICKS_TAG
    )
    head_matches = list(_HEAD_END_RE.finditer(swapped))
    if not head_matches:
        return swapped + head_extra
    head_at = head_matches[-1].start()
    return swapped[:head_at] + head_extra + swapped[head_at:]


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # SO_REUSEADDR (the stdlib HTTPServer default) on POSIX only, so a
    # relaunch of your own --port wins the port back while the previous
    # launch's accepted sockets are still finishing their close: without it
    # a socket lingering in TIME_WAIT on 127.0.0.1:<port> wedges the restart
    # for its whole lifetime (up to a minute) with `Address already in use`.
    # It is not a licence to share a port: on Linux a listener that is live
    # still answers bind with EADDRINUSE, so the busy-port refusal stands.
    # On Windows SO_REUSEADDR means bind-over-anyone -- a hijack -- so the
    # strictness stays there (see also the Windows carve-outs in
    # write_launch_file and sigterm_is_deliverable).
    allow_reuse_address = os.name != "nt"
    app: EditorApp

    def shutdown_request(self, request):
        """Close the connection the way the stdlib does, minus the reset.

        Every refusal in `_Handler` is decided on the request line and
        headers -- the 405 for PUT/DELETE/PATCH, the 403 host/origin/token,
        411, 413, 415 -- so the body is never read, and the response is
        HTTP/1.0 close-after-response. The stdlib's close then lands while
        the client is still writing: a socket closed with unread data in
        its receive buffer sends RST, not FIN, and a Windows client
        discards the response bytes it had already buffered on the abort,
        raising WinError 10053/10054 in place of the 4xx (the recurring
        windows-latest flake; diagnosis in in-prog-logs/winflake-diagnosis.md,
        mechanism reproducible on Linux in tests/test_serve_early_refusal.py).

        `shutdown_request` runs after `finish()` flushed the response, so
        saying goodbye here covers every early refusal from one place: FIN
        first, then let the in-flight body drain, then close as the stdlib
        would. The bounds keep the documented size gate intact -- at most
        LINGER_BYTES read-and-discarded for at most LINGER_SECONDS, so a
        client still cannot make `refdes serve` buffer an oversized request
        (the 413 gate itself stays where it is, on the header, before any
        body byte is read).
        """
        try:
            request.shutdown(socket.SHUT_WR)
        except OSError:
            pass  # already gone: nothing to flush, close as-is
        deadline = time.monotonic() + LINGER_SECONDS
        drained = 0
        try:
            while drained < LINGER_BYTES:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                request.settimeout(remaining)
                chunk = request.recv(65536)
                if not chunk:
                    break  # FIN: the client finished writing
                drained += len(chunk)
        except OSError:
            pass  # aborted or timed out mid-drain: a reset here is the client's
        self.close_request(request)


class ServeStartupError(RuntimeError):
    """`refdes serve` could not start as asked: the `--port` it was given is not
    free, or its `--token-file` cannot be written. `cmd_serve` turns it into one
    `error:` line and exit 2 -- a startup refusal is a usage problem, not a
    project error, and never a traceback."""


def _bind_failure_message(port: int, exc: OSError) -> str:
    """One line naming the port, why it could not be bound, and what to do.

    `allow_reuse_address` is True on POSIX (see `_Server`), so an EADDRINUSE
    there means a live holder; on Windows it stays False, so a port a launch
    gave up moments ago can still report busy while its accepted sockets
    finish closing, and the message says so. Saying that beats letting
    `Address already in use` read as a crash.
    """
    reason = exc.strerror or str(exc)
    if exc.errno == errno.EACCES:
        reason = f"{reason} (ports below 1024 need elevated privileges)"
    elif exc.errno == errno.EADDRINUSE and os.name == "nt":
        reason = (
            f"{reason} -- something else holds it, or a launch that stopped a "
            "moment ago still has sockets closing on it"
        )
    return (
        f"cannot listen on {security.LOOPBACK_ADDRESS}:{port}: {reason}; "
        "choose another --port, or drop --port to get an ephemeral one"
    )


# A launch file's entire content: the URL, one line, newline-terminated. The
# read is capped because a 40 MB file sitting at that path is precisely what
# --token-file must neither slurp nor overwrite.
_LAUNCH_FILE_CAP = 256
_LAUNCH_FILE_CONTENT_RE = re.compile(
    r"http://127\.0\.0\.1:\d{1,5}/\?token=[A-Za-z0-9_-]{16,}\n"
)


def _is_refdes_launch_file(path: str) -> bool:
    """True if `path` is a regular file holding exactly one launch URL.

    That is the only thing `--token-file` will overwrite: the stale file a
    hard-killed launch left behind, yes; a project file reached by a mistype or
    a tab-completion slip, no. `lstat` plus a capped read, so neither a symlink
    nor a fifo can hang it or balloon it.
    """
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return False
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return False
    try:
        data = os.read(fd, _LAUNCH_FILE_CAP + 1)
    except OSError:
        return False
    finally:
        os.close(fd)
    if len(data) > _LAUNCH_FILE_CAP:
        return False
    return _LAUNCH_FILE_CONTENT_RE.fullmatch(data.decode("utf-8", "replace")) is not None


def _unlink_quietly(path: str) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


# Test-only seam, default off: seconds for `arm_launch_file` to sleep once the
# launch file is on disk, widening the window between "the file exists" and
# "the accept loop runs" so a test can land a SIGINT inside the stop-handling
# guard deterministically. A real launch never sleeps, and src/refdes reads no
# environment variable: a test child sets this from a bootstrap script the test
# writes (tests/test_serve_sigint_window.py), an in-process test with
# monkeypatch. The name is read at call time, so a set takes effect immediately.
launch_file_window_delay = 0.0


def _remove_launch_file_if_ours(path: str, payload: bytes) -> None:
    """Unlink `path` only when it is a regular file holding exactly `payload`.

    The handoff between "the launch file is on disk" and "`self.token_file`
    claims it" is a handful of bytecodes wide, and a signal that lands there
    raises inside `arm_launch_file`, which cleans up from the raising frame.
    Bytes equal to this launch's URL can only be this launch's write -- the
    token is minted per launch and the rename is atomic -- so that file goes
    with the launch, credential promise honoured. Anything else at the path
    (a file the arm refused to touch, a stale launch file whose token is
    older) is left exactly as it is, per the `--token-file` refusal contract.
    `lstat` + a capped read, so a symlink or a huge file at the path is never
    followed, written through, or unlinked.
    """
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        data = os.read(fd, len(payload) + 1)
    except OSError:
        return
    finally:
        os.close(fd)
    if data == payload:
        _unlink_quietly(path)


def check_launch_file_target(path: str) -> None:
    """Refuse a `--token-file` path we must not touch, before anything is created.

    The refusal half of `write_launch_file`, split out so `EditorApp.__init__` can
    reject a bad target as a startup refusal (exit 2, no URL printed) *before* the
    launch reaches the point of writing it. The write itself is deferred to
    `EditorApp.arm_launch_file`, once the stop signal is armed. The two checks are
    the symlink and directory cases and the "not a launch file of ours" clobber
    guard; see `write_launch_file` for the full promise.
    """
    if os.path.islink(path):
        raise ServeStartupError(f"cannot write --token-file {path}: it is a symlink")
    if os.path.isdir(path):
        # Checked ahead of the generic refusal, and after the symlink one because
        # isdir follows links: "choose another path, or delete that one first" is
        # not advice to give about a directory.
        raise ServeStartupError(f"cannot write --token-file {path}: it is a directory")
    if os.path.lexists(path) and not _is_refdes_launch_file(path):
        raise ServeStartupError(
            f"cannot write --token-file {path}: it already exists and is not a "
            "refdes serve launch file, so it will not be overwritten -- choose "
            "another path, or delete that one first"
        )


def write_launch_file(path: str, url: str) -> None:
    """Write this launch's URL to `path` for scripted clients (`--token-file`).

    The file holds the whole launch URL, not the bare token: the URL carries the
    port too, so it works with an ephemeral port as well as a pinned one, and it
    is exactly the string `editors/vscode/serveClient.js` `parseLaunchUrl()`
    already parses -- one format, one parser.

    Three properties, because this is a bearer credential written to a path that
    is easy to mistype:

    * **Never clobbers.** An existing path is overwritten only when it is
      already a refdes launch file. Anything else is a refusal and `serve`
      does not start -- `--token-file refdes-project.yaml` loses nothing. That
      is a pre-check (`check_launch_file_target`), not a lock: a writer that
      swaps a different file in inside the window between the check and the
      rename would be clobbered -- but it already needs write access to that
      directory, which is the same access that lets it read the token, so the
      window buys an attacker nothing it did not have.
    * **Never follows a symlink.** Refused before anything is created; and
      because the bytes land via `os.replace`, the worst a race could do is
      replace the link itself, never write through it into its target.
    * **Atomic.** Written to a temp file in the same directory, drained to the
      last byte, then renamed onto `path`, so a reader never sees an empty or
      half-written credential. Every failure path unlinks that temp, so a
      refusal leaves nothing but the file it refused to touch; only a kill
      inside the write window can leave a `.refdes-launch-*.tmp` behind, and it
      holds at most a partial URL.

    `tempfile.mkstemp` creates the temp 0600 on every platform, and the mode
    survives the rename, so a pre-existing looser file is tightened all the
    same. The `fchmod` is belt-and-braces and guarded: `os.fchmod` does not
    exist on Windows before 3.13, and calling it unguarded there raised
    `AttributeError` -- not an `OSError`, so nothing caught it -- and the launch
    died with a traceback after the file had already been created empty (Windows
    CI run 36686276948). Windows mode bits are advisory anyway: the file
    inherits the directory's ACLs, which is why the docs say where to put it.
    """
    check_launch_file_target(path)
    try:
        fd, tmp = tempfile.mkstemp(
            dir=os.path.dirname(os.path.abspath(path)),
            prefix=".refdes-launch-",
            suffix=".tmp",
        )
    except OSError as exc:
        raise ServeStartupError(
            f"cannot write --token-file {path}: {exc.strerror or exc}"
        ) from exc
    payload = f"{url}\n".encode("utf-8")
    try:
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            # `os.write` is allowed to write short -- a signal, a disk filling
            # up -- and a short write would land a malformed URL on `path`
            # under the "whole or not at all" promise, so drain the descriptor
            # to the last byte before the rename.
            written = 0
            while written < len(payload):
                count = os.write(fd, payload[written:])
                if count <= 0:
                    raise OSError(f"only {written} of {len(payload)} bytes written")
                written += count
        finally:
            os.close(fd)
    except OSError as exc:
        # The temp is ours and the rename never happened, so it goes: a failed
        # launch must not litter the directory of a file it refused to write.
        _unlink_quietly(tmp)
        raise ServeStartupError(
            f"cannot write --token-file {path}: {exc.strerror or exc}"
        ) from exc
    try:
        os.replace(tmp, path)
    except OSError as exc:
        _unlink_quietly(tmp)
        raise ServeStartupError(
            f"cannot write --token-file {path}: {exc.strerror or exc}"
        ) from exc


class EditorApp:
    """One project, one process: the loaded state, the preview, the listener."""

    def __init__(
        self,
        config_path: str | None,
        temp_dir: str | None = None,
        poll_interval: float = 1.0,
        read_only: bool = False,
        port: int = 0,
        token_file: str | None = None,
    ):
        self.token = security.new_token()
        self.read_only = read_only
        # Set only once the file exists, so a failed launch never unlinks a path
        # it did not create (--token-file pointing at something precious). The
        # file is created late -- in `arm_launch_file`, once a stop signal is
        # armed -- so `self.token_file` existing means a clean stop is guaranteed
        # for it; `self._token_file_target` is the requested path, checked at
        # construction so a refusal is a startup refusal (exit 2, no URL printed).
        self.token_file: str | None = None
        self._token_file_target: str | None = None
        self.preview = PreviewManager(temp_dir)
        try:
            self.state = ProjectState(config_path, self.preview)
            self.state.load()
            # IPv4 loopback only: never a host argument. Port 0 is the OS's
            # ephemeral choice, the default and the long-standing behaviour;
            # `port` pins the one `--port` asked for (F8).
            try:
                self.httpd = _Server((security.LOOPBACK_ADDRESS, port), _Handler)
            except OSError as exc:
                raise ServeStartupError(_bind_failure_message(port, exc)) from exc
            self.port: int = self.httpd.server_address[1]
            if token_file is not None:
                # Refuse a bad target now (symlink / directory / a file that is
                # not ours), before the listener is advertised, so a launch that
                # will not run prints no URL. The write is deferred to
                # `arm_launch_file`.
                check_launch_file_target(token_file)
                self._token_file_target = token_file
        except BaseException:
            self._remove_token_file()
            self.preview.close()
            raise
        self.httpd.app = self
        self.poller = Poller(self.state, interval=poll_interval)
        self._thread: threading.Thread | None = None

    @property
    def launch_url(self) -> str:
        return f"http://{security.LOOPBACK_ADDRESS}:{self.port}/?{urlencode({'token': self.token})}"

    def arm_launch_file(self) -> None:
        """Create the `--token-file` now, and claim ownership of it.

        Called from `serve_forever` -- i.e. only once `cmd_serve` has the launch
        inside its `except KeyboardInterrupt` / `finally: stop()` guard, with the
        SIGTERM handler installed. That ordering is the whole point: `--token-file`
        is documented as "removed when serve stops cleanly (Ctrl+C or SIGTERM)",
        and a scripted client's readiness signal is the file's existence (the docs
        say `until [ -s file ]`). If the file could appear before the stop signal
        is armed, a Ctrl+C landing in that window hits interpreter code that is
        outside the KeyboardInterrupt guard; CPython's top-level behaviour for an
        uncaught KeyboardInterrupt is to re-raise SIGINT with the default action,
        so the process dies by signal (returncode -2) and leaves the credential on
        disk. Writing the file here, inside the guard, makes "the file exists"
        mean "Ctrl+C is safe" exactly as documented.

        Ownership (`self.token_file`) follows the write, never precedes it: a
        refused or failed write (the target filled by a foreign writer after
        `__init__`'s check, ENOSPC mid-write) must not leave a stop() that
        unlinks a path this launch did not create -- the docs promise a refusal
        leaves the path exactly as it was. The write and the claim are one
        short region: a signal landing in the gap between the rename landing
        and the flag being set is caught here, in the raising frame, and
        removes the file only if its bytes are exactly this launch's URL
        (`_remove_launch_file_if_ours`) -- ours to remove, and the credential
        never outlives the launch.
        """
        target = self._token_file_target
        if target is None:
            return
        if self.token_file is not None:
            return  # already armed (cmd_serve armed it; serve_forever keeps it safe)
        payload = f"{self.launch_url}\n".encode()
        try:
            write_launch_file(target, self.launch_url)
            self.token_file = target
        except BaseException:
            _remove_launch_file_if_ours(target, payload)
            raise
        if launch_file_window_delay:
            time.sleep(launch_file_window_delay)

    def start(self) -> None:
        self.poller.start()
        # 0.01, not the foreground serve_forever's 0.2: this is the
        # background-thread entry tests and embedders use, and shutdown()
        # blocks until the accept loop's next poll -- 200 ms of teardown tax
        # per fixture for every test that serves a project (~1500 of them).
        # The foreground path keeps 0.2: a real serve is long-lived and
        # Ctrl+C'd, and 100 selector wakeups per second forever is a real
        # cost the user pays.
        self._thread = threading.Thread(
            target=self.httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        )
        self._thread.start()

    def serve_forever(self) -> None:
        # The launch file is created here -- inside cmd_serve's KeyboardInterrupt
        # guard with the SIGTERM handler installed -- never in __init__, so the
        # file's existence always means a clean stop is armed (see arm_launch_file).
        self.arm_launch_file()
        self.poller.start()
        self.httpd.serve_forever(poll_interval=0.2)

    def stop(self) -> None:
        self.poller.stop()
        if self._thread is not None:
            self.httpd.shutdown()
            self._thread.join(timeout=5)
        self.httpd.server_close()
        self.preview.close()
        self._remove_token_file()

    def _remove_token_file(self) -> None:
        """The token dies with its launch, so the file that carried it goes too.

        A hard kill leaves it behind holding a token that authenticates nothing
        (the next launch mints a new one), and `write_launch_file` rewrites a
        file it recognises as its own, so a stale file never blocks re-launching
        on the same path -- anything else at that path is a refusal instead.
        """
        if self.token_file is None:
            return
        path, self.token_file = self.token_file, None
        _unlink_quietly(path)  # already gone, or not ours to remove


def sigterm_is_deliverable() -> bool:
    """Whether SIGTERM can be caught on this platform.

    On POSIX, `kill $pid` raises it in the target and Python runs the handler
    between bytecodes. On Windows `signal.SIGTERM` exists and registering a
    handler for it succeeds, but nothing ever delivers it: `Popen.terminate()`,
    `taskkill` and `os.kill(pid, SIGTERM)` all go straight to `TerminateProcess`,
    which no handler can intercept. Registering one there would be a handler
    that provably cannot run, so it is not registered.
    """
    return os.name != "nt"


@contextlib.contextmanager
def sigterm_stops_cleanly():
    """Make SIGTERM stop this launch cleanly, for exactly as long as it lives.

    `--token-file` is written for scripted use, and the ordinary scripted stop is
    `kill $pid` -- SIGTERM -- which used to be the one signal nothing handled, so
    the launch credential stayed on disk after every scripted run while `--help`
    said it was "removed when serve stops cleanly".

    The handler raises `KeyboardInterrupt` rather than calling `app.stop()`
    itself: the main thread is parked in the selector poll inside
    `serve_forever()`, so the exception lands there and unwinds into the
    `except KeyboardInterrupt` `cmd_serve` already has. One shutdown path, one
    exit code, one cleanup, and no second copy of the teardown ordering to keep
    in step. It is not installed at import -- it is installed here, and taken
    back out on the way out, so nothing else in the process ever sees it.
    """
    if not (hasattr(signal, "SIGTERM") and sigterm_is_deliverable()):
        yield
        return
    stopping = False

    def handler(_signum, _frame):
        nonlocal stopping
        if stopping:
            # A second SIGTERM while the first stop is still running: the
            # teardown is already underway, so hand it back to the default
            # action rather than raising inside `app.stop()` and turning a clean
            # stop into a traceback.
            signal.signal(signal.SIGTERM, signal.SIG_DFL)
            os.kill(os.getpid(), signal.SIGTERM)
            return
        stopping = True
        raise KeyboardInterrupt

    try:
        previous = signal.signal(signal.SIGTERM, handler)
    except (OSError, ValueError):
        # Not the main thread (`ValueError`), or no signal support here
        # (`OSError`): serve without the guarantee rather than refusing to run.
        yield
        return
    try:
        yield
    finally:
        try:
            signal.signal(signal.SIGTERM, previous)
        except (OSError, ValueError):
            pass


class _Handler(BaseHTTPRequestHandler):
    server_version = "refdes-serve"
    sys_version = ""
    timeout = 30

    @property
    def app(self) -> EditorApp:
        return self.server.app  # type: ignore[attr-defined]

    def log_message(self, format, *args):
        # The request line can carry the launch token; log nothing.
        pass

    def setup(self):
        super().setup()
        # Nagle off on the accepted socket. Every response here is written
        # and the connection closed; with Nagle on, a segment written just
        # after one the peer has not ACKed waits for that ACK -- up to
        # ~200 ms on Windows' delayed ACK, longer than the linger in
        # `_Server.shutdown_request`, so a refused request's close can turn
        # into an RST that discards the queued response (windows-latest
        # flake, run 42606063274). The socketserver knob
        # (`disable_nagle_algorithm`) is off with the unbuffered wfile this
        # handler keeps, so set the option directly.
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass  # a socket that refuses the option still serves; Nagle stays as-is

    # ------------------------------------------------------------- plumbing

    def _send(
        self,
        status: int,
        body: bytes,
        content_type: str,
        csp: str = security.EDITOR_CSP,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for name, value in security.security_headers(csp).items():
            self.send_header(name, value)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        # One write for the whole response: `end_headers()` flushes the
        # head, then a body write would be a second send, and with Nagle
        # and a delayed ACK the head can sit in the client's stack while
        # `shutdown_request`'s linger expires -- the close becomes an RST
        # and Windows discards the response (run 42606063274). Appending
        # the body to the header buffer makes head and body one sendall;
        # the client that reads the status line gets the body with it.
        if self.request_version == "HTTP/0.9":
            self.end_headers()  # 0.9 has no header buffer: the stdlib emits the body raw
            if self.command != "HEAD":
                self.wfile.write(body)
            return
        self._headers_buffer.append(b"\r\n")
        if self.command != "HEAD":
            self._headers_buffer.append(body)
        self.flush_headers()

    def _json(self, status: int, payload) -> None:
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, default=str)
        self._send(status, body.encode("utf-8"), "application/json; charset=utf-8")

    def _deny(self, status: int, message: str) -> None:
        self._send(status, message.encode("utf-8"), "text/plain; charset=utf-8")

    def _cookie_ok(self) -> bool:
        raw = self.headers.get("Cookie")
        if not raw:
            return False
        jar = SimpleCookie()
        try:
            jar.load(raw)
        except Exception:  # noqa: BLE001 - a malformed Cookie header is just a miss
            return False
        morsel = jar.get(security.cookie_name(self.app.port))
        return morsel is not None and security.tokens_equal(morsel.value, self.app.token)

    # -------------------------------------------------------------- methods

    def do_GET(self):
        self._dispatch()

    def do_HEAD(self):
        self._dispatch()

    def do_POST(self):
        self._dispatch()

    def do_PUT(self):
        self._deny(405, "method not allowed")

    do_DELETE = do_PATCH = do_PUT

    def _dispatch(self) -> None:
        app = self.app
        if not security.host_ok(self.headers.get("Host"), app.port):
            return self._deny(403, "forbidden")
        parsed = urlsplit(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)
        origin = self.headers.get("Origin")
        if origin is not None and not security.origin_ok(origin, self.headers.get("Host"), app.port):
            return self._deny(403, "forbidden")
        if path.startswith("/api/") or path == "/api":
            return self._api(path, query)
        if self.command not in ("GET", "HEAD"):
            return self._deny(405, "method not allowed")

        supplied = query.get("token")
        if supplied and security.tokens_equal(supplied[0], app.token):
            return self._start_session(path, query)
        if not self._cookie_ok():
            return self._deny(403, "missing or invalid launch token")

        if path == "/":
            return self._redirect("/preview/")
        if path == "/preview" or path.startswith("/preview/"):
            return self._preview(path[len("/preview"):])
        if path in ("/edit", "/edit/", "/edit/index.html"):
            return self._shell()
        if path.startswith("/edit/static/"):
            return self._static(path[len("/edit/static/"):])
        return self._deny(404, "not found")

    def _redirect(self, location: str, headers: dict[str, str] | None = None) -> None:
        self._send(302, b"", "text/plain; charset=utf-8", headers={"Location": location, **(headers or {})})

    def _start_session(self, path: str, query: dict[str, list[str]]) -> None:
        rest = {k: v for k, v in query.items() if k != "token"}
        location = path + ("?" + urlencode(rest, doseq=True) if rest else "")
        cookie = (
            f"{security.cookie_name(self.app.port)}={self.app.token}; "
            "Path=/; HttpOnly; SameSite=Strict"
        )
        self._redirect(location, {"Set-Cookie": cookie})

    # ------------------------------------------------------------- surfaces

    def _shell(self) -> None:
        with open(os.path.join(STATIC_DIR, "index.html"), "r", encoding="utf-8") as fh:
            html = fh.read().replace("__REFDES_TOKEN__", self.app.token)
        self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")

    def _static(self, name: str) -> None:
        parts = security.safe_relative_parts(name)
        if not parts or len(parts) != 1:
            return self._deny(404, "not found")
        ext = os.path.splitext(parts[0])[1].lower()
        path = os.path.join(STATIC_DIR, parts[0])
        if ext not in _STATIC_TYPES or ext == ".html" or not os.path.isfile(path):
            return self._deny(404, "not found")
        with open(path, "rb") as fh:
            self._send(200, fh.read(), _STATIC_TYPES[ext])

    def _preview(self, rest: str) -> None:
        parts = security.safe_relative_parts(rest)
        if parts is None:
            return self._deny(404, "not found")
        if not parts:
            parts = ["index.html"]
        fh = self.app.preview.open_file(parts)
        if fh is None:
            return self._preview_404(parts)
        with fh:
            data = fh.read()
        name = parts[-1]
        if name.endswith(".html"):
            data = self._decorate(data, name)
            ctype = "text/html; charset=utf-8"
        else:
            ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self._send(200, data, ctype, csp=security.PREVIEW_CSP)

    def _preview_404(self, parts: list[str]) -> None:
        """A descriptive 404 for the rendered site.

        A plain "not found" sends a reader with a broken link back to
        clicking it again; this page names the path, says what a missing
        page at this shape usually means, and links the page the link
        probably wanted. Only reached for paths that resolved safely
        inside the site directory -- traversal and the auth refusals stay
        the generic text/plain deny, so probing reveals nothing new.
        """
        name = parts[-1]
        requested = "/preview/" + "/".join(parts)
        rows = [f"<p><strong>No page</strong> <code>{html_mod.escape(requested)}</code></p>"]
        target: str | None = None
        if "@" in name and name.endswith(".html"):
            stem, ext = os.path.splitext(name)
            bare = stem.split("@", 1)[0] + ext
            probe = self.app.preview.open_file(parts[:-1] + [bare])
            if probe is not None:
                probe.close()
                target = bare
            # The target-missing cause is only true when the bare page is
            # absent: with the page present, the item is in the project and
            # the loss is the key -- which is also what build.py's Layer-3
            # diagnostic (_unknown_key_message) says, blaming the key and
            # never the label, whose display half may be stale.
            if target is None:
                cause = (
                    ". If a freshly built site still links here, the key the link names "
                    "(the part after the <code>@</code>) is not in this project: no "
                    "item declares it, so the target&#39;s page cannot be written. "
                    "The target item may have been deleted, or its key lost or "
                    "changed."
                )
            else:
                cause = "."
            rows.append(
                "<p>The link names a surrogate key: an <code>@&#8230;</code> suffix in a "
                "page name is the pinned form of a link target "
                "(<code>DISPLAY-ID@key.html</code>). Pages themselves are named for the "
                "item&#39;s display id &mdash; by its key when the item has no id "
                "&mdash; never with an <code>@key</code> suffix. A site built with "
                "refdes 0.9.0 or later writes the bare page, so rebuild with "
                f"<code>refdes build</code>{cause}</p>"
            )
        if target is not None:
            href = "/preview/" + "/".join(parts[:-1] + [target])
            rows.append(f'<p><a href="{html_mod.escape(href)}">Open {html_mod.escape(target)}</a></p>')
        rows.append(
            '<p class="muted"><a href="/preview/">Site index</a> &middot; '
            '<a href="/edit/">Editor</a> &middot; if this page existed once, '
            "the site is stale: run <code>refdes build</code> (or the editor&#39;s "
            "Rendered site reload).</p>"
        )
        page = (
            "<!doctype html><meta charset=utf-8>"
            "<title>404 &mdash; no page here</title>"
            "<style>body{font:14px/1.5 system-ui,sans-serif;max-width:44rem;"
            "margin:3rem auto;padding:0 1rem;color:#1f2933}"
            "code{background:#eef1f4;padding:1px 5px;border-radius:3px}"
            ".muted{color:#5b6672}</style>"
            "<h1>404 &mdash; no page here</h1>" + "".join(rows)
        )
        self._send(404, page.encode("utf-8"), "text/html; charset=utf-8", csp=security.PREVIEW_CSP)

    def _decorate(self, data: bytes, filename: str) -> bytes:
        """Inject the server-only editor toolbar into a preview page's HTTP
        response. It is never written into the rendered files (Option A's
        boundary): a published `_site/` has no edit affordance at all."""
        try:
            page = data.decode("utf-8")
        except UnicodeDecodeError:
            return data
        snapshot = self.app.state.snapshot
        project = snapshot.project
        links = ['<a href="/edit/">Editor</a>']
        item = None
        for key, slug_file in api.item_pages(project).items():
            if slug_file == filename:
                href = html_mod.escape("/edit/#/items/" + quote(key, safe=""))
                links.append(f'<a href="{href}">Edit this item</a>')
                item = project.items[key]
                break
        if item is not None:
            page = _decorate_images(page, project, item)
            page = _decorate_calc_values(page, item)
            # W5b.3: the tick controls are write-capable chrome. `--no-write`
            # refuses every write ("continuations are disabled", serve/api.py),
            # so it ships the read-only pane exactly as W5a left it: offering a
            # control the server refuses is the UI lying (test_task_pane_ticks).
            if not self.app.read_only:
                page = _decorate_task_ticks(page, project, item, snapshot.hashes)
        bar = (
            '<div class="refdes-serve-bar"><span>refdes serve &middot; preview</span>'
            + "".join(links)
            + "</div>"
        )
        probe = _reload_probe(self.app.token, self.app.state.snapshot.serial)
        head_matches = list(_HEAD_END_RE.finditer(page))
        if head_matches:
            head_at = head_matches[-1].start()
            page = page[:head_at] + _BAR_HEAD + probe + page[head_at:]
        panel = _diagnostics_panel(project, item) if item is not None else ""
        body_matches = list(_BODY_END_RE.finditer(page))
        if body_matches:
            body_at = body_matches[-1].start()
            page = page[:body_at] + panel + bar + page[body_at:]
        else:
            page += panel + bar
        return page.encode("utf-8")

    # ------------------------------------------------------------------ api

    def _api(self, path: str, query: dict[str, list[str]]) -> None:
        app = self.app
        if not security.tokens_equal(self.headers.get(security.TOKEN_HEADER), app.token):
            return self._deny(403, "missing or invalid launch token")
        body = None
        if self.command == "POST":
            if not security.origin_ok(self.headers.get("Origin"), self.headers.get("Host"), app.port):
                return self._deny(403, "forbidden")
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            is_asset_upload = path == "/api/assets"
            if is_asset_upload:
                # The one additional literal the allowlist admits, and only on
                # this route (docs/design/editor-image-upload.md §11): raw
                # bytes, metadata in the query, nothing parsed here. The type
                # of the bytes is decided downstream by sniffing them -- this
                # header is not consulted for that.
                if ctype != "application/octet-stream":
                    return self._deny(415, "expected application/octet-stream")
                cap = MAX_ASSET_BYTES
            else:
                if ctype != "application/json":
                    return self._deny(415, "expected application/json")
                cap = MAX_BODY_BYTES
            try:
                length = int(self.headers.get("Content-Length") or "")
            except ValueError:
                return self._deny(411, "Content-Length required")
            if length < 0 or length > cap:
                return self._deny(413, "request too large")
            data = self.rfile.read(length)
            if len(data) > cap:
                # Unreachable through read(length) with a checked length, and
                # kept on purpose (§6): the cap is enforced against the header
                # *and* against the bytes read, so no refactor to a read-until
                # -EOF quietly turns a lying Content-Length into an unbounded
                # read.
                return self._deny(413, "request too large")
            if is_asset_upload:
                body = data
            else:
                try:
                    body = json.loads(data.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    return self._json(400, {"error": "invalid JSON"})
        elif self.command not in ("GET", "HEAD"):
            return self._deny(405, "method not allowed")
        status, payload = api.handle(app, self.command, path, query, body)
        self._json(status, payload)
