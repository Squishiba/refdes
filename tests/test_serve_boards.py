"""Board management over the editor API: `GET/POST /api/boards` (the config
side via `scaffold`'s span editor, the filesystem side via
`serve.edit.apply_board_op`).

The fixture is the shape the UI codes against: a two-board project whose
config carries comments, board `b` spelled through a `path:` alias, a
workspace, one item pinned onto `board-b` from `board-a`'s folder (block
style, with a trailing comment) and a `defaults:` pin in flow style, a
per-board seal file, and a folder under `items/` for each board. Sabotage
posture as on every write route here: every refusal is asserted as a status
AND as bytes that did not move, and every success as bytes that moved only
inside the `boards:` span (plus the pins/seal/folder the operation named).
"""

from __future__ import annotations

import json

import pytest
from conftest import write_project_config
from serve_support import Client

from refdes.serve.server import EditorApp

SCHEMA = """\
site:
  title: "Boards test"
id:
  width: 3
# the board registry -- comments here must survive every operation
boards:
  # power rails board
  board-a:
    label: "Board A"
    token: A
  board-b:
    label: "Board B"
    path: brd-b
workspaces:
  shared-ws:
    label: "Shared"
    shared: true
link_types:
  satisfies: { inverse: satisfied_by, label: Satisfies }
types:
  requirement:
    prefix: REQ
    coverable: true
    fields:
      text: { type: text, required: true }
"""

# The flow-style `defaults:` pin (rewritten by a board-a rename) and the
# block-style item pin with its trailing comment (rewritten by a board-b
# rename); the file under brd-b derives its board from the folder.
A_ITEMS = """\
defaults: { type: requirement, board: board-a }
items:
  - id: REQ-A-001
    text: Pinned by the file defaults.
  - id: REQ-A-002
    board: board-b  # pinned off the folder
    text: Pinned onto board-b.
"""

B_ITEMS = """\
defaults: { type: requirement }
items:
  - id: REQ-B-001
    text: On board-b by its folder.
"""

SEAL_A = "# Refdes append-only seals.\n{}\n"
SEAL_B = "# Board B seals.\n{}\n"


@pytest.fixture
def project_root(tmp_path):
    write_project_config(tmp_path, SCHEMA)
    a = tmp_path / "items" / "board-a"
    a.mkdir(parents=True)
    (a / "r.yaml").write_text(A_ITEMS, encoding="utf-8", newline="")
    b = tmp_path / "items" / "brd-b"
    b.mkdir(parents=True)
    (b / "r.yaml").write_text(B_ITEMS, encoding="utf-8", newline="")
    refdes = tmp_path / ".refdes"
    refdes.mkdir()
    (refdes / "log-seal-board-a.yaml").write_text(SEAL_A, encoding="utf-8", newline="")
    (refdes / "log-seal-board-b.yaml").write_text(SEAL_B, encoding="utf-8", newline="")
    return tmp_path


@pytest.fixture
def served(project_root):
    app = EditorApp(str(project_root / "refdes-project.yaml"), poll_interval=60)
    app.start()
    try:
        yield project_root, app, Client(app)
    finally:
        app.stop()


def read_bytes(path) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def config_text(root) -> str:
    # Read with ``newline=""`` so the string carries the file's real bytes:
    # ``read_text()`` (text mode) folds CRLF to LF, so a config that already
    # uses CRLF would compare LF here against a raw ``read_bytes()`` decode
    # (CRLF) in the byte-identity assertions below -- a Windows-only skew.
    # ``open(..., newline="")`` (not ``read_text(newline=)``, a 3.13 keyword).
    with open(root / "refdes-project.yaml", "r", encoding="utf-8", newline="") as fh:
        return fh.read()


def boards_span(text: str) -> tuple[str, str]:
    """(outside, inside): the config text with the top-level `boards:` block
    removed, and the block itself -- the byte-identity assertions compare
    `outside` across an operation."""
    lines = text.splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.startswith("boards:"))
    end = len(lines)
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if line.strip() and not line[0].isspace() and not line.startswith("#"):
            end = i
            break
    return "".join(lines[:start] + lines[end:]), "".join(lines[start:end])


def board_names(payload) -> list[str]:
    return [entry["name"] for entry in payload["boards"]]


# ------------------------------------------------------------------- the GET

def test_get_boards_answers_the_registry_in_config_order(served):
    _root, _app, client = served
    status, payload = client.api_get("/api/boards")
    assert status == 200, payload
    assert payload["project_file"] == "refdes-project.yaml"
    assert payload["item_layout"] == "flat"
    assert board_names(payload) == ["board-a", "board-b"]
    a, b = payload["boards"]
    assert a == {"name": "board-a", "label": "Board A", "path": "board-a", "item_count": 1}
    # `path:` aliases are spelled through: board-b's segment is brd-b, and
    # the count follows the BUILT model (REQ-A-002 pinned onto board-b).
    assert b == {"name": "board-b", "label": "Board B", "path": "brd-b", "item_count": 2}
    assert payload["workspaces"] == ["shared-ws"]


# ------------------------------------------------------------------- add

def test_add_lands_with_comments_and_minimal_keys(served):
    root, _app, client = served
    before = config_text(root)
    status, payload = client.api_post(
        "/api/boards", {"op": "add", "name": "board-c", "label": "Board C"}
    )
    assert status == 200, payload
    assert board_names(payload) == ["board-a", "board-b", "board-c"]
    assert payload["boards"][-1] == {
        "name": "board-c",
        "label": "Board C",
        "path": "board-c",
        "item_count": 0,
    }
    after = config_text(root)
    outside, span = boards_span(after)
    assert outside == boards_span(before)[0], "everything outside boards: moved"
    assert "# the board registry" in outside  # above `boards:`, never touched
    assert "# power rails board" in span, "the entry comment did not survive"
    assert '    token: A' in span, "board-a's sub-keys did not survive"
    entry = span[span.index("  board-c:") :]
    assert entry.splitlines() == [
        "  board-c:",
        "    label: Board C",
    ], entry  # name + label; no path: (path == name)


def test_add_with_path_renders_the_path_key(served):
    root, _app, client = served
    status, payload = client.api_post(
        "/api/boards", {"op": "add", "name": "board-c", "path": "brd-c"}
    )
    assert status == 200, payload
    assert payload["boards"][-1]["path"] == "brd-c"
    span = boards_span(config_text(root))[1]
    assert "  board-c:\n    label: board-c\n    path: brd-c\n" in span


@pytest.mark.parametrize(
    "body,needle",
    [
        ({"op": "add", "name": "board-a"}, "already declared"),
        ({"op": "add", "name": "bad/name"}, "single path segment"),
        ({"op": "add", "name": "shared-ws"}, "both a board and a workspace"),
        ({"op": "add", "name": "board-c", "path": "board-a"}, "path segments must be unique"),
        ({"op": "add", "name": "board-c", "path": "brd-b"}, "path segments must be unique"),
    ],
)
def test_add_refusals(served, body, needle):
    root, _app, client = served
    before = read_bytes(root / "refdes-project.yaml")
    status, payload = client.api_post("/api/boards", body)
    assert status == 422, payload
    assert needle in payload["error"], payload
    assert read_bytes(root / "refdes-project.yaml") == before


# ------------------------------------------------------------------- remove

def test_remove_refuses_a_board_carrying_items(served):
    root, _app, client = served
    before = read_bytes(root / "refdes-project.yaml")
    status, payload = client.api_post("/api/boards", {"op": "remove", "name": "board-b"})
    assert status == 409, payload
    assert payload["kind"] == "not_empty"
    assert payload["item_count"] == 2
    assert payload["error"]
    assert read_bytes(root / "refdes-project.yaml") == before


def test_remove_empty_board_lands(served):
    root, _app, client = served
    status, payload = client.api_post(
        "/api/boards", {"op": "add", "name": "board-c", "label": "Board C"}
    )
    assert status == 200, payload
    status, payload = client.api_post("/api/boards", {"op": "remove", "name": "board-c"})
    assert status == 200, payload
    assert board_names(payload) == ["board-a", "board-b"]
    span = boards_span(config_text(root))[1]
    assert "board-c" not in span
    assert "# power rails board" in span


def test_remove_force_keeps_the_history(served):
    root, _app, client = served
    status, payload = client.api_post(
        "/api/boards", {"op": "remove", "name": "board-b", "force": True}
    )
    assert status == 200, payload
    assert board_names(payload) == ["board-a"]
    # Config entry gone; folder, items and seal history all survive.
    assert not ("board-b" in boards_span(config_text(root))[1])
    assert read_bytes(root / "items" / "brd-b" / "r.yaml") == B_ITEMS.encode()
    assert (root / ".refdes" / "log-seal-board-b.yaml").read_text(encoding="utf-8") == SEAL_B


def test_remove_unknown_board_422(served):
    _root, _app, client = served
    status, payload = client.api_post("/api/boards", {"op": "remove", "name": "ghost"})
    assert status == 422, payload
    assert "not declared" in payload["error"]


# ------------------------------------------------------------------- rename

def test_rename_rewrites_pins_and_seal_and_keeps_the_folder(served):
    root, _app, client = served
    a_path = root / "items" / "board-a" / "r.yaml"
    b_path = root / "items" / "brd-b" / "r.yaml"
    b_before = read_bytes(b_path)
    status, payload = client.api_post(
        "/api/boards", {"op": "rename", "name": "board-b", "new_name": "board-c"}
    )
    assert status == 200, payload
    assert board_names(payload) == ["board-a", "board-c"]
    # the block-style pin (with its trailing comment) now names the new board
    a_text = a_path.read_text(encoding="utf-8")
    assert "board: board-c  # pinned off the folder" in a_text
    assert "board: board-b" not in a_text
    # a file that never named board-b is byte-identical
    assert read_bytes(b_path) == b_before
    # the seal file moved with the name
    assert (root / ".refdes" / "log-seal-board-c.yaml").read_text(encoding="utf-8") == SEAL_B
    assert not (root / ".refdes" / "log-seal-board-b.yaml").exists()
    # a NAME rename never moves folders: brd-b (board-b's path alias) stays
    assert (root / "items" / "brd-b" / "r.yaml").exists()
    assert not (root / "items" / "board-b").exists()
    outside, span = boards_span(config_text(root))
    assert "  board-b:" not in span and "  board-c:" in span
    assert '    path: brd-b' in span, "the path: alias must survive the rename"
    assert "board-b" not in boards_span(config_text(root))[1]


def test_rename_flow_defaults_pin(served):
    root, _app, client = served
    status, payload = client.api_post(
        "/api/boards", {"op": "rename", "name": "board-a", "new_name": "board-pwr"}
    )
    assert status == 200, payload
    a_text = (root / "items" / "board-a" / "r.yaml").read_text(encoding="utf-8")
    assert "defaults: { type: requirement, board: board-pwr" in a_text
    assert "board: board-b  # pinned off the folder" in a_text
    status, refreshed = client.api_get("/api/boards")
    assert status == 200
    assert board_names(refreshed) == ["board-pwr", "board-b"]
    assert refreshed["boards"][0]["item_count"] == 1
    assert refreshed["boards"][1]["item_count"] == 2


def test_repath_moves_the_folder(served):
    root, _app, client = served
    b_path = root / "items" / "brd-b" / "r.yaml"
    before = read_bytes(b_path)
    status, payload = client.api_post(
        "/api/boards", {"op": "rename", "name": "board-b", "path": "brd-c"}
    )
    assert status == 200, payload
    assert payload["boards"][1]["path"] == "brd-c"
    assert not (root / "items" / "brd-b").exists()
    assert read_bytes(root / "items" / "brd-c" / "r.yaml") == before
    # pins name the board, not the folder: untouched by a repath
    assert "board: board-b  # pinned off the folder" in (
        root / "items" / "board-a" / "r.yaml"
    ).read_text(encoding="utf-8")
    span = boards_span(config_text(root))[1]
    assert "path: brd-c" in span and "brd-b" not in span


def test_repath_onto_existing_folder_409(served):
    root, _app, client = served
    ghost = root / "items" / "ghost"
    ghost.mkdir()
    (ghost / "keep.yaml").write_text("items: []\n", encoding="utf-8", newline="")
    before_cfg = read_bytes(root / "refdes-project.yaml")
    status, payload = client.api_post(
        "/api/boards", {"op": "rename", "name": "board-b", "path": "ghost"}
    )
    assert status == 409, payload
    assert payload["kind"] == "folder_exists"
    assert payload["error"]
    assert read_bytes(root / "refdes-project.yaml") == before_cfg
    assert read_bytes(ghost / "keep.yaml") == b"items: []\n"
    assert (root / "items" / "brd-b").is_dir()


@pytest.mark.parametrize(
    "body,needle",
    [
        ({"op": "rename", "name": "ghost", "new_name": "x"}, "not declared"),
        ({"op": "rename", "name": "board-a", "new_name": "board-b"}, "already declared"),
        ({"op": "rename", "name": "board-a", "new_name": "shared-ws"}, "both a board and a workspace"),
        ({"op": "rename", "name": "board-a", "new_name": "a/b"}, "single path segment"),
        ({"op": "rename", "name": "board-a", "path": "brd-b"}, "path segments must be unique"),
    ],
)
def test_rename_refusals(served, body, needle):
    root, _app, client = served
    before = read_bytes(root / "refdes-project.yaml")
    status, payload = client.api_post("/api/boards", body)
    assert status == 422, payload
    assert needle in payload["error"], payload
    assert read_bytes(root / "refdes-project.yaml") == before


def test_rename_keeps_config_bytes_outside_the_boards_span(served):
    root, _app, client = served
    before = read_bytes(root / "refdes-project.yaml").decode("utf-8")
    status, _payload = client.api_post(
        "/api/boards", {"op": "rename", "name": "board-a", "new_name": "board-pwr"}
    )
    assert status == 200
    after = config_text(root)
    assert boards_span(after)[0] == boards_span(before)[0]
    # the key line and its entry comment moved, and the label kept the
    # author's quoting style (a rename rewrites the key line, not the entries)
    assert '    label: "Board A"' in boards_span(after)[1]
    assert "# power rails board" in boards_span(after)[1]


# ------------------------------------------- line-ending fidelity (Windows CI)
#
# The board route's own promise is that everything outside the boards: span
# keeps its EXACT bytes. On Windows a text-mode write/read turns LF into CRLF
# (and folds CRLF back to LF), so the fixtures write LF bytes verbatim and
# `config_text` reads raw. These tests pin the promise on a config that
# already uses CRLF, on Linux (file I/O with newline=""/bytes is identical on
# every platform), so the Windows-only skew is caught here.

def _write_project(root, eol: str) -> None:
    """Lay out the fixture project with the config's (and items'/seals')
    terminators set to `eol`, so a byte-identity assertion can prove a board
    operation preserved the file's own line-ending style."""
    write_project_config(root, SCHEMA)
    cfg = root / "refdes-project.yaml"
    cfg.write_bytes(cfg.read_bytes().replace(b"\n", eol.encode("utf-8")))
    a = root / "items" / "board-a"
    a.mkdir(parents=True)
    (a / "r.yaml").write_bytes(A_ITEMS.replace("\n", eol).encode("utf-8"))
    b = root / "items" / "brd-b"
    b.mkdir(parents=True)
    (b / "r.yaml").write_bytes(B_ITEMS.replace("\n", eol).encode("utf-8"))
    refdes = root / ".refdes"
    refdes.mkdir()
    (refdes / "log-seal-board-a.yaml").write_bytes(SEAL_A.replace("\n", eol).encode("utf-8"))
    (refdes / "log-seal-board-b.yaml").write_bytes(SEAL_B.replace("\n", eol).encode("utf-8"))


def test_the_item_fixture_writes_the_constant_bytes(tmp_path):
    # The board fixtures write their LF item/seal constants and then assert
    # `read_bytes(...) == <CONST>.encode()` (LF). A Windows text-mode write
    # turns LF into CRLF on disk, so that assertion fails there -- the exact
    # Windows-only failure of test_remove_force_keeps_the_history. Writing
    # with newline="\\r\\n" reproduces Windows text mode on Linux; the
    # fixtures write newline="" so the bytes on disk are the LF constant on
    # every platform.
    p = tmp_path / "r.yaml"
    with open(p, "w", encoding="utf-8", newline="\r\n") as fh:  # Windows text mode
        fh.write(B_ITEMS)
    assert p.read_bytes() == B_ITEMS.replace("\n", "\r\n").encode("utf-8")
    assert p.read_bytes() != B_ITEMS.encode("utf-8")  # the LF assertion breaks
    with open(p, "w", encoding="utf-8", newline="") as fh:  # the fixture fix
        fh.write(B_ITEMS)
    assert p.read_bytes() == B_ITEMS.encode("utf-8")


def test_config_text_returns_the_config_bytes_verbatim(tmp_path):
    # The byte-identity asserts compare config_text() with a raw
    # read_bytes().decode(); that is only fair if config_text hands back the
    # file's real terminators. A text-mode read_text() folds CRLF to LF, so a
    # CRLF config comes back LF and the comparison lies -- passing on Linux
    # while hiding the Windows skew.
    crlf = SCHEMA.replace("\n", "\r\n")
    (tmp_path / "refdes-project.yaml").write_bytes(crlf.encode("utf-8"))
    assert config_text(tmp_path) == crlf
    (tmp_path / "refdes-project.yaml").write_bytes(SCHEMA.encode("utf-8"))
    assert config_text(tmp_path) == SCHEMA  # an LF config stays LF


def test_a_crlf_config_keeps_its_line_endings_outside_the_boards_span(tmp_path):
    # A user's config that already uses CRLF: a rename must not touch a byte
    # of it outside the boards: span -- terminators included.
    _write_project(tmp_path, "\r\n")
    app = EditorApp(str(tmp_path / "refdes-project.yaml"), poll_interval=60)
    app.start()
    try:
        client = Client(app)
        cfg = tmp_path / "refdes-project.yaml"
        before = cfg.read_bytes()
        status, _payload = client.api_post(
            "/api/boards", {"op": "rename", "name": "board-a", "new_name": "board-pwr"}
        )
        assert status == 200, _payload
        after = cfg.read_bytes()
        assert b"\r\n" in after, "the rename folded the config to LF"
        assert boards_span(after.decode("utf-8"))[0] == boards_span(before.decode("utf-8"))[0]
        # config_text must agree with the raw read (the config_text fix)
        assert boards_span(config_text(tmp_path))[0] == boards_span(before.decode("utf-8"))[0]
    finally:
        app.stop()


def test_a_crlf_item_file_keeps_its_bytes_after_a_force_remove(tmp_path):
    # force-remove drops board-b from the registry and leaves its folder,
    # items and seal: brd-b/r.yaml (which names no board:) keeps its exact
    # CRLF bytes, and the config outside the boards: span is byte-identical.
    _write_project(tmp_path, "\r\n")
    app = EditorApp(str(tmp_path / "refdes-project.yaml"), poll_interval=60)
    app.start()
    try:
        client = Client(app)
        b_file = tmp_path / "items" / "brd-b" / "r.yaml"
        b_before = b_file.read_bytes()
        status, _payload = client.api_post(
            "/api/boards", {"op": "remove", "name": "board-b", "force": True}
        )
        assert status == 200, _payload
        assert b_file.read_bytes() == b_before == B_ITEMS.replace("\n", "\r\n").encode("utf-8")
        cfg = tmp_path / "refdes-project.yaml"
        assert boards_span(config_text(tmp_path))[0] == boards_span(
            cfg.read_bytes().decode("utf-8")
        )[0]
    finally:
        app.stop()


# ------------------------------------------------------------------- reorder

def test_reorder_persists_the_config_order(served):
    root, _app, client = served
    status, payload = client.api_post(
        "/api/boards", {"op": "reorder", "order": ["board-b", "board-a"]}
    )
    assert status == 200, payload
    assert board_names(payload) == ["board-b", "board-a"]
    span = boards_span(config_text(root))[1]
    assert span.index("board-b") < span.index("board-a")
    assert "# power rails board" in span  # entry comments travel with entries
    assert "token: A" in span


def test_reorder_requires_a_permutation(served):
    root, _app, client = served
    before = read_bytes(root / "refdes-project.yaml")
    for order in (["board-a"], ["board-a", "board-b", "board-c"], ["board-a", "board-a"]):
        status, payload = client.api_post("/api/boards", {"op": "reorder", "order": order})
        assert status == 422, (order, payload)
        assert "permutation" not in payload["error"]  # the message names the rule
        assert "exactly once" in payload["error"]
    assert read_bytes(root / "refdes-project.yaml") == before


# ------------------------------------------------------- gates and bad requests

def test_read_only_server_refuses_writes(project_root):
    app = EditorApp(str(project_root / "refdes-project.yaml"), poll_interval=60, read_only=True)
    app.start()
    try:
        client = Client(app)
        status, payload = client.api_get("/api/boards")
        assert status == 200
        before = read_bytes(project_root / "refdes-project.yaml")
        status, payload = client.api_post("/api/boards", {"op": "add", "name": "board-c"})
        assert status == 403, payload
        assert "board management is disabled" in payload["error"]
        assert read_bytes(project_root / "refdes-project.yaml") == before
    finally:
        app.stop()


def test_token_and_origin_gates_are_inherited(project_root):
    app = EditorApp(str(project_root / "refdes-project.yaml"), poll_interval=60)
    app.start()
    try:
        client = Client(app)
        body = json.dumps({"op": "add", "name": "board-c"}).encode("utf-8")
        # No launch token: the server's own gate answers before api.handle
        # ever sees the request.
        status, _headers, _data = client.request(
            "POST",
            "/api/boards",
            headers={
                "Content-Type": "application/json",
                "Origin": f"http://127.0.0.1:{app.port}",
            },
            body=body,
        )
        assert status == 403
        # Tokened, but no Origin: the same inherited 403.
        status, payload = client.api_post(
            "/api/boards", {"op": "add", "name": "board-c"}, origin=None
        )
        assert status == 403, payload
        assert (
            root_untouched(project_root / "refdes-project.yaml", "board-c") is True
        )
    finally:
        app.stop()


def root_untouched(config_path, needle: str) -> bool:
    return needle not in read_bytes(config_path).decode("utf-8")


def test_malformed_requests_are_400(served):
    root, _app, client = served
    before = read_bytes(root / "refdes-project.yaml")
    for body in (
        {"op": "spin"},
        {"op": "add"},
        {"op": "add", "name": 7},
        {"op": "remove", "name": "board-a", "force": "yes"},
        {"op": "reorder", "order": "board-a"},
        {"op": "rename", "name": "board-a", "new_name": []},
    ):
        status, payload = client.api_post("/api/boards", body)
        assert status == 400, (body, payload)
        assert payload["error"]
    assert read_bytes(root / "refdes-project.yaml") == before
