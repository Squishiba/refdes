"""The link editor in the side panel's Links tab (design D9, slice W5).

docs/design/editor-compact-layout.md D9 replaces the per-verb candidate lists
with one row per editable verb: the verb and its declared target type(s), an
add button that opens a type-ahead, and the item's links as chips -- pending
adds green, pending removes struck through, each with an undo. The add popup
caps at eight results, puts same-board items first, greys out already-linked
items, and lists nothing until the author types; arrows move, Enter picks,
Escape closes and returns focus to the add button. Incoming links are
read-only ``verb  ID  title`` rows whose ids are links.

The data flow is the old picker's, checked here so the rework cannot drift:
candidates come from the real ``candidatesFor`` (the schema decides the
types), adds and removes are the real draft ops, the editor sends the
candidate's handle (never a composite), and a removal names the target as the
item writes it. The popup and its typed text survive a rebuild because
links.js keeps them by item and verb (update.js restores the focus by
``data-edit-key``).

Same posture as the other editor harnesses: no browser, the REAL served
modules under node -- links.js over the real drafts.js and pickers.js -- with
a small DOM stub. One node process.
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
function storage() {
  return {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  };
}
globalThis.sessionStorage = storage();
globalThis.localStorage = storage();

class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.attrs = {};
    this.listeners = {};
    this._text = '';
    this.value = '';
    this.type = '';
    this.disabled = false;
    this.hidden = false;
    this.href = '';
    this.placeholder = '';
    this.parentNode = null;
  }
  set className(v) { this._cls = String(v); }
  get className() { return this._cls || ''; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this.children.length
      ? this.children.map((c) => c.textContent).join('')
      : this._text;
  }
  appendChild(child) {
    if (child.parentNode) child.parentNode.children = child.parentNode.children.filter((c) => c !== child);
    child.parentNode = this;
    this.children.push(child);
    return child;
  }
  remove() {
    if (this.parentNode) this.parentNode.children = this.parentNode.children.filter((c) => c !== this);
  }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null;
  }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  dispatchEvent(event = {}) {
    const detail = Object.assign({ type: event.type, target: this, preventDefault() {}, stopPropagation() {} }, event);
    for (const fn of this.listeners[detail.type] || []) fn(detail);
    return true;
  }
  fire(type, event = {}) { this.dispatchEvent(Object.assign({ type }, event)); }
  click() { this.fire('click'); }
  focus() { globalThis.document.activeElement = this; }
  contains(node) {
    let cursor = node;
    while (cursor) {
      if (cursor === this) return true;
      cursor = cursor.parentNode;
    }
    return false;
  }
  querySelectorAll(selector) {
    const out = [];
    const walk = (node) => {
      for (const child of node.children) {
        if (matches(child, selector)) out.push(child);
        walk(child);
      }
    };
    walk(this);
    return out;
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
}

function matches(node, selector) {
  for (const part of selector.split(',').map((s) => s.trim())) {
    let tag = null;
    let cls = null;
    let attr = null;
    if (part.startsWith('[') && part.endsWith(']')) attr = part.slice(1, -1);
    else if (part.includes('.')) { [tag, cls] = part.split('.'); }
    else tag = part;
    if (attr && node.getAttribute(attr) !== null) return true;
    if (tag && node.tagName !== tag.toUpperCase()) continue;
    if (cls && !(node.className || '').split(/\s+/).includes(cls)) continue;
    if (tag || cls) return true;
  }
  return false;
}

function hasCls(node, cls) {
  const tokens = (node.className || '').split(/\s+/);
  return cls.split(/\s+/).every((t) => tokens.includes(t));
}
function findAll(root, cls) {
  const out = [];
  const walk = (node) => {
    if (node && hasCls(node, cls)) out.push(node);
    for (const child of (node && node.children) || []) walk(child);
  };
  walk(root);
  return out;
}
function find(root, cls) { return findAll(root, cls)[0] || null; }
function findById(root, id) {
  return findAll(root, 'link-option').find(
    (o) => (find(o, 'link-opt-id') || {}).textContent === id
  ) || null;
}

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createTextNode: (text) => ({ nodeType: 3, textContent: String(text) }),
  querySelector: (sel) => (sel.includes('refdes-token') ? { content: 'tok' } : null),
  activeElement: null,
  body: new FakeNode('body'),
};
globalThis.window = { addEventListener: () => {} };

// The candidate universe. /api/items answers like the real list endpoint:
// the type narrows, limit slices, total stays the full match count.
let UNIVERSE = [];
globalThis.fetch = async (path) => {
  const p = String(path);
  if (p.startsWith('/api/items')) {
    const params = new URLSearchParams(p.includes('?') ? p.split('?')[1] : '');
    const type = params.get('type');
    const cap = params.has('limit') ? Number(params.get('limit')) : 500;
    const matched = type ? UNIVERSE.filter((r) => r.type === type) : UNIVERSE;
    return {
      ok: true, status: 200, statusText: 'OK',
      json: async () => ({ items: matched.slice(0, cap), total: matched.length }),
    };
  }
  return { ok: true, status: 200, statusText: 'OK', json: async () => ({}) };
};

const { createLinksSection } = await import(url('links.js'));
const drafts = await import(url('drafts.js'));

const tick = (ms) => new Promise((r) => setTimeout(r, ms));
const snapshot = (handle) => JSON.parse(JSON.stringify(drafts.getDraft(handle).links));
const chipIds = (root) => findAll(root, 'link-chip-id').map((n) => n.textContent);
const optionIds = (root) =>
  findAll(root, 'link-option').map((o) => (find(o, 'link-opt-id') || {}).textContent);

function editItem(handle, links, extra = {}) {
  return {
    id: handle,
    handle,
    key: extra.key || null,
    board: extra.board || 'power',
    links: { outgoing: {}, incoming: extra.incoming || {} },
    edit: { links },
  };
}

const BASE = [
  { id: 'BND-001', handle: 'h-BND-001', key: 'k1', title: 'Thermal bound', type: 'bound', board: 'power' },
  { id: 'BND-002', handle: 'h-BND-002', key: 'k2', title: 'Voltage bound', type: 'bound', board: 'power' },
  { id: 'BND-009', handle: 'h-BND-009', key: 'k9', title: 'Linked bound', type: 'bound', board: 'power' },
  { id: 'BND-010', handle: 'h-BND-010', key: 'k10', title: 'Other board bound', type: 'bound', board: 'thermal' },
  { id: 'BND-020', handle: 'h-BND-020', key: 'k20', title: 'Same board bound', type: 'bound', board: 'power' },
  { id: 'REQ-001', handle: 'h-REQ-001', key: 'kr', title: 'Self', type: 'requirement', board: 'power' },
];

function openAndType(section, text) {
  find(section, 'link-add-btn').click();
  const input = find(section, 'link-search');
  input.value = text;
  input.fire('input');
  return input;
}

const results = {};
async function run(name, fn) {
  try {
    results[name] = await fn();
  } catch (e) {
    results[name] = { error: String((e && e.stack) || e) };
  }
}

// ---- chips, pending states and their undo
await run('chips', async () => {
  UNIVERSE = BASE;
  drafts.clearDraft('REQ-001');
  const item = editItem('REQ-001', {
    governed_by: { editable: true, target_types: ['bound'], targets: ['BND-001@k1'] },
  }, { key: 'kr' });
  const section = createLinksSection(item, 'REQ-001', () => {}, () => {});
  await tick(20);
  const out = {
    verb: (find(section, 'link-verb-name') || {}).textContent,
    types: (find(section, 'link-verb-type') || {}).textContent,
    kept: chipIds(section),
  };
  find(section, 'link-remove').click();
  out.removed = { chips: chipIds(section), draft: snapshot('REQ-001'), pending: findAll(section, 'pending remove').length };
  find(findAll(section, 'pending remove')[0], 'link-undo').click();
  out.undoRemove = { chips: chipIds(section), draft: snapshot('REQ-001'), dirty: drafts.isDirty(drafts.getDraft('REQ-001')) };

  openAndType(section, 'BND');
  out.beforePick = optionIds(section);
  findById(section, 'BND-002').click();
  out.added = { chips: chipIds(section), draft: snapshot('REQ-001'), pending: findAll(section, 'pending add').length };
  find(findAll(section, 'pending add')[0], 'link-undo').click();
  out.undoAdd = { chips: chipIds(section), draft: snapshot('REQ-001'), dirty: drafts.isDirty(drafts.getDraft('REQ-001')) };
  return out;
});

// ---- nothing is listed until the author types
await run('nothingBeforeTyping', async () => {
  UNIVERSE = BASE;
  drafts.clearDraft('REQ-002');
  const section = createLinksSection(
    editItem('REQ-002', { governed_by: { editable: true, target_types: ['bound'], targets: [] } }),
    'REQ-002', () => {}, () => {},
  );
  await tick(20);
  find(section, 'link-add-btn').click();
  const closed = findAll(section, 'link-option').length;
  const input = find(section, 'link-search');
  input.value = 'BND';
  input.fire('input');
  return { closed, open: optionIds(section).length };
});

// ---- at most eight results, even when more match
await run('capEight', async () => {
  UNIVERSE = Array.from({ length: 12 }, (_, i) => ({
    id: `BND-${String(i).padStart(3, '0')}`,
    handle: `h-BND-${String(i).padStart(3, '0')}`,
    key: `b${i}`, title: `Bound ${i}`, type: 'bound', board: 'power',
  }));
  drafts.clearDraft('REQ-003');
  const section = createLinksSection(
    editItem('REQ-003', { governed_by: { editable: true, target_types: ['bound'], targets: [] } }),
    'REQ-003', () => {}, () => {},
  );
  await tick(20);
  openAndType(section, 'BND');
  return { count: findAll(section, 'link-option').length, first: optionIds(section)[0] };
});

// ---- same-board items come first
await run('sameBoardFirst', async () => {
  UNIVERSE = [
    { id: 'BND-010', handle: 'h-BND-010', key: 'k10', title: 'Other', type: 'bound', board: 'thermal' },
    { id: 'BND-020', handle: 'h-BND-020', key: 'k20', title: 'Same', type: 'bound', board: 'power' },
  ];
  drafts.clearDraft('REQ-004');
  const section = createLinksSection(
    editItem('REQ-004', { governed_by: { editable: true, target_types: ['bound'], targets: [] } }, { board: 'power' }),
    'REQ-004', () => {}, () => {},
  );
  await tick(20);
  openAndType(section, 'BND');
  return { order: optionIds(section) };
});

// ---- already-linked items are greyed out and cannot be picked
await run('alreadyLinked', async () => {
  UNIVERSE = BASE;
  drafts.clearDraft('REQ-005');
  const section = createLinksSection(
    editItem('REQ-005', {
      governed_by: { editable: true, target_types: ['bound'], targets: ['BND-009@k9'] },
    }, { key: 'k5' }),
    'REQ-005', () => {}, () => {},
  );
  await tick(20);
  openAndType(section, 'BND');
  const opt = findById(section, 'BND-009');
  const dim = opt ? hasCls(opt, 'dim') : false;
  if (opt) opt.click();
  return { dim, draft: snapshot('REQ-005'), dirty: drafts.isDirty(drafts.getDraft('REQ-005')) };
});

// ---- keyboard: arrows, Enter picks, Escape closes and refocuses add
await run('keyboard', async () => {
  UNIVERSE = BASE;
  drafts.clearDraft('REQ-006');
  const section = createLinksSection(
    editItem('REQ-006', { governed_by: { editable: true, target_types: ['bound'], targets: [] } }),
    'REQ-006', () => {}, () => {},
  );
  await tick(20);
  const add = find(section, 'link-add-btn');
  const input = openAndType(section, 'BND');
  input.fire('keydown', { key: 'ArrowDown' });
  const activeId = () => {
    const option = findAll(section, 'link-option').find((o) => hasCls(o, 'active'));
    return option ? (find(option, 'link-opt-id') || {}).textContent : null;
  };
  const firstId = activeId();
  input.fire('keydown', { key: 'ArrowDown' });
  const secondId = activeId();
  input.fire('keydown', { key: 'Enter' });
  const draftAfterEnter = snapshot('REQ-006');
  // reopen and Escape
  find(section, 'link-add-btn').click();
  const popup = find(section, 'link-popup');
  const opened = popup.hidden;
  const input2 = find(section, 'link-search');
  input2.value = 'BND';
  input2.fire('input');
  input2.fire('keydown', { key: 'Escape' });
  return {
    firstId,
    secondId,
    draftAfterEnter,
    openedHidden: opened,
    escapeHidden: find(section, 'link-popup').hidden,
    escapeFocus: globalThis.document.activeElement === add,
  };
});

// ---- the handle is sent, never a composite or a display id
await run('handleSent', async () => {
  UNIVERSE = BASE;
  drafts.clearDraft('REQ-007');
  const section = createLinksSection(
    editItem('REQ-007', { governed_by: { editable: true, target_types: ['bound'], targets: [] } }),
    'REQ-007', () => {}, () => {},
  );
  await tick(20);
  openAndType(section, 'VOLTAGE');
  findById(section, 'BND-002').click();
  const draft = snapshot('REQ-007');
  const target = (draft.add.governed_by || [])[0] || null;
  return { target, composite: target ? target.includes('@') : false };
});

// ---- a non-editable verb still shows why
await run('nonEditable', async () => {
  UNIVERSE = BASE;
  drafts.clearDraft('REQ-008');
  const section = createLinksSection(
    editItem('REQ-008', {
      governed_by: { editable: false, reason: 'a sealed entry is append-only' },
    }),
    'REQ-008', () => {}, () => {},
  );
  await tick(10);
  return {
    reason: (find(section, 'muted') || {}).textContent,
    addButtons: findAll(section, 'link-add-btn').length,
  };
});

// ---- the popup and its typed text survive a rebuild
await run('rerender', async () => {
  UNIVERSE = BASE;
  drafts.clearDraft('REQ-009');
  const item = editItem('REQ-009', {
    governed_by: { editable: true, target_types: ['bound'], targets: [] },
  });
  const first = createLinksSection(item, 'REQ-009', () => {}, () => {});
  await tick(20);
  openAndType(first, 'BND');
  const before = optionIds(first).length;
  // a revision-triggered re-render builds a fresh section for the same item
  const second = createLinksSection(item, 'REQ-009', () => {}, () => {});
  await tick(20);
  return {
    before,
    open: find(second, 'link-popup').hidden === false,
    query: (find(second, 'link-search') || {}).value,
    options: optionIds(second).length,
    editKey: (find(second, 'link-search') || {}).getAttribute ? find(second, 'link-search').getAttribute('data-edit-key') : null,
  };
});

// ---- incoming links: verb, clickable id, title
await run('incoming', async () => {
  UNIVERSE = BASE.concat([
    { id: 'TST-001', handle: 'h-TST-001', key: 'kt', title: 'Thermal test', type: 'test', board: 'power' },
  ]);
  drafts.clearDraft('REQ-010');
  const section = createLinksSection(
    editItem('REQ-010', { governed_by: { editable: true, target_types: ['bound'], targets: [] } }, {
      incoming: { verified_by: ['TST-001'] },
    }),
    'REQ-010', () => {}, () => {},
  );
  if (section.revealLinks) section.revealLinks(); // the Links tab is shown: fetch the incoming titles
  await tick(30);
  const row = find(section, 'link-incoming-row');
  return {
    verb: (find(row, 'link-incoming-verb') || {}).textContent,
    id: (find(row, 'link-incoming-id') || {}).textContent,
    href: (find(row, 'link-incoming-id') || {}).href,
    title: (find(row, 'link-incoming-title') || {}).textContent,
  };
});

// ---- a truncated fetch says so, honestly, once the author types
await run('truncated', async () => {
  UNIVERSE = Array.from({ length: 6000 }, (_, i) => ({
    id: `BND-${String(i).padStart(5, '0')}`,
    handle: `h-BND-${String(i).padStart(5, '0')}`,
    key: `q${i}`, title: `Bound ${i}`, type: 'bound', board: 'power',
  }));
  drafts.clearDraft('REQ-011');
  const section = createLinksSection(
    editItem('REQ-011', { governed_by: { editable: true, target_types: ['bound'], targets: [] } }),
    'REQ-011', () => {}, () => {},
  );
  await tick(100);
  openAndType(section, 'BND');
  return {
    count: findAll(section, 'link-option').length,
    notices: findAll(section, 'muted').map((n) => n.textContent).filter((t) => t.startsWith('showing')),
  };
});

console.log(JSON.stringify(results));
"""


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_the_link_editor_builds_d9_rows_chips_and_a_type_ahead():
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, f"node harness failed:\n{proc.stderr}"
    results = json.loads(proc.stdout.strip().splitlines()[-1])
    for name, result in results.items():
        assert "error" not in result, f"scenario {name!r} failed:\n{result.get('error')}"

    chips = results["chips"]
    assert chips["verb"] == "governed_by"
    assert chips["types"] == "→ bound"
    assert chips["kept"] == ["BND-001"]
    assert chips["removed"]["chips"] == ["BND-001"] and chips["removed"]["pending"] == 1
    assert chips["removed"]["draft"] == {"add": {}, "remove": {"governed_by": ["BND-001@k1"]}}, (
        "removal must name the target as the item writes it"
    )
    assert chips["undoRemove"]["chips"] == ["BND-001"]
    assert chips["undoRemove"]["draft"] == {"add": {}, "remove": {}} and chips["undoRemove"]["dirty"] is False
    assert "BND-002" in chips["beforePick"]
    assert chips["added"]["chips"] == ["BND-001", "+ BND-002"] and chips["added"]["pending"] == 1
    assert chips["undoAdd"]["chips"] == ["BND-001"] and chips["undoAdd"]["dirty"] is False, (
        "undo of a pending add must cancel it, not mint a remove"
    )

    nothing = results["nothingBeforeTyping"]
    assert nothing["closed"] == 0, "the popup listed candidates before the author typed"
    assert nothing["open"] > 0

    assert results["capEight"]["count"] == 8, results["capEight"]
    assert results["sameBoardFirst"]["order"][0] == "BND-020", results["sameBoardFirst"]

    linked = results["alreadyLinked"]
    assert linked["dim"] is True
    assert linked["draft"] == {"add": {}, "remove": {}} and linked["dirty"] is False, (
        "an already-linked option must be unpickable"
    )

    keys = results["keyboard"]
    assert keys["firstId"] == "BND-001", keys
    assert keys["secondId"] == "BND-002", keys
    assert keys["draftAfterEnter"] == {"add": {"governed_by": ["h-BND-002"]}, "remove": {}}, keys
    assert keys["openedHidden"] is False
    assert keys["escapeHidden"] is True and keys["escapeFocus"] is True, keys

    sent = results["handleSent"]
    assert sent["target"] == "h-BND-002", sent
    assert sent["composite"] is False

    non = results["nonEditable"]
    assert non["reason"] == "a sealed entry is append-only"
    assert non["addButtons"] == 0

    rerender = results["rerender"]
    assert rerender["before"] > 0
    assert rerender["open"] is True and rerender["query"] == "BND" and rerender["options"] > 0, rerender
    assert rerender["editKey"] == "link-search:governed_by", rerender

    incoming = results["incoming"]
    assert incoming["verb"] == "verified_by"
    assert incoming["id"] == "TST-001"
    assert incoming["href"] == "#/items/TST-001"
    assert incoming["title"] == "Thermal test", incoming

    truncated = results["truncated"]
    assert truncated["count"] == 8
    assert truncated["notices"] == [
        "showing the first 5000 of 6000 targets -- the filter searches only these"
    ], truncated
