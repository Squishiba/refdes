"""The LLM Review panel: template copy, dry-run validate, YAML import.

docs/design/browser-editor.md keeps the browser a thin client: the panel
copies a server-rendered prompt, pastes the LLM's YAML back, and the server
plans, validates and writes. The UI's own promises are the ones this file
pins — a template fetch scoped by board/workspace whose late answers cannot
stale-write the prompt box, a dry run that previews without eating the
user's paste, an import that hands the created id to the router, and server
validation text (hostile, LLM-shaped) rendered as literal text, never as
markup. There is no Node build step and no browser here (see
``test_serve_static.py``), so this drives the real ``review.js`` headless
under node -- the same posture as ``test_editor_create_workspace.py``: a
``FakeNode`` whose ``textContent`` is DOM-faithful (assigning text replaces
the children, so a render that clears-then-appends is exercised for real),
an injected stub ``apiFn``, a clipboard stub, and assertions on the requests
the panel actually sends.

Seven scenarios, one node process:

- template: mount fetches nothing; the load GET carries ``board``/``workspace``
  from the scope selects (options carry an explicit empty default value, as
  in the New Item form), the prompt lands in ``.review-prompt``, the
  clipboard stub receives it, ``.review-messages`` is ``role="alert"``.
- clipboard unavailable: the prompt is still displayed and the status tells
  the user to copy from the box; no scope lists means no scope selects.
- stale template: two overlapping loads, the first lands late — the prompt
  box keeps the newest scope's answer.
- validate: the POST body is ``{ text, board, workspace, dry_run: true }``,
  the banner previews the planned id/tasks/destination, the paste survives.
- import: ``dry_run: false``, ``onImported`` fires with the response, the
  banner links to ``#/items/<id>``, the textarea clears.
- rejection: every ``errors[]`` entry renders as literal text (a hostile
  ``<script>`` payload produces no SCRIPT node), and the pasted YAML is
  preserved for the fix-and-retry.
- empty paste: refused client-side, no request fired.
- double submit: both buttons disable in flight, a second click is ignored,
  both re-enable after.
- mounting: ``create.js`` appends the panel below the Create button without
  disturbing the New item form (Create still posts exactly once).
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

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
    if (this.tagName === 'SELECT') {
      const first = this.children.find((c) => c.tagName === 'OPTION');
      return first ? first.value : '';
    }
    return this._text;
  }
  set value(v) { this._value = String(v); }
  get options() { return this.children.filter((c) => c.tagName === 'OPTION'); }
  appendChild(child) { this.children.push(child); return child; }
  setAttribute(name, value) { this['attr_' + name] = value; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  dispatch(type) { for (const fn of this.listeners[type] || []) fn({ target: this }); }
  click() { this.dispatch('click'); }
  querySelectorAll(sel) {
    const out = [];
    const walk = (node) => {
      for (const child of node.children) {
        if (sel === '[data-field]' && child.dataset && child.dataset.field !== undefined) out.push(child);
        walk(child);
      }
    };
    walk(this);
    return out;
  }
  setSelectionRange() {}
  focus() {}
  select() {}
}

function find(node, cls) {
  if ((node.className || '').split(/\\s+/).includes(cls)) return node;
  for (const child of node.children) {
    const hit = find(child, cls);
    if (hit) return hit;
  }
  return null;
}

function everyNode(node, fn) {
  fn(node);
  for (const child of node.children) everyNode(child, fn);
}

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  querySelector: (sel) => (sel.includes('refdes-token') ? { content: 'tok' } : null),
};
globalThis.window = { addEventListener: () => {} };
globalThis.location = { hash: '' };

const copiedText = [];
const nav = { clipboard: { writeText: async (t) => { copiedText.push(t); } } };
Object.defineProperty(globalThis, 'navigator', { value: nav, configurable: true, writable: true });

const { createReviewPanel } = await import(url('review.js'));
const tick = (ms) => new Promise((r) => setTimeout(r, ms));
const results = {};

// -- template: scoped GET, prompt box, clipboard, role=alert
{
  const calls = [];
  const apiFn = async (path, init) => {
    calls.push({ path, init });
    return { prompt: 'REVIEW THIS PROJECT', board: 'MAIN', workspace: null, item_count: 12 };
  };
  const panel = createReviewPanel({ boards: ['MAIN', 'AUX'], workspaces: ['prod-a'], apiFn });
  results.mountedNoFetch = calls.length === 0;
  const board = find(panel, 'review-board');
  results.boardOptionValues = board.options.map((o) => o.value);
  board.value = 'MAIN';
  const ws = find(panel, 'review-workspace');
  ws.value = 'prod-a';
  find(panel, 'review-load').click();
  await tick(20);
  results.templateUrl = calls.length === 1 ? calls[0].path : null;
  results.promptShown = find(panel, 'review-prompt').value;
  results.promptReadonly = find(panel, 'review-prompt').readOnly === true;
  results.copiedToClipboard = copiedText.slice();
  const msgs = find(panel, 'review-messages');
  results.roleAlert = msgs.attr_role;
  results.copyStatus = msgs.textContent;
}

// -- clipboard unavailable: graceful status, prompt still shown, no scope selects
{
  Object.defineProperty(globalThis, 'navigator', { value: {}, configurable: true, writable: true });
  const panel = createReviewPanel({ apiFn: async () => ({ prompt: 'P2' }) });
  results.noScopeSelects =
    find(panel, 'review-board') === null && find(panel, 'review-workspace') === null;
  find(panel, 'review-load').click();
  await tick(20);
  results.noClipPrompt = find(panel, 'review-prompt').value;
  results.noClipStatus = find(panel, 'review-messages').textContent;
  Object.defineProperty(globalThis, 'navigator', { value: nav, configurable: true, writable: true });
}

// -- stale template: the older scope's answer lands late and must not write
{
  const gate = [];
  const apiFn = (path) => new Promise((resolve) => { gate.push({ path, resolve }); });
  const panel = createReviewPanel({ boards: ['A', 'B'], apiFn });
  const board = find(panel, 'review-board');
  board.value = 'A';
  find(panel, 'review-load').click();
  board.value = 'B';
  find(panel, 'review-load').click();
  await tick(10);
  results.staleUrls = gate.map((g) => g.path);
  gate[1].resolve({ prompt: 'SECOND' });
  await tick(10);
  gate[0].resolve({ prompt: 'FIRST' }); // lands late
  await tick(10);
  results.stalePromptKept = find(panel, 'review-prompt').value;
}

// -- validate then import on one panel with a recording apiFn
{
  const calls = [];
  const apiFn = async (path, init) => {
    const body = init.body; // apiFn is injected above api.js: the body is the object
    calls.push({ path, body });
    return {
      id: 'LOG-MAIN-042',
      key: 'sha256:abcd',
      destination: 'items/log.yaml',
      summary: 'five tasks',
      task_count: 5,
      dry_run: body.dry_run,
    };
  };
  const importedCalls = [];
  const panel = createReviewPanel({
    boards: ['MAIN'],
    workspaces: ['prod-a'],
    apiFn,
    onImported: (res) => { importedCalls.push(res.id); },
  });
  const input = find(panel, 'review-input');
  const paste = 'id: LOG-MAIN-042\\ntasks:\\n  - title: check\\n';
  input.value = paste;
  find(panel, 'review-board').value = 'MAIN';
  find(panel, 'review-workspace').value = 'prod-a';
  find(panel, 'review-validate').click();
  await tick(20);
  results.validateCall = calls[0];
  results.validateBanner = find(panel, 'review-messages').textContent;
  results.validateKeptPaste = input.value === paste;

  find(panel, 'review-import').click();
  await tick(20);
  results.importCall = calls[1];
  results.importedCalls = importedCalls;
  results.importLink = find(panel, 'review-item-link').href;
  results.importBanner = find(panel, 'review-messages').textContent;
  results.importClearedInput = input.value === '';
}

// -- rejection: every server error renders as literal text, paste survives
{
  const apiFn = async (path, init) => {
    const err = new Error('422 Unprocessable Entity');
    err.status = 422;
    err.payload = {
      error: 'review rejected',
      errors: ["<script>alert('x')</script> is not a log id", 'tasks[3]: missing title'],
    };
    throw err;
  };
  const panel = createReviewPanel({ apiFn });
  const input = find(panel, 'review-input');
  input.value = 'id: evil\\n';
  find(panel, 'review-import').click();
  await tick(20);
  results.errorRendered = find(panel, 'review-messages').textContent;
  results.errorKeptPaste = input.value === 'id: evil\\n';
  let sawScriptTag = false;
  everyNode(panel, (n) => { if (n.tagName === 'SCRIPT') sawScriptTag = true; });
  results.scriptTagInjected = sawScriptTag;
}

// -- empty paste: refused before any request
{
  const calls = [];
  const panel = createReviewPanel({ apiFn: async (path) => { calls.push(path); return {}; } });
  find(panel, 'review-import').click();
  find(panel, 'review-validate').click();
  await tick(20);
  results.emptyPasteRequests = calls.length;
  results.emptyPasteStatus = find(panel, 'review-messages').textContent;
}

// -- double submit: buttons disable in flight, second click ignored, re-enabled after
{
  const gate = [];
  const panel = createReviewPanel({
    apiFn: (path, init) => new Promise((resolve) => { gate.push({ resolve }); }),
  });
  find(panel, 'review-input').value = 'tasks: []\\n';
  find(panel, 'review-validate').click();
  await tick(10);
  results.busyDisabled = [
    find(panel, 'review-validate').disabled === true,
    find(panel, 'review-import').disabled === true,
  ];
  find(panel, 'review-import').click();
  find(panel, 'review-validate').click();
  await tick(10);
  results.busyRequests = gate.length;
  gate[0].resolve({ id: 'X-1', destination: 'items/x.yaml', task_count: 1 });
  await tick(10);
  results.afterEnabled = [
    find(panel, 'review-validate').disabled,
    find(panel, 'review-import').disabled,
  ];
}

// -- create.js mounts the panel below Create without disturbing the form
{
  const okRes = (payload) => ({ ok: true, status: 200, statusText: 'OK', json: async () => payload });
  const schema = {
    types: [{ name: 'requirement', prefix: 'REQ', label: 'Requirement', append_only: false, amends: false, fields: { text: { type: 'text', required: false, creatable: true, default: '' } } }],
    boards: ['MAIN'],
    workspaces: [],
    date_format: 'YYYY-MM-DD',
  };
  const createBodies = [];
  globalThis.fetch = async (path, init) => {
    if (path.includes('/api/create/preview')) return okRes({ id: 'REQ-001', destination: 'items/reqs.yaml' });
    if (path.includes('/api/items/create')) {
      createBodies.push(JSON.parse(init.body));
      return okRes({ id: 'REQ-001', path: 'items/reqs.yaml' });
    }
    return okRes(schema);
  };
  const { createForm } = await import(url('create.js'));
  const form = createForm({});
  await tick(50);
  const panel = find(form, 'review-panel');
  results.formMountsPanel = panel !== null;
  results.formReviewInput = find(form, 'review-input') !== null;
  results.panelBelowCreate =
    form.children.indexOf(find(form, 'create-save')) < form.children.indexOf(panel);
  results.formTypeSelectIntact = find(form, 'create-type') !== null;
  find(form, 'create-save').click();
  await tick(50);
  results.createStillPostsOnce = createBodies.length === 1;
}

console.log(JSON.stringify(results));
"""


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served review panel module")
def test_the_review_panel_copies_validates_and_imports_without_losing_the_users_text():
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        # node writes UTF-8; the panel's status text carries an em dash
        # ("Prompt loaded — ..."). A Windows runner decodes stdout with the
        # locale codec (cp1252) and mangles it, so decode as UTF-8.
        encoding="utf-8",
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    results = json.loads(proc.stdout.strip().splitlines()[-1])

    # mounting fetches nothing; the scope options carry an explicit empty
    # "(file default)" value before the registry keys, exactly as in create.js
    assert results["mountedNoFetch"] is True
    assert results["boardOptionValues"] == ["", "MAIN", "AUX"]

    # the load GET carries the chosen scope and the prompt lands in the box
    assert results["templateUrl"].startswith("/api/review/template?")
    assert "board=MAIN" in results["templateUrl"]
    assert "workspace=prod-a" in results["templateUrl"]
    assert results["promptShown"] == "REVIEW THIS PROJECT"
    assert results["promptReadonly"] is True
    assert results["copiedToClipboard"] == ["REVIEW THIS PROJECT"]
    assert results["roleAlert"] == "alert"
    assert "copied to clipboard" in results["copyStatus"]

    # no clipboard: the prompt is displayed and the status says copy from the box
    assert results["noClipPrompt"] == "P2"
    assert results["noClipStatus"] == "Prompt loaded — select and copy from the box"
    # a project with no boards/workspaces gets no scope selects at all
    assert results["noScopeSelects"] is True

    # the stale template answer for the superseded scope never writes the box
    assert "board=A" in results["staleUrls"][0]
    assert "board=B" in results["staleUrls"][1]
    assert results["stalePromptKept"] == "SECOND"

    # validate: exact body, preview banner, paste survives
    assert results["validateCall"]["path"] == "/api/review/import"
    assert results["validateCall"]["body"] == {
        "text": "id: LOG-MAIN-042\ntasks:\n  - title: check\n",
        "dry_run": True,
        "board": "MAIN",
        "workspace": "prod-a",
    }
    assert results["validateBanner"] == (
        "Valid: would create LOG-MAIN-042 with 5 review tasks in items/log.yaml"
    )
    assert results["validateKeptPaste"] is True

    # import: dry_run false, onImported fires, banner links the created item
    assert results["importCall"]["body"]["dry_run"] is False
    assert results["importCall"]["body"]["text"] == "id: LOG-MAIN-042\ntasks:\n  - title: check\n"
    assert results["importedCalls"] == ["LOG-MAIN-042"]
    assert results["importLink"] == "#/items/LOG-MAIN-042"
    assert "Imported LOG-MAIN-042" in results["importBanner"]
    assert results["importClearedInput"] is True

    # rejection: hostile text renders literally, the paste is preserved
    assert "<script>alert('x')</script> is not a log id" in results["errorRendered"]
    assert "tasks[3]: missing title" in results["errorRendered"]
    assert results["scriptTagInjected"] is False
    assert results["errorKeptPaste"] is True

    # empty paste is refused client-side, before any request
    assert results["emptyPasteRequests"] == 0
    assert "Paste the LLM reply first" in results["emptyPasteStatus"]

    # double-submit: disabled in flight, one request, re-enabled after
    assert results["busyDisabled"] == [True, True]
    assert results["busyRequests"] == 1
    assert results["afterEnabled"] == [False, False]

    # create.js mounts the panel below Create, form intact, Create posts once
    assert results["formMountsPanel"] is True
    assert results["formReviewInput"] is True
    assert results["panelBelowCreate"] is True
    assert results["formTypeSelectIntact"] is True
    assert results["createStillPostsOnce"] is True


def test_every_class_the_panel_builds_has_a_layout_rule():
    """The mishy-mashy regression: review.js builds the panel from .review-*
    classes, and there was no stylesheet for any of them, so the panel
    opened in browser-default styling (fixed-width textareas, inline
    selects, stacked jumble). Every class review.js builds must have a rule
    in review.css, and the editor page must load it.
    """
    css = open(os.path.join(STATIC, "review.css"), encoding="utf-8").read()
    js = open(os.path.join(STATIC, "review.js"), encoding="utf-8").read()
    built = set()
    for class_string in re.findall(r"el\('[a-z]+', '([^']+)'", js):
        tokens = class_string.split()
        # buttons are styled by .btn (style.css) plus the icon sizing rule
        # for .review-btn (icons.css); their per-action modifier names carry
        # no layout of their own and are exempt.
        if "btn" in tokens:
            continue
        built.update(t for t in tokens if t.startswith("review-"))
    assert built, "the scan must find the classes review.js builds"
    missing = sorted(c for c in built if ("." + c) not in css)
    assert not missing, f"classes review.js builds with no layout rule: {missing}"
    index = open(os.path.join(STATIC, "index.html"), encoding="utf-8").read()
    assert 'href="/edit/static/review.css"' in index, "the editor page must load review.css"
    # the layout promises that fix the jumble: full-width boxes and a
    # label-aligned scope grid (the defaults give a 180px textarea and
    # inline selects).
    assert "width: 100%" in css, "the text boxes must be full-width"
    assert "grid-template-columns: max-content" in css, "scope rows must align label to control"


def test_the_node_subprocess_decodes_its_stdout_as_utf8():
    """Guard for the Windows cp1252 decode: the panel prints an em dash in
    its status text ("Prompt loaded — ..."), and node writes UTF-8. A
    `subprocess.run(text=True)` with no `encoding=` decodes with the Windows
    runner's locale codec (cp1252) and mangles it, so the em-dash assertion
    fails there. Every `text=True` node run in this module must pin
    `encoding="utf-8"`; this scan fails before the fix lands and passes after.
    """
    source = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    offenders = []
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "run"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "subprocess"
        ):
            continue
        has_text = any(kw.arg == "text" for kw in node.keywords)
        has_encoding = any(kw.arg == "encoding" for kw in node.keywords)
        if has_text and not has_encoding:
            offenders.append(node.lineno)
    assert not offenders, f"subprocess.run(text=True) without encoding= at lines {offenders}"
