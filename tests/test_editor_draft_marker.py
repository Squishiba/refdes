"""The item list marks rows whose item has an unsaved draft.

Drafts are per item and survive an item switch (docs/design/editor-compact-
layout.md D7, drafts.js), but nothing showed WHICH items were still unsaved
once you switched away. A list row now carries a small "unsaved changes"
marker while its item's draft is dirty (drafts.js ``isDirty``, including a
draft that lives only in the sessionStorage mirror after a reload and has not
been opened), and the marker appears and disappears as the draft changes.

The contract, per scenario (node harness, the posture of
tests/test_serve_drafts_corruption.py: the real ``list.js`` + ``drafts.js``
under a sessionStorage/document/window stub; a reload is a fresh process over
the same seeded storage). One node process per scenario, seeded from argv:

- render: clean rows carry no marker; the first edit to an item marks its row;
  a discard clears it; the row DOM nodes are reused (no list rebuild).
- mutations: every drafts.js mutation path updates the marker -- an edit makes
  it appear, a Save (dropAppliedOp)/Discard (clearDraft)/link-undo
  (draftLinkCancel) back to clean makes it vanish. A pin and a revision stamp
  are not "unsaved changes" and never mark a clean row.
- recent: a Recent row marks in place alongside the All-items row for the same
  item (both are the DOM the user sees).
- reload: a dirty mirror that only sessionStorage holds marks its row with the
  item never opened, and the probe leaves drafts.js memory untouched.
- corrupt: reading dirtiness for the marker never runs the corrupt-mirror
  report -- opening the item is the single report, not the list probe.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = os.environ.get(
    "REFDES_STATIC",
    os.path.join(REPO_ROOT, "src", "refdes", "serve", "static"),
)

NODE = shutil.which("node")
NODE_TIMEOUT_S = 120

DRAFT_KEY = "refdes.draft.v1.{}"
CORRUPT_KEY = "refdes.draft.corrupt.v1.{}"
TRUNCATED = '{"revision":"r7","fields":{"title":"X"},"body":"half a d'

HARNESS = r"""
import { pathToFileURL } from 'node:url';
const [staticDir, scenario, seedJson] = process.argv.slice(2);
const seed = JSON.parse(seedJson);
const url = (name) => pathToFileURL(`${staticDir}/${name}`).href;

const store = new Map(Object.entries(seed.storage || {}));
const warnings = [];
globalThis.sessionStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { store.set(k, String(v)); },
  removeItem: (k) => { store.delete(k); },
};
globalThis.window = { addEventListener: () => {} };
globalThis.localStorage = { getItem: () => null, setItem: () => {}, removeItem: () => {} };
globalThis.location = { origin: 'http://127.0.0.1:8819', pathname: '/edit/' };

class FakeNode {
  constructor(tag) {
    this.tagName = String(tag || '').toUpperCase();
    this.children = [];
    this.attrs = {};
    this.dataset = {};
    this._cls = '';
    this._text = '';
  }
  set className(v) { this._cls = String(v); }
  get className() { return this._cls; }
  get classList() {
    const self = this;
    return {
      add(...names) { const s = new Set(self._classes()); for (const n of names) s.add(n); self._cls = [...s].join(' '); },
      remove(...names) { const d = new Set(names); self._cls = self._classes().filter((n) => !d.has(n)).join(' '); },
      contains(n) { return self._classes().includes(n); },
      toggle(n, force) { const on = force === undefined ? !self._classes().includes(n) : Boolean(force); if (on) self.classList.add(n); else self.classList.remove(n); return on; },
    };
  }
  _classes() { return (this.className || '').split(/\s+/).filter(Boolean); }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() { return this.children.length ? this.children.map((c) => c.textContent).join('') : this._text; }
  appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
  prepend(c) { c.parentNode = this; this.children.unshift(c); return c; }
  removeChild(c) { this.children = this.children.filter((x) => x !== c); c.parentNode = null; }
  remove() { if (this.parentNode) this.parentNode.removeChild(this); }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  addEventListener() {}
}

function findAll(root, cls) {
  const out = [];
  const walk = (n) => {
    if (n && (n.className || '').split(/\s+/).includes(cls)) out.push(n);
    for (const c of (n && n.children) || []) walk(c);
  };
  walk(root);
  return out;
}
function hasClass(n, cls) { return Boolean(n) && (n.className || '').split(/\s+/).includes(cls); }

const realWarn = console.warn;
console.warn = (...a) => { warnings.push(a.join(' ')); };

const body = new FakeNode('body');
globalThis.document = { body, createElement: (tag) => new FakeNode(tag) };

const list = await import(url('list.js'));
const drafts = await import(url('drafts.js'));

const ITEMS = [
  { handle: 'k1', id: 'REQ-001', type: 'requirement', title: 'One', board: 'b', workspace: 'w', stage: null, check: 'none' },
  { handle: 'k2', id: 'REQ-002', type: 'requirement', title: 'Two', board: 'b', workspace: 'w', stage: null, check: 'none' },
  { handle: 'k3', id: 'REQ-003', type: 'note', title: 'Three', board: null, workspace: 'w', stage: null, check: 'none' },
];
const PAYLOAD = { total: 3, items: ITEMS };

function rowsOf(container, cls) {
  return findAll(container, cls || 'all-items').flatMap((u) => findAll(u, 'item-row'));
}
// map id -> { li, dirty, mark: marker attrs }
function snapshot(container) {
  const out = {};
  for (const li of findAll(container, 'item-row')) {
    const id = findAll(li, 'item-id')[0];
    const mark = findAll(li, 'item-draft')[0];
    out[id ? id.textContent : '?'] = {
      li,
      dirty: hasClass(li, 'has-draft'),
      title: mark ? mark.getAttribute('title') : null,
      aria: mark ? mark.getAttribute('aria-label') : null,
    };
  }
  return out;
}

const results = {};

if (scenario === 'render') {
  const c = new FakeNode('div');
  list.renderList(c, PAYLOAD, {}, {});
  const before = snapshot(c);
  const nodesBefore = findAll(c, 'item-row');
  const initialDirty = Object.fromEntries(Object.entries(before).map(([k, v]) => [k, v.dirty]));
  const markTitle = before['REQ-001'].title;
  const markAria = before['REQ-001'].aria;
  drafts.setDraftField('k1', 'status', 'approved');
  const after = snapshot(c);
  drafts.clearDraft('k1');
  const cleared = snapshot(c);
  const nodesAfter = findAll(c, 'item-row');
  results.render = {
    initialDirty,
    afterDirty: Object.fromEntries(Object.entries(after).map(([k, v]) => [k, v.dirty])),
    clearedDirty: Object.fromEntries(Object.entries(cleared).map(([k, v]) => [k, v.dirty])),
    markTitle,
    markAria,
    nodesReused: nodesBefore.length === nodesAfter.length && nodesBefore.every((n, i) => n === nodesAfter[i]),
  };
}

if (scenario === 'mutations') {
  const c = new FakeNode('div');
  list.renderList(c, PAYLOAD, {}, {});
  const dirty = (id) => snapshot(c)[id].dirty;
  const m = {};
  drafts.setDraftField('k1', 'status', 'approved'); m.field = dirty('REQ-001');
  drafts.clearDraft('k1');
  drafts.setDraftBody('k1', 'typed'); m.body = dirty('REQ-001');
  drafts.clearDraft('k1');
  drafts.draftLinkAdd('k1', 'satisfies', 'REQ-003'); m.link_add = dirty('REQ-001');
  drafts.draftLinkCancel('k1', 'satisfies', 'REQ-003'); m.link_undo = dirty('REQ-001'); // back to clean
  drafts.setDraftField('k2', 'status', 'approved');
  drafts.dropAppliedOp('k2', { op: 'set_field', field: 'status' }, 'rev-1'); m.save = dirty('REQ-002');
  drafts.clearDraft('k2');
  drafts.addDraftPin('k3', { path: 'items/a.yaml', key: 'x' }); m.pin = dirty('REQ-003');
  drafts.stampRevision('k3', 'rev-9'); m.stamp = dirty('REQ-003');
  drafts.clearDraft('k3');
  results.mutations = m;
}

if (scenario === 'recent') {
  const c = new FakeNode('div');
  list.renderList(c, PAYLOAD, {}, { recent: ['k1', 'k2'] });
  const snap = snapshot(c);
  const recentLis = rowsOf(c, 'recent-list');
  const recentIds = recentLis.map((li) => findAll(li, 'item-id')[0].textContent);
  drafts.setDraftField('k1', 'status', 'approved');
  const recentAfter = {};
  for (const li of findAll(c, 'recent-list')[0] ? findAll(findAll(c, 'recent-list')[0], 'item-row') : []) {
    recentAfter[findAll(li, 'item-id')[0].textContent] = hasClass(li, 'has-draft');
  }
  const allAfter = {};
  for (const li of findAll(findAll(c, 'all-items')[0], 'item-row')) {
    allAfter[findAll(li, 'item-id')[0].textContent] = hasClass(li, 'has-draft');
  }
  results.recent = { recentIds, recentAfter, allAfter };
}

if (scenario === 'reload') {
  const c = new FakeNode('div');
  list.renderList(c, PAYLOAD, {}, {});
  const snap = snapshot(c);
  results.reload = {
    dirty: Object.fromEntries(Object.entries(snap).map(([k, v]) => [k, v.dirty])),
    memoryUntouched: drafts.hasAnyDraft() === false, // probe must not populate drafts.js memory
  };
}

if (scenario === 'corrupt') {
  const c = new FakeNode('div');
  list.renderList(c, PAYLOAD, {}, {});
  const snap = snapshot(c);
  const afterRender = {
    k1Dirty: snap['REQ-001'].dirty,
    warnings: warnings.length,
    keys: [...store.keys()].sort(),
    draftSlot: store.get('refdes.draft.v1.k1'),
  };
  drafts.getDraft('k1'); // opening the item is the single report
  results.corrupt = { ...afterRender, warningsAfterOpen: warnings.length };
}

console.warn = realWarn;
process.stdout.write(JSON.stringify(results));
"""


def _run(tmp_path, scenario: str, storage: dict) -> dict:
    if NODE is None:
        pytest.skip("no node on PATH to run the served editor modules")
    harness = tmp_path / "harness.mjs"
    harness.write_text(HARNESS, encoding="utf-8")
    seed = json.dumps({"storage": storage})
    proc = subprocess.run(
        [NODE, str(harness), STATIC, scenario, seed],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, f"node harness failed:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_clean_rows_carry_no_marker_and_an_edit_marks_only_that_row(tmp_path):
    r = _run(tmp_path, "render", {})["render"]
    # clean rows: no marker at all
    assert set(r["initialDirty"]) == {"REQ-001", "REQ-002", "REQ-003"}
    assert all(v is False for v in r["initialDirty"].values()), r["initialDirty"]
    # the marker carries a title and an accessible name
    assert r["markTitle"] == "unsaved changes"
    assert r["markAria"] == "unsaved changes"
    # the first edit marks exactly that item's row
    assert r["afterDirty"] == {"REQ-001": True, "REQ-002": False, "REQ-003": False}
    # a discard clears it
    assert all(v is False for v in r["clearedDirty"].values()), r["clearedDirty"]


def test_the_marker_updates_in_place_without_rebuilding_the_list(tmp_path):
    r = _run(tmp_path, "render", {})["render"]
    assert r["nodesReused"] is True, (
        "the list DOM was rebuilt to move the marker: the row nodes must be the "
        "same objects before and after a draft change (no scroll/focus jump)"
    )


def test_every_mutation_path_updates_the_marker(tmp_path):
    m = _run(tmp_path, "mutations", {})["mutations"]
    assert m["field"] is True
    assert m["body"] is True
    assert m["link_add"] is True
    assert m["link_undo"] is False, "undoing the last link op back to clean must clear the marker"
    assert m["save"] is False, "a Save (dropAppliedOp) that leaves the draft clean must clear the marker"
    assert m["pin"] is False, "a pin is not an unsaved change (drafts.js isDirty)"
    assert m["stamp"] is False, "a revision stamp is not an unsaved change (drafts.js isDirty)"


def test_a_recent_row_marks_in_place_alongside_the_all_items_row(tmp_path):
    r = _run(tmp_path, "recent", {})["recent"]
    assert "REQ-001" in r["recentIds"]
    assert r["recentAfter"]["REQ-001"] is True, "the Recent row must mark in place"
    assert r["allAfter"]["REQ-001"] is True, "the All-items row must mark in place"
    assert r["recentAfter"].get("REQ-002") is False
    assert r["allAfter"].get("REQ-002") is False


def test_a_mirror_only_in_session_storage_marks_its_row_without_opening(tmp_path):
    dirty = json.dumps({
        "revision": "r7", "fields": {"status": "approved"}, "body": None,
        "pins": [], "links": {"add": {}, "remove": {}},
    })
    clean = json.dumps({
        "revision": "r7", "fields": {}, "body": None,
        "pins": [], "links": {"add": {}, "remove": {}},
    })
    r = _run(tmp_path, "reload", {
        "refdes.draft.v1.k2": dirty,  # k2 dirty, never opened
        "refdes.draft.v1.k3": clean,  # k3 parses as a clean draft -> not dirty
    })["reload"]
    assert r["dirty"] == {"REQ-001": False, "REQ-002": True, "REQ-003": False}, r["dirty"]
    assert r["memoryUntouched"] is True, (
        "the marker probe opened drafts (populated the memory map): reading "
        "dirtiness must not touch what drafts.js persists"
    )


def test_reading_dirtiness_never_reports_a_corrupt_mirror(tmp_path):
    r = _run(tmp_path, "corrupt", {
        "refdes.draft.v1.k1": TRUNCATED,
    })["corrupt"]
    # the render probe reads the mirror: not dirty, no report, storage untouched
    assert r["k1Dirty"] is False, "a corrupt mirror is not a dirty draft (isDirty)"
    assert r["warnings"] == 0, "the marker probe ran the corrupt-mirror report"
    assert "refdes.draft.corrupt.v1.k1" not in r["keys"], "the probe wrote the recovery key"
    assert r["draftSlot"] == TRUNCATED, "the probe changed what drafts.js persists"
    # opening the item is the single report -- so reading dirtiness did not double it
    assert r["warningsAfterOpen"] == 1, (
        f"expected exactly one corrupt report from opening, saw {r['warningsAfterOpen']}"
    )
