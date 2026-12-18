"""The editor's logical-file view of a split file (docs/design/file-splitting.md
§4, §7.3): `logical-file.js` shows ONE textarea over the logical text with
chunk tabs, and its save is `set_logical_text` carrying `expected_revisions`
for every chunk; `editor.js` threads the same chunk map through ordinary
per-item saves of a split item, advancing it from `chunk_revisions`.

Same posture as tests/test_editor_link_undo.py: no browser, the REAL served
modules under node over a small fake DOM and a fetch stub.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

STATIC = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "refdes", "serve", "static"
)
NODE = shutil.which("node")
NODE_TIMEOUT_S = 120

HARNESS = r"""
const STATIC = __STATIC__;
const url = (name) => `file://${STATIC}/${name}`;
const store = new Map();
globalThis.sessionStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: (k) => store.delete(k),
};

class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = []; this.attrs = {}; this.listeners = {}; this.dataset = {};
    this._text = ''; this.value = ''; this.disabled = false; this.hidden = false;
    this.selectionStart = 0; this.scrollTop = 0; this.scrollHeight = 0; this.style = {};
  }
  set className(v) { this._cls = v; }
  get className() { return this._cls || ''; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this.children.length ? this.children.map((c) => c.textContent).join('') : this._text;
  }
  appendChild(child) { child._parent = this; this.children.push(child); return child; }
  insertBefore(child) { return this.appendChild(child); }
  remove() {}
  setAttribute(name, value) { this.attrs[name] = value; }
  getAttribute(name) { return this.attrs[name]; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  fire(type, event = {}) {
    for (const fn of this.listeners[type] || []) fn(Object.assign({ type, target: this }, event));
  }
  click() { this.fire('click'); }
  setSelectionRange(a) { this.selectionStart = a; }
  focus() {} select() {}
  querySelector() { return null; }
  querySelectorAll() { return []; }
  closest() { return null; }
  get classList() { return { add() {}, remove() {}, toggle() {}, contains: () => false }; }
}
function hasCls(node, cls) { return (node.className || '').split(/\s+/).includes(cls); }
function findAll(node, cls) {
  const out = [];
  if (node && hasCls(node, cls)) out.push(node);
  for (const child of (node ? node.children : [])) out.push(...findAll(child, cls));
  return out;
}
const find = (node, cls) => findAll(node, cls)[0] || null;

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createTextNode: (t) => { const n = new FakeNode('#text'); n._text = t; return n; },
  querySelector: (sel) => (sel.includes('refdes-token') ? { content: 'tok' } : null),
  addEventListener: () => {},
  body: new FakeNode('body'),
};
globalThis.window = { addEventListener: () => {}, getComputedStyle: () => ({}) };
globalThis.requestAnimationFrame = (fn) => fn();

const posts = [];
let respond = () => ({ status: 200, payload: {} });
globalThis.fetch = async (path, init) => {
  if (init && init.method === 'POST') {
    const sent = JSON.parse(init.body);
    posts.push({ path, sent });
    const { status, payload } = respond(sent, posts.length);
    return { ok: status < 300, status, statusText: String(status), json: async () => payload };
  }
  return { ok: true, status: 200, statusText: 'OK', json: async () => ({ items: [] }) };
};

const lf = await import(url('logical-file.js'));
const results = {};

// ---- pure helpers
const text = 'a\nb\nc\nd\n';
results.helpers = {
  lineAt: [lf.lineAt(text, 0), lf.lineAt(text, 2), lf.lineAt(text, 7)],
  offsetOfLine: [lf.offsetOfLine(text, 0), lf.offsetOfLine(text, 2), lf.offsetOfLine(text, 9)],
  chunkAt: lf.chunkAtLine([{ path: 'p1', start_line: 0 }, { path: 'p2', start_line: 2 }], 3).path,
};

const splitItem = () => ({
  id: 'NOTE003', revision: 'chunk-rev',
  edit: {
    editable: true, file_revision: 'LOGICAL', logical_revision: 'LOGICAL',
    fields: {}, body: { editable: true }, links: {},
    split: {
      file: 'items/notes.md',
      logical_text: '---\nid: NOTE001\n---\none\n---\nid: NOTE003\n---\nthree\n',
      chunks: [
        { path: 'items/notes.md', part: 1, revision: 'r1', start_line: 0 },
        { path: 'items/notes.02.md', part: 2, revision: 'r2', start_line: 4 },
      ],
    },
  },
});

// ---- not split: no view
results.plain = lf.createLogicalFileView({ edit: { editable: true } }, 'X', () => {}) === null;

// ---- the view: one textarea, a tab per chunk, tabs jump the caret
let saved = 0;
const view = lf.createLogicalFileView(splitItem(), 'NOTE003', () => { saved += 1; });
const tabs = findAll(view.node, 'logical-tab');
results.view = {
  textareas: findAll(view.node, 'logical-text').length,
  tabs: tabs.map((t) => t.dataset.path),
  saveDisabled: view.save.disabled,
};
tabs[1].click();
results.view.caretAfterTab2 = view.area.selectionStart;
results.view.currentAfterTab2 = tabs[1].attrs['aria-selected'];

// ---- the save: whole text, logical revision, every chunk's revision
view.area.value = view.area.value.replace('three', 'THREE');
view.area.fire('input');
results.view.saveEnabledWhenDirty = !view.save.disabled;
respond = () => ({ status: 200, payload: { revision: 'L2', chunk_revisions: { 'items/notes.md': 's1', 'items/notes.02.md': 's2' } } });
await view.doSave();
results.save = { post: posts[0], saved };

// ---- a 409 names the chunk and shows the diff, nothing merged
respond = () => ({ status: 409, payload: { path: 'items/notes.02.md', diff: '@@ -1 +1 @@', message: 'conflict' } });
await view.doSave();
results.conflict = view.messages.textContent;

// ---- editor.js: a per-item save of a split item carries the chunk map,
// advanced from the response's chunk_revisions
posts.length = 0;
const { createEditor } = await import(url('editor.js'));
const drafts = await import(url('drafts.js'));
const editor = createEditor(splitItem(), 'NOTE003', () => {}, () => {});
// Two dirty fields: one Save posts one op per field, back to back, and the
// second must carry the map the first response advanced.
drafts.setDraftField('NOTE003', 'summary', 'x');
drafts.setDraftField('NOTE003', 'status', 'y');
let n = 0;
respond = () => { n += 1; return { status: 200, payload: { revision: `L${n}`, chunk_revisions: { 'items/notes.md': `c1-${n}`, 'items/notes.02.md': `c2-${n}` } } }; };
find(editor.saveBar || editor.node, 'save').click();
await new Promise((r) => setTimeout(r, 20));
results.editor = posts.map((p) => p.sent);

console.log(JSON.stringify(results));
"""


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_logical_file_view_and_split_item_saves():
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, f"node harness failed:\n{proc.stderr}"
    r = json.loads(proc.stdout.strip().splitlines()[-1])

    assert r["helpers"] == {"lineAt": [0, 1, 3], "offsetOfLine": [0, 4, 8], "chunkAt": "p2"}
    assert r["plain"] is True

    view = r["view"]
    assert view["textareas"] == 1  # one logical file = one textarea (§7.3)
    assert view["tabs"] == ["items/notes.md", "items/notes.02.md"]
    assert view["saveDisabled"] is True
    # tab 2 jumps the caret to line 4 of the logical text
    assert view["caretAfterTab2"] == len("---\nid: NOTE001\n---\none\n")
    assert view["currentAfterTab2"] == "true"
    assert view["saveEnabledWhenDirty"] is True

    post = r["save"]["post"]
    assert post["path"] == "/api/item/NOTE003/edit"
    assert post["sent"]["op"] == "set_logical_text"
    assert "THREE" in post["sent"]["text"]
    assert post["sent"]["expected_revision"] == "LOGICAL"
    assert post["sent"]["expected_revisions"] == {"items/notes.md": "r1", "items/notes.02.md": "r2"}
    assert r["save"]["saved"] == 1

    assert "items/notes.02.md changed on disk" in r["conflict"]
    assert "@@ -1 +1 @@" in r["conflict"]
    assert "nothing was merged" in r["conflict"]

    sent = r["editor"]
    assert len(sent) == 2, sent
    assert sent[0]["expected_revision"] == "LOGICAL"
    assert sent[0]["expected_revisions"] == {"items/notes.md": "r1", "items/notes.02.md": "r2"}
    assert sent[1]["expected_revision"] == "L1"
    assert sent[1]["expected_revisions"] == {"items/notes.md": "c1-1", "items/notes.02.md": "c2-1"}
