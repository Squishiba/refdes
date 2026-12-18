"""The Boards panel: add, rename, remove (with the not_empty confirm), reorder.

The board-management endpoints (GET/POST /api/boards) are the contract; the
panel is the thin client of docs/design/browser-editor.md's posture: the
server answers the config-ordered list, the panel re-renders from it verbatim
and never sorts, counts or validates with authority. The UI's own promises
are the ones this file pins -- the POST bodies it builds (optional fields
omitted, not empty), the 409 not_empty flow (server message shown verbatim,
"Remove anyway" offered only when the refusal lists a count, second POST with
force), the reorder body computed from the rendered order with the arrows
disabled at the ends, and the rename form sending only the fields that
actually changed. No browser and no Node build step (see test_serve_static.py),
so this drives the real ``boards.js`` headless under node -- the same posture
as ``test_editor_review_ui.py``: a FakeNode with DOM-faithful textContent, an
injected stub ``api``, and assertions on the requests the panel sends.

The last test is the class-parity pin (the lesson of PR #526): every class
name the panel builds in any state must have a rule in ``boards.css``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess

import pytest

STATIC = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "refdes", "serve", "static"
)

NODE = shutil.which("node")

NODE_TIMEOUT_S = 120

HARNESS = """
const STATIC = __STATIC__;
const url = (name) => `file://${STATIC}/${name}`;

class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.listeners = {};
    this.dataset = {};
    this._text = '';
  }
  set className(v) { this._cls = v; }
  get className() { return this._cls || ''; }
  // DOM-faithful: assigning textContent replaces every child with one text
  // node, so reading it back yields the assigned text and the old children
  // are gone. (The clear-then-append render path depends on this.)
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this.children.length
      ? this.children.map((c) => c.textContent).join('')
      : this._text;
  }
  get value() {
    if (this._value !== undefined) return this._value;
    return this._text;
  }
  set value(v) { this._value = String(v); }
  appendChild(child) { this.children.push(child); return child; }
  setAttribute(name, value) { this['attr_' + name] = value; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  dispatch(type) { for (const fn of this.listeners[type] || []) fn({ target: this }); }
  click() { this.dispatch('click'); }
  focus() {}
}

function find(node, cls) {
  if ((node.className || '').split(/\\s+/).includes(cls)) return node;
  for (const child of node.children) {
    const hit = find(child, cls);
    if (hit) return hit;
  }
  return null;
}

function findAll(node, cls, out = []) {
  if ((node.className || '').split(/\\s+/).includes(cls)) out.push(node);
  for (const child of node.children) findAll(child, cls, out);
  return out;
}

function rowOf(panel, name) {
  return findAll(panel, 'boards-row').find((r) => r.dataset.board === name);
}

// every class the panel builds, in every state a scenario reaches
const classSet = new Set();
function collect(node) {
  for (const cls of String(node.className || '').split(/\\s+/)) if (cls) classSet.add(cls);
  for (const child of node.children) collect(child);
}

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  querySelector: (sel) => (sel.includes('refdes-token') ? { content: 'tok' } : null),
};
globalThis.window = {
  addEventListener: () => {},
  dispatched: [],
  dispatchEvent(event) { globalThis.window.dispatched.push(event.type); },
};
globalThis.location = { hash: '' };

const { createBoardsPanel } = await import(url('boards.js'));
const tick = (ms) => new Promise((r) => setTimeout(r, ms));
const results = {};

const BOARDS = [
  { name: 'alpha', label: 'Alpha Board', path: 'alpha-b', item_count: 0 },
  { name: 'beta', label: '', path: 'beta', item_count: 7 },
  { name: 'gamma', label: 'gamma', path: 'gamma', item_count: 2 },
];
const GET_OK = () => ({
  project_file: 'refdes-project.yaml',
  item_layout: 'flat',
  boards: BOARDS.map((b) => ({ ...b })),
  workspaces: ['prod-a', 'lab'],
});

// -- mount: GET, config order, labels/paths/counts, arrows disabled at ends
{
  const calls = [];
  const panel = createBoardsPanel({ api: async (path, init) => {
    calls.push({ path, init });
    return GET_OK();
  } });
  await tick(20);
  results.getMethod = calls.length === 1 && calls[0].path === '/api/boards'
    && (calls[0].init === undefined || calls[0].init.method === 'GET');
  results.rowOrder = findAll(panel, 'boards-row').map((r) => r.dataset.board);
  results.names = findAll(panel, 'boards-name').map((n) => n.textContent);
  results.paths = findAll(panel, 'boards-path').map((n) => n.textContent);
  results.counts = findAll(panel, 'boards-count').map((n) => n.textContent);
  results.meta = find(panel, 'boards-meta').textContent;
  const rows = findAll(panel, 'boards-row');
  results.upDisabledFirst = find(rows[0], 'boards-up').disabled === true;
  results.downDisabledLast = find(rows[2], 'boards-down').disabled === true;
  results.upEnabledMiddle = find(rows[1], 'boards-up').disabled === false;
  results.downEnabledFirst = find(rows[0], 'boards-down').disabled === false;
  collect(panel);
}

// -- add: full body, then name-only (optionals omitted), success + rebuild
{
  const posts = [];
  const panel = createBoardsPanel({ api: async (path, init) => {
    if (init && init.method === 'POST') {
      posts.push(init.body);
      return { boards: [...BOARDS, { name: 'aux', label: 'Aux', path: 'aux-b', item_count: 0 }] };
    }
    return GET_OK();
  } });
  await tick(20);
  find(panel, 'boards-add-name').value = 'aux';
  find(panel, 'boards-add-label').value = 'Aux';
  find(panel, 'boards-add-path').value = 'aux-b';
  find(panel, 'boards-add-btn').click();
  await tick(20);
  results.addBody = posts[0];
  results.addRows = findAll(panel, 'boards-row').length;
  results.addStatus = find(panel, 'boards-status').textContent;
  results.addStatusGood = find(panel, 'boards-status').className.includes('good');
  results.rebuiltFired = globalThis.window.dispatched.includes('refdes:rebuilt');
  collect(panel);

  find(panel, 'boards-add-name').value = 'solo';
  find(panel, 'boards-add-btn').click();
  await tick(20);
  results.addNameOnlyBody = posts[1];

  // empty name: refused client-side, no request
  const postsBefore = posts.length;
  find(panel, 'boards-add-name').value = '   ';
  find(panel, 'boards-add-btn').click();
  await tick(20);
  results.emptyNamePosts = posts.length - postsBefore;
  results.emptyNameStatus = find(panel, 'boards-status').textContent;
  collect(panel);
}

// -- 422: the server's error text verbatim, in the red status
{
  const panel = createBoardsPanel({ api: async (path, init) => {
    if (init && init.method === 'POST') {
      const err = new Error('422 Unprocessable Entity');
      err.status = 422;
      err.payload = { error: 'board name \\"alpha\\" is already registered' };
      throw err;
    }
    return GET_OK();
  } });
  await tick(20);
  find(panel, 'boards-add-name').value = 'alpha';
  find(panel, 'boards-add-btn').click();
  await tick(20);
  results.status422 = find(panel, 'boards-status').textContent;
  results.status422Bad = find(panel, 'boards-status').className.includes('bad');
  collect(panel);
}

// -- remove: confirm, 409 not_empty (count + Remove anyway), force=true
{
  const posts = [];
  let refusal = { status: 409, payload: { kind: 'not_empty', item_count: 3, error: 'beta still holds 3 items' } };
  const panel = createBoardsPanel({ api: async (path, init) => {
    if (init && init.method === 'POST') {
      posts.push(init.body);
      if (posts.length === 1 && refusal) {
        const err = new Error('409 Conflict');
        err.status = refusal.status;
        err.payload = refusal.payload;
        throw err;
      }
      return { boards: BOARDS.filter((b) => b.name !== 'beta').map((b) => ({ ...b })) };
    }
    return GET_OK();
  } });
  await tick(20);
  find(rowOf(panel, 'beta'), 'boards-remove').click();
  await tick(10);
  results.confirmOpen = find(rowOf(panel, 'beta'), 'boards-confirm') !== null;
  results.forceBeforeRefusal = find(panel, 'boards-force') === null;
  collect(panel);
  find(rowOf(panel, 'beta'), 'boards-confirm-remove').click();
  await tick(20);
  results.removeBody = posts[0];
  results.refusalStatus = find(panel, 'boards-status').textContent;
  results.countLine = find(rowOf(panel, 'beta'), 'boards-confirm-count').textContent;
  results.forceOffered = find(panel, 'boards-force') !== null;
  collect(panel);
  find(panel, 'boards-force').click();
  await tick(20);
  results.forceBody = posts[1];
  results.rowsAfterRemove = findAll(panel, 'boards-row').map((r) => r.dataset.board);
  collect(panel);

  // a 409 that does NOT list a count must not offer the force affordance
  const posts2 = [];
  refusal = { status: 409, payload: { kind: 'not_empty', error: 'beta is referenced by the release gate' } };
  const panel2 = createBoardsPanel({ api: async (path, init) => {
    if (init && init.method === 'POST') {
      posts2.push(init.body);
      const err = new Error('409 Conflict');
      err.status = 409;
      err.payload = refusal.payload;
      throw err;
    }
    return GET_OK();
  } });
  await tick(20);
  find(rowOf(panel2, 'beta'), 'boards-remove').click();
  find(rowOf(panel2, 'beta'), 'boards-confirm-remove').click();
  await tick(20);
  results.noCountStatus = find(panel2, 'boards-status').textContent;
  results.noCountForce = find(panel2, 'boards-force') === null;
  collect(panel2);
}

// -- rename: only the changed field is sent; no change sends nothing
{
  const posts = [];
  const panel = createBoardsPanel({ api: async (path, init) => {
    if (init && init.method === 'POST') {
      posts.push(init.body);
      return { boards: GET_OK().boards };
    }
    return GET_OK();
  } });
  await tick(20);
  find(rowOf(panel, 'beta'), 'boards-rename').click();
  await tick(10);
  const nameInput = find(panel, 'boards-rename-name');
  const pathInput = find(panel, 'boards-rename-path');
  results.renamePrefill = [nameInput.value, pathInput.value];
  collect(panel);
  nameInput.value = 'beta2';
  find(panel, 'boards-save').click();
  await tick(20);
  results.renameNameBody = posts[0];

  find(rowOf(panel, 'beta'), 'boards-rename').click();
  await tick(10);
  find(panel, 'boards-rename-path').value = 'b2';
  find(panel, 'boards-save').click();
  await tick(20);
  results.renamePathBody = posts[1];

  const postsBefore = posts.length;
  find(rowOf(panel, 'beta'), 'boards-rename').click();
  await tick(10);
  find(panel, 'boards-save').click(); // nothing edited: close, send nothing
  await tick(20);
  results.renameNoopPosts = posts.length - postsBefore;
  results.renameNoopClosed = find(panel, 'boards-rename-form') === null;
  find(rowOf(panel, 'beta'), 'boards-rename').click();
  await tick(10);
  find(panel, 'boards-cancel').click();
  await tick(10);
  results.renameCancelClosed = find(panel, 'boards-rename-form') === null;
}

// -- reorder: body is the rendered order with the row moved; bare-list POST
{
  const posts = [];
  const panel = createBoardsPanel({ api: async (path, init) => {
    if (init && init.method === 'POST') {
      posts.push(init.body);
      // the POST answers with the board list itself, not wrapped: the panel
      // must accept that shape (the contract says \\"200 board list\\")
      return [{ name: 'alpha', label: '', path: 'alpha-b', item_count: 0 },
              { name: 'gamma', label: '', path: 'gamma', item_count: 2 },
              { name: 'beta', label: '', path: 'beta', item_count: 7 }];
    }
    return GET_OK();
  } });
  await tick(20);
  find(rowOf(panel, 'gamma'), 'boards-up').click();
  await tick(20);
  results.reorderBody = posts[0];
  results.orderAfterReorder = findAll(panel, 'boards-row').map((r) => r.dataset.board);
}

// -- empty registry and a failed GET
{
  const panel = createBoardsPanel({ api: async () => ({
    project_file: 'refdes-project.yaml', item_layout: 'workspace', boards: [], workspaces: [],
  }) });
  await tick(20);
  results.emptyShown = find(panel, 'boards-empty') !== null;
  results.emptyRows = findAll(panel, 'boards-row').length === 0;
  collect(panel);
  const bad = createBoardsPanel({ api: async () => {
    // the real api.js puts payload.error in the Error's message (api.js:17)
    const err = new Error('the project file is locked');
    err.status = 500;
    err.payload = { error: 'the project file is locked' };
    throw err;
  } });
  await tick(20);
  results.metaFailure = find(bad, 'boards-meta').textContent;
  results.metaFailureBad = find(bad, 'boards-meta').className.includes('bad');
  collect(bad);
}

results.classes = [...classSet].sort();
console.log(JSON.stringify(results));
"""


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served boards panel module")
def test_the_boards_panel_sends_the_contract_bodies_and_renders_the_servers_answers():
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    results = json.loads(proc.stdout.strip().splitlines()[-1])

    # mount: one GET, rows in config order, label (name) / path / count shown
    assert results["getMethod"] is True
    assert results["rowOrder"] == ["alpha", "beta", "gamma"]
    assert results["names"] == ["Alpha Board (alpha)", "beta", "gamma"]
    assert results["paths"] == ["alpha-b", "beta", "gamma"]
    assert results["counts"] == ["0 items", "7 items", "2 items"]
    assert "refdes-project.yaml" in results["meta"]
    assert "flat" in results["meta"]
    assert "prod-a" in results["meta"]

    # the add body carries only what was typed; success re-renders and fires
    # the shell's rebuild signal so the sidebar scope refetches
    assert results["addBody"] == {"op": "add", "name": "aux", "label": "Aux", "path": "aux-b"}
    assert results["addRows"] == 4
    assert results["addStatus"] == "Added board aux."
    assert results["addStatusGood"] is True
    assert results["rebuiltFired"] is True
    assert results["addNameOnlyBody"] == {"op": "add", "name": "solo"}
    # an empty name is refused client-side before any request
    assert results["emptyNamePosts"] == 0
    assert results["emptyNameStatus"] == "A board needs a name."

    # 422: the server's message verbatim, red
    assert results["status422"] == 'board name "alpha" is already registered'
    assert results["status422Bad"] is True

    # remove: confirm, force:false first, then the not_empty refusal
    assert results["confirmOpen"] is True
    assert results["forceBeforeRefusal"] is True
    assert results["removeBody"] == {"op": "remove", "name": "beta", "force": False}
    assert results["refusalStatus"] == "beta still holds 3 items"
    assert "3" in results["countLine"]
    assert "beta still holds 3 items" in results["countLine"]
    assert results["forceOffered"] is True
    assert results["forceBody"] == {"op": "remove", "name": "beta", "force": True}
    assert results["rowsAfterRemove"] == ["alpha", "gamma"]
    # a refusal without a count does NOT offer the force affordance
    assert results["noCountStatus"] == "beta is referenced by the release gate"
    assert results["noCountForce"] is True

    # rename: the form prefills; only changed fields are sent
    assert results["renamePrefill"] == ["beta", "beta"]
    assert results["renameNameBody"] == {"op": "rename", "name": "beta", "new_name": "beta2"}
    assert results["renamePathBody"] == {"op": "rename", "name": "beta", "path": "b2"}
    assert results["renameNoopPosts"] == 0
    assert results["renameNoopClosed"] is True
    assert results["renameCancelClosed"] is True

    # reorder: the rendered order with the row moved; a bare-list POST body is
    # accepted and re-rendered
    assert results["reorderBody"] == {"op": "reorder", "order": ["alpha", "gamma", "beta"]}
    assert results["orderAfterReorder"] == ["alpha", "gamma", "beta"]

    # empty registry, and a failed GET says so in the meta line
    assert results["emptyShown"] is True
    assert results["emptyRows"] is True
    assert results["metaFailure"] == "Could not load the boards: the project file is locked"
    assert results["metaFailureBad"] is True


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served boards panel module")
def test_every_class_the_panel_builds_has_a_layout_rule():
    """PR #526's lesson: a class the panel builds with no stylesheet rule is
    an unstyled panel that only the browser notices. Drive the panel through
    every state (add form, rename form, confirm, force refusal, success and
    failure statuses, empty list, failed load) and pin that every class name
    it produced has a rule in boards.css (plus style.css for the shared ones
    on the allowlist)."""
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    results = json.loads(proc.stdout.strip().splitlines()[-1])
    with open(os.path.join(STATIC, "boards.css"), encoding="utf-8") as fh:
        css = fh.read()
    with open(os.path.join(STATIC, "style.css"), encoding="utf-8") as fh:
        shared_css = fh.read()

    SHARED = {"detail-block"}  # style.css owns these; the panel reuses them
    for cls in results["classes"]:
        if cls in SHARED:
            assert re.search(rf"\.{cls}(?![a-z0-9-])", shared_css), (
                f"{cls} is not defined by style.css -- it belongs in boards.css"
            )
            continue
        assert re.search(rf"\.{cls}(?![a-z0-9-])", css), (
            f"boards.js builds .{cls} but boards.css has no rule for it"
        )


def test_the_shell_routes_and_links_the_boards_panel():
    """The route, the sidebar entry and the stylesheet link, pinned in the
    served sources (the same text-check posture as test_serve_static.py)."""
    with open(os.path.join(STATIC, "app.js"), encoding="utf-8") as fh:
        app = fh.read()
    assert "import { createBoardsPanel } from './boards.js';" in app
    assert "path === '#/boards'" in app
    assert "route.name === 'boards'" in app
    assert "detailPane.appendChild(createBoardsPanel())" in app

    with open(os.path.join(STATIC, "filters.js"), encoding="utf-8") as fh:
        filters = fh.read()
    assert "location.hash = '#/boards';" in filters
    assert "boards-open" in filters

    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    assert 'href="/edit/static/boards.css"' in html
    assert html.index('href="/edit/static/style.css"') < html.index('href="/edit/static/boards.css"'), (
        "boards.css must load after style.css (the shared custom properties)"
    )
    assert os.path.isfile(os.path.join(STATIC, "boards.css"))
