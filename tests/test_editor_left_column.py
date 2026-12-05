"""The compact left column: list rows, Recent and the rail (W2a).

The design is docs/design/editor-compact-layout.md D1/D3. `list.js` renders the
two-line rows and the per-browser Recent block; `layout.js` owns the collapsed
rail and its localStorage choice. Like the other served-module tests
(test_editor_browse_tree.py), node imports the real modules with a tiny DOM
stub and asserts the markup and the persisted state. The row anchors, the
current filter query in their href, and the no-innerHTML rule remain pinned by
tests/test_serve_list_rows.py; these tests add the D3/Recent/rail behaviour.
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

class FakeNode {
  constructor(tag) {
    this.tagName = String(tag || '').toUpperCase();
    this.children = [];
    this.attrs = {};
    this.dataset = {};
    this.listeners = {};
    this.parentNode = null;
    this._text = '';
    this.value = '';
    this.type = '';
    this.href = '';
  }

  set className(value) { this._cls = String(value); }
  get className() { return this._cls || ''; }
  get classList() {
    const self = this;
    return {
      add(...names) {
        const set = new Set(self._classes());
        for (const name of names) set.add(name);
        self._cls = [...set].join(' ');
      },
      remove(...names) {
        const drop = new Set(names);
        self._cls = self._classes().filter((n) => !drop.has(n)).join(' ');
      },
      contains(name) { return self._classes().includes(name); },
      toggle(name, force) {
        const on = force === undefined ? !self._classes().includes(name) : Boolean(force);
        if (on) self.classList.add(name); else self.classList.remove(name);
        return on;
      },
    };
  }
  _classes() { return (this.className || '').split(/\s+/).filter(Boolean); }

  set textContent(value) { this._text = String(value); this.children = []; }
  get textContent() {
    return this.children.length
      ? this.children.map((child) => child.textContent).join('')
      : this._text;
  }

  appendChild(child) {
    child.parentNode = this;
    this.children.push(child);
    return child;
  }

  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  dispatchEvent(type, event = {}) {
    const detail = Object.assign({ type, target: this }, event);
    this.lastEvent = detail;
    for (const fn of this.listeners[type] || []) fn(detail);
    if (this.parentNode) this.parentNode.dispatchEvent(type, detail);
  }
  click() { this.dispatchEvent('click'); }
}

function findAll(root, cls) {
  const out = [];
  const walk = (node) => {
    if (node && (node.className || '').split(/\s+/).includes(cls)) out.push(node);
    for (const child of (node && node.children) || []) walk(child);
  };
  walk(root);
  return out;
}
function find(root, cls) { return findAll(root, cls)[0] || null; }
function hasClass(node, cls) { return Boolean(node) && (node.className || '').split(/\s+/).includes(cls); }

function storageStub(initial) {
  const map = new Map(Object.entries(initial || {}));
  return {
    getItem(key) { return map.has(key) ? map.get(key) : null; },
    setItem(key, value) { map.set(key, String(value)); },
    removeItem(key) { map.delete(key); },
    clear() { map.clear(); },
    keys() { return [...map.keys()]; },
  };
}

globalThis.document = { createElement: (tag) => new FakeNode(tag) };
globalThis.window = { addEventListener: () => {} };
globalThis.localStorage = storageStub();
globalThis.location = { origin: 'http://127.0.0.1:8812', pathname: '/edit/' };

const list = await import(url('list.js'));
const layout = await import(url('layout.js'));

const ITEMS = [
  { handle: 'k1', id: 'REQ-001', type: 'requirement', title: 'First line\nSecond line that should clamp', board: 'board-a', workspace: 'hw', stage: 'open', check: 'none' },
  { handle: 'k2', id: 'REQ-002', type: 'requirement', title: 'Second', board: 'board-a', workspace: 'hw', stage: 'satisfied', check: 'fail' },
  { handle: 'k3', id: 'REQ-003', type: 'note', title: 'Third', board: null, workspace: 'hw', stage: null, check: 'pass' },
];
const PAYLOAD = { total: 3, items: ITEMS };

function rowInfo(row) {
  const dot = find(row, 'item-dot');
  const id = find(row, 'item-id');
  const title = find(row, 'item-title');
  const meta = find(row, 'item-meta');
  const extraDot = dot ? dot._classes().filter((c) => c !== 'item-dot').join(' ') : null;
  return {
    dot: extraDot,
    id: id ? id.textContent : null,
    title: title ? { className: title.className, text: title.textContent } : null,
    meta: meta ? meta.textContent : null,
    selected: hasClass(row, 'selected'),
  };
}
function headers(container) {
  return findAll(container, 'list-header').map((head) => {
    const label = find(head, 'list-header-label');
    const count = find(head, 'list-header-count');
    return { label: label ? label.textContent : null, count: count ? count.textContent : null };
  });
}
function ids(rows) { return rows.map((row) => row.id); }

function render(payload, filters, options) {
  const container = new FakeNode('div');
  list.renderList(container, payload, filters, options);
  return {
    headers: headers(container),
    rows: findAll(container, 'item-row').map(rowInfo),
    recent: findAll(container, 'recent-list').flatMap((node) => findAll(node, 'item-row')).map(rowInfo),
    all: findAll(container, 'all-items').flatMap((node) => findAll(node, 'item-row')).map(rowInfo),
  };
}

const results = {};

results.rows = render(PAYLOAD, {}, {}).rows.map((row) => ({
  dot: row.dot, id: row.id, titleClass: row.title && row.title.className, title: row.title && row.title.text,
}));

results.board = {
  shown: render(PAYLOAD, {}, {}).rows[0].meta,
  filtered: render(PAYLOAD, { board: 'board-a' }, {}).rows[0].meta,
};

{
  const got = render(PAYLOAD, {}, { recent: ['k3', 'k1', 'k2', 'gone'] });
  results.recentOrder = {
    headers: got.headers,
    recent: ids(got.recent),
    all: ids(got.all),
  };
}

{
  const got = render(PAYLOAD, {}, { recent: ['gone'] });
  results.recentSkipped = { headers: got.headers, recent: ids(got.recent) };
}

{
  const got = render(PAYLOAD, { q: 'req' }, { recent: ['k1'] });
  results.recentNarrowed = { headers: got.headers, recent: ids(got.recent) };
}

{
  globalThis.localStorage.clear();
  const steps = [];
  for (const handle of ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'a']) {
    steps.push(list.rememberRecent(handle).slice());
  }
  const keyA = globalThis.localStorage.keys()[0] || null;
  const before = list.loadRecent();
  globalThis.location = { origin: 'http://127.0.0.1:9999', pathname: '/edit/' };
  const otherProject = list.loadRecent();
  globalThis.location = { origin: 'http://127.0.0.1:8812', pathname: '/edit/' };
  results.memory = {
    last: before,
    lastStep: steps[steps.length - 1],
    keyedOnOrigin: keyA,
    otherProject,
  };
}

{
  const st = storageStub({ 'refdes.editor.leftrail': '1' });
  const col = new FakeNode('div');
  const button = new FakeNode('button');
  layout.initRail(col, button, st);
  results.rail = {
    persisted: { rail: hasClass(col, 'rail'), expanded: button.getAttribute('aria-expanded') },
  };
  button.click();
  results.rail.afterCollapse = {
    rail: hasClass(col, 'rail'),
    stored: st.getItem('refdes.editor.leftrail'),
    expanded: button.getAttribute('aria-expanded'),
    title: button.getAttribute('title'),
  };
  const col2 = new FakeNode('div');
  const button2 = new FakeNode('button');
  layout.initRail(col2, button2, st);
  results.rail.reload = { rail: hasClass(col2, 'rail') };
  button2.click();
  results.rail.afterExpand = {
    rail: hasClass(col2, 'rail'),
    stored: st.getItem('refdes.editor.leftrail'),
  };
}

console.log(JSON.stringify(results));
"""


@pytest.fixture(scope="module")
def results():
    if NODE is None:
        pytest.skip("no node on PATH to run the served editor modules")
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, (
        f"node harness failed:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_rows_are_two_lines_with_a_status_dot_id_and_title(results):
    rows = results["rows"]
    assert [r["dot"] for r in rows] == ["warn", "bad", ""]
    assert [r["id"] for r in rows] == ["REQ-001", "REQ-002", "REQ-003"]
    assert all(r["titleClass"] and "item-title" in r["titleClass"].split() for r in rows)
    assert rows[0]["title"] == "First line\nSecond line that should clamp"


def test_the_title_carries_the_two_line_clamp_in_the_slice_stylesheet():
    with open(os.path.join(STATIC, "layout.css"), encoding="utf-8") as fh:
        css = fh.read()
    assert ".item-title" in css
    block = css.split(".item-title", 1)[1].split("}", 1)[0]
    assert "-webkit-line-clamp: 2" in block
    assert "overflow: hidden" in block


def test_the_board_is_shown_only_when_no_board_filter_is_active(results):
    shown = results["board"]["shown"]
    filtered = results["board"]["filtered"]
    assert "requirement" in shown and "board-a" in shown
    assert "requirement" in filtered and "board-a" not in filtered


def test_recent_shows_at_most_three_newest_present_items_above_all_items(results):
    got = results["recentOrder"]
    assert got["headers"] == [
        {"label": "Recent", "count": None},
        {"label": "All items", "count": "3"},
    ]
    assert got["recent"] == ["REQ-003", "REQ-001", "REQ-002"]
    assert got["all"] == ["REQ-001", "REQ-002", "REQ-003"]


def test_recent_is_hidden_when_every_entry_has_left_the_payload(results):
    got = results["recentSkipped"]
    assert [h["label"] for h in got["headers"]] == ["All items"]
    assert got["recent"] == []


def test_recent_is_hidden_when_a_filter_or_search_narrows_the_list(results):
    got = results["recentNarrowed"]
    assert "Recent" not in [h["label"] for h in got["headers"]]
    assert got["recent"] == []


def test_recent_remembers_eight_per_project_most_recent_first(results):
    got = results["memory"]
    assert len(got["last"]) == 8
    assert got["last"][0] == "a"
    assert got["lastStep"] == got["last"]
    assert got["keyedOnOrigin"] and "http://127.0.0.1:8812" in got["keyedOnOrigin"]
    assert got["otherProject"] == []


def test_the_rail_choice_is_restored_and_toggled_in_local_storage(results):
    rail = results["rail"]
    assert rail["persisted"] == {"rail": True, "expanded": "false"}
    assert rail["afterCollapse"] == {
        "rail": False,
        "stored": "0",
        "expanded": "true",
        "title": "Collapse the item list",
    }
    assert rail["reload"] == {"rail": False}
    assert rail["afterExpand"] == {"rail": True, "stored": "1"}
