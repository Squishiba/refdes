"""The compact item header, inherited fields and one sticky Save bar (W3).

docs/design/editor-compact-layout.md D5-D7. The item view (item.js) now renders:

- a header row with ``ID — title`` (the Navis toggle is NOT re-parented in:
  it floats fixed over the pane on the mount root, and the header reserves
  clearance for it), then ONE metadata line carrying the type/board/
  workspace chips, the seal/import state, stage, check and ``file:line``;
- a two-column field grid for the fields set on the item, with fields that are
  only inherited folded into one ``Inherited: owner J. Bin · status active —
  override`` line; "override" turns them back into the same controls, focuses
  the first one, and stays open across a re-render until Discard/Save;
- one Save bar, the item pane's last child so it can stick to the bottom, hidden
  while drafts.js says the draft is clean and listing the unsaved counts
  otherwise. Save is the only primary button in that bar.

The Navis toggle floats fixed over the pane at all times (create form, empty
selection, item view, failed fetch); sidepanel.js moves it aside of the side
panel through the ``--navis-right`` custom property (12px / 58px / 392px).

The switching case is pinned too: drafts are per handle in drafts.js, so
switching items keeps the other item's draft (the design's default). No switch
refusal is added, because nothing is dropped silently today.

Same posture as tests/test_editor_links_above_body.py: the REAL served modules
under node with a small DOM stub. Each scenario is independent and catches its
own error, so one broken scenario cannot red every assertion.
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
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.attrs = {};
    this.dataset = {};
    this.listeners = {};
    this.parentNode = null;
    this._text = '';
    this.value = '';
    this.type = '';
    this.disabled = false;
    this.hidden = false;
    this.rows = 0;
    this.readOnly = false;
    this.placeholder = '';
    this.src = '';
    this.href = '';
    this.target = '';
    this.rel = '';
    this.selectionStart = null;
    this.selectionEnd = null;
    this.style = {
      _props: {},
      setProperty(name, value) { this._props[name] = String(value); },
      getPropertyValue(name) { return this._props[name] || ''; },
    };
  }

  set className(value) { this._cls = String(value); }
  get className() { return this._cls || ''; }

  set textContent(value) {
    for (const child of this.children) child.parentNode = null;
    this.children = [];
    this._text = String(value);
  }
  get textContent() {
    return this.children.length
      ? this.children.map((child) => child.textContent).join('')
      : this._text;
  }

  get firstChild() { return this.children[0] || null; }
  get options() { return this.children.filter((child) => child.tagName === 'OPTION'); }

  appendChild(child) {
    if (child.parentNode) child.parentNode.children = child.parentNode.children.filter((c) => c !== child);
    child.parentNode = this;
    this.children.push(child);
    return child;
  }
  insertBefore(child, ref) {
    if (child.parentNode) child.parentNode.children = child.parentNode.children.filter((c) => c !== child);
    child.parentNode = this;
    const at = ref ? this.children.indexOf(ref) : -1;
    if (at >= 0) this.children.splice(at, 0, child);
    else this.children.push(child);
    return child;
  }
  removeChild(child) {
    this.children = this.children.filter((c) => c !== child);
    child.parentNode = null;
    return child;
  }
  remove() { if (this.parentNode) this.parentNode.removeChild(this); }

  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; }

  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((candidate) => candidate !== fn);
  }
  dispatchEvent(event = {}) {
    const detail = Object.assign({ type: event.type, target: this, preventDefault() {} }, event);
    for (const fn of this.listeners[detail.type] || []) fn(detail);
    return true;
  }
  fire(type, event = {}) { this.dispatchEvent(Object.assign({ type }, event)); }
  click() { this.fire('click'); }
  focus() { globalThis.document.activeElement = this; }
  select() {}
  setSelectionRange(start, end) { this.selectionStart = start; this.selectionEnd = end; }
  contains(node) {
    let cursor = node;
    while (cursor) {
      if (cursor === this) return true;
      cursor = cursor.parentNode;
    }
    return false;
  }

  matches(selector) {
    for (const part of selector.split(',').map((s) => s.trim())) {
      let tag = null;
      let cls = null;
      let attr = null;
      if (part.startsWith('[') && part.endsWith(']')) attr = part.slice(1, -1);
      else if (part.includes('.')) { [tag, cls] = part.split('.'); }
      else tag = part;
      if (attr && this.getAttribute(attr) !== null) return true;
      if (tag && this.tagName !== tag.toUpperCase()) continue;
      if (cls && !(this.className || '').split(/\s+/).includes(cls)) continue;
      if (tag || cls) return true;
    }
    return false;
  }

  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  querySelectorAll(selector) {
    const out = [];
    const walk = (node) => {
      for (const child of node.children) {
        if (child.matches(selector)) out.push(child);
        walk(child);
      }
    };
    walk(this);
    return out;
  }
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
function attrValue(root, name, value) {
  const out = [];
  const walk = (node) => {
    if (node && node.getAttribute(name) === value) out.push(node);
    for (const child of (node && node.children) || []) walk(child);
  };
  walk(root);
  return out[0] || null;
}

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createTextNode: (text) => ({ nodeType: 3, textContent: String(text) }),
  querySelector: (selector) => (selector.includes('refdes-token') ? { content: 'tok' } : null),
  activeElement: null,
  body: new FakeNode('body'),
  documentElement: {
    style: {
      _props: {},
      setProperty(name, value) { this._props[name] = String(value); },
      getPropertyValue(name) { return this._props[name] || ''; },
    },
  },
};
globalThis.Event = class Event {
  constructor(type, init = {}) { this.type = type; this.bubbles = Boolean(init.bubbles); }
};
globalThis.CustomEvent = class CustomEvent {
  constructor(type, init = {}) { this.type = type; this.detail = init.detail; }
};
globalThis.window = { addEventListener: () => {}, dispatchEvent: () => true };

function storageStub() {
  const store = new Map();
  return {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, value) => store.set(key, String(value)),
    removeItem: (key) => store.delete(key),
  };
}
globalThis.localStorage = storageStub();
globalThis.sessionStorage = storageStub();

function item(handle, overrides = {}) {
  const base = {
    id: handle,
    handle,
    title: handle === 'REQ-001' ? 'Compact header works' : 'Another requirement',
    type: 'requirement',
    board: 'power',
    workspace: null,
    source_file: 'items/reqs.yaml',
    source_line: 3,
    fields: { title: 'Compact header works' },
    inherited_fields: [],
    body: 'body text',
    links: { outgoing: {}, incoming: {} },
    coverage: { stage: 'open', addressed_by: [], claimed_by: [], satisfied_by: [], verified_by: [] },
    checks: [],
    diagnostics: [],
    check: 'none',
    page: 'items/req-001.html',
    revision: 'rev-0',
    edit: {
      editable: true,
      file_revision: 'rev-0',
      fields: {},
      body: { editable: true },
      links: {},
    },
  };
  return Object.assign(base, overrides);
}

const ITEM_A = item('REQ-001', {
  check: 'fail',
  fields: {
    title: 'Compact header works',
    owner: 'J. Bin',
    status: 'active',
    tags: ['alpha'],
  },
  inherited_fields: ['owner', 'status', 'tags'],
  edit: {
    editable: true,
    file_revision: 'rev-0',
    fields: {
      title: { editable: true, control: 'text', value_type: 'string' },
      owner: { editable: true, control: 'text', value_type: 'string' },
      status: { editable: true, control: 'select', choices: ['draft', 'active', 'retired'], value_type: 'enum' },
      tags: { editable: false, reason: 'not a scalar value: collections are not editable here' },
    },
    body: { editable: true },
    links: { refines: { editable: true, target_types: ['requirement'], targets: [] } },
  },
});
const ITEM_B = item('REQ-002', {
  fields: { title: 'Another requirement' },
  edit: {
    editable: true,
    file_revision: 'rev-0',
    fields: { title: { editable: true, control: 'text', value_type: 'string' } },
    body: { editable: true },
    links: {},
  },
});
const SEALED = item('LOG-001', {
  title: 'Sealed log',
  type: 'log',
  board: '',
  source_file: 'items/logs.yaml',
  source_line: 2,
  fields: { title: 'Sealed log' },
  body: '',
  coverage: null,
  page: 'items/log-001.html',
  external: true,
  origin: 'vendor-x',
  sealed: true,
  append_only: true,
  edit: {
    editable: false,
    reason: 'a sealed entry is append-only: a correction is a new entry, not this edit',
    fields: {},
    body: { editable: false },
    links: {},
  },
});

const ITEMS = { 'REQ-001': ITEM_A, 'REQ-002': ITEM_B, 'LOG-001': SEALED };

let posts = [];
let failHandle = null;
globalThis.fetch = async (path, init) => {
  const p = String(path);
  if (failHandle && p.includes(`/api/item/${failHandle}`)) {
    return { ok: false, status: 500, statusText: 'boom', json: async () => ({ error: 'boom' }) };
  }
  let payload = {};
  if (p.includes('/edit')) {
    posts.push(init && init.body ? JSON.parse(init.body) : null);
    payload = { revision: 'rev-1' };
  } else if (p.startsWith('/api/images')) payload = { images: [], asset_dirs: [] };
  else if (p.includes('/sources')) payload = { files: [] };
  else if (p.startsWith('/api/items')) payload = { items: [ITEM_B, ITEM_A], total: 2 };
  else if (p.startsWith('/api/navis')) payload = { navis: [], counts: { active: 0, archived: 0 } };
  else if (p.includes('/calc')) payload = { spans: [], revision: 'rev-0' };
  else {
    const handle = decodeURIComponent(p.split('/api/item/')[1] || '').split('/')[0];
    payload = ITEMS[handle] || ITEM_A;
  }
  return { ok: true, status: 200, statusText: 'OK', json: async () => payload };
};

const { renderItem } = await import(url('item.js'));
const { mountNavisPanel, homeNavisToggle } = await import(url('navis-panel.js'));
const drafts = await import(url('drafts.js'));
const overrides = await import(url('overrides.js'));

const tick = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const results = {};

function reset() {
  for (const handle of ['REQ-001', 'REQ-002', 'LOG-001']) {
    drafts.clearDraft(handle);
    overrides.clearOpenOverrides(handle);
  }
  posts = [];
  failHandle = null;
  document.activeElement = null;
}

async function run(name, fn) {
  reset();
  try {
    results[name] = await fn();
  } catch (e) {
    results[name] = { error: String((e && e.stack) || e) };
  }
}

function mountNavis() {
  const root = new FakeNode('div');
  mountNavisPanel(root, async () => ({ navis: [], counts: { active: 0, archived: 0 } }));
  return root;
}

async function freshItem(handle) {
  const container = new FakeNode('div');
  await renderItem(container, handle);
  await tick(30);
  return container;
}

// ---- D5 header
await run('header', async () => {
  const root = mountNavis();
  await tick(5);
  const toggleBefore = find(root, 'navis-toggle');
  const container = await freshItem('REQ-001');
  const header = find(container, 'item-header');
  const head = find(container, 'item-header-row');
  const meta = find(container, 'item-meta-line');
  const heading = find(container, 'item-heading');
  const toggle = find(root, 'navis-toggle');
  return {
    heading: heading ? heading.textContent : null,
    meta: meta ? meta.textContent : null,
    hasHeader: Boolean(header),
    // the toggle floats over the pane: it stays on the mount root, OUT of the
    // scrolling header, so a re-render can never destroy/hide it
    toggleInHeader: Boolean(find(container, 'navis-toggle')),
    toggleStaysOnRoot: Boolean(toggle) && toggle.parentNode === root,
    toggleWasMounted: Boolean(toggleBefore),
    toggleLeftRoot: find(root, 'navis-toggle') === null,
    toggleLabel: toggle ? toggle.textContent : null,
  };
});

// ---- imported/sealed/append-only header
await run('sealedHeader', async () => {
  const container = await freshItem('LOG-001');
  const meta = find(container, 'item-meta-line');
  const amend = find(container, 'amend-log');
  return {
    heading: find(container, 'item-heading') ? find(container, 'item-heading').textContent : null,
    meta: meta ? meta.textContent : null,
    amendText: amend ? amend.textContent : null,
    amendHref: amend ? amend.href : null,
  };
});

// ---- D6 inherited collapse
await run('inherited', async () => {
  const container = await freshItem('REQ-001');
  const fields = find(container, 'fields');
  const grid = find(container, 'field-grid');
  const inheritedLine = find(container, 'inherited-line');
  const cells = findAll(grid, 'field-cell').map((cell) => find(cell, 'field-name').textContent);
  return {
    gridCells: cells,
    titleControl: Boolean(attrValue(fields, 'data-edit-key', 'field:title')),
    ownerControlBefore: Boolean(attrValue(fields, 'data-edit-key', 'field:owner')),
    tagsCell: cells.includes('tags'),
    line: inheritedLine ? inheritedLine.textContent : null,
    hasOverride: Boolean(find(container, 'field-override')),
  };
});

// ---- override reveals inputs and focuses the first
await run('overrideFocus', async () => {
  const container = await freshItem('REQ-001');
  find(container, 'field-override').click();
  await tick(5);
  return {
    lineGone: find(container, 'inherited-line') === null,
    ownerControl: Boolean(attrValue(container, 'data-edit-key', 'field:owner')),
    statusControl: Boolean(attrValue(container, 'data-edit-key', 'field:status')),
    ownerValue: attrValue(container, 'data-edit-key', 'field:owner')
      ? attrValue(container, 'data-edit-key', 'field:owner').value : null,
    statusTag: attrValue(container, 'data-edit-key', 'field:status')
      ? attrValue(container, 'data-edit-key', 'field:status').tagName : null,
    focus: document.activeElement ? document.activeElement.getAttribute('data-edit-key') : null,
  };
});

// ---- an opened override survives a re-render before a value is typed
await run('overrideRerender', async () => {
  const container = await freshItem('REQ-001');
  find(container, 'field-override').click();
  await tick(5);
  await renderItem(container, 'REQ-001');
  await tick(30);
  return {
    lineGone: find(container, 'inherited-line') === null,
    ownerControl: Boolean(attrValue(container, 'data-edit-key', 'field:owner')),
  };
});

// ---- Discard folds the overrides back
await run('overrideDiscard', async () => {
  const container = await freshItem('REQ-001');
  find(container, 'field-override').click();
  const area = find(container, 'body-edit');
  area.value = 'discard me';
  area.fire('input');
  find(container, 'discard').click();
  await tick(60);
  return {
    lineBack: find(container, 'inherited-line') !== null,
    ownerControl: Boolean(attrValue(container, 'data-edit-key', 'field:owner')),
    barHidden: find(container, 'savebar').hidden,
  };
});

// ---- a successful Save folds the overrides back
await run('overrideSave', async () => {
  const container = await freshItem('REQ-001');
  find(container, 'field-override').click();
  const area = find(container, 'body-edit');
  area.value = 'save me';
  area.fire('input');
  find(container, 'save').click();
  await tick(80);
  return {
    lineBack: find(container, 'inherited-line') !== null,
    ownerControl: Boolean(attrValue(container, 'data-edit-key', 'field:owner')),
    barHidden: find(container, 'savebar').hidden,
  };
});

// ---- D7 clean bar
await run('savebarClean', async () => {
  const container = await freshItem('REQ-001');
  const bar = find(container, 'savebar');
  return {
    exists: Boolean(bar),
    hidden: bar ? bar.hidden : null,
    saveDisabled: find(container, 'save').disabled,
    savePrimary: find(container, 'save').className.split(/\s+/).includes('primary'),
    discardPrimary: find(container, 'discard').className.split(/\s+/).includes('primary'),
    lastChild: container.children[container.children.length - 1] === bar,
  };
});

await run('savebarField', async () => {
  const container = await freshItem('REQ-001');
  const input = attrValue(container, 'data-edit-key', 'field:title');
  input.value = 'Compact header works v2';
  input.fire('input');
  const bar = find(container, 'savebar');
  return { hidden: bar.hidden, text: find(bar, 'edit-status').textContent };
});

await run('savebarBody', async () => {
  const container = await freshItem('REQ-001');
  const area = find(container, 'body-edit');
  area.value = 'edited body';
  area.fire('input');
  return { text: find(find(container, 'savebar'), 'edit-status').textContent };
});

await run('savebarLink', async () => {
  const container = await freshItem('REQ-001');
  const add = find(container, 'link-add-btn');
  if (!add) throw new Error('no link add button rendered');
  add.click();
  const search = find(container, 'link-search');
  search.value = 'REQ-002';
  search.fire('input');
  const pick = findAll(container, 'link-option').find(
    (option) => !(option.className || '').split(/\s+/).includes('dim')
  );
  if (!pick) throw new Error('no pickable link option rendered');
  pick.click();
  await tick(5);
  return { text: find(find(container, 'savebar'), 'edit-status').textContent };
});

await run('save', async () => {
  const container = await freshItem('REQ-001');
  const input = attrValue(container, 'data-edit-key', 'field:title');
  input.value = 'Compact header works v2';
  input.fire('input');
  const area = find(container, 'body-edit');
  area.value = 'edited body';
  area.fire('input');
  await tick(30);
  const add = find(container, 'link-add-btn');
  if (add) {
    add.click();
    const search = find(container, 'link-search');
    search.value = 'REQ-002';
    search.fire('input');
    const pick = findAll(container, 'link-option').find(
      (option) => !(option.className || '').split(/\s+/).includes('dim')
    );
    if (pick) pick.click();
  }
  posts = [];
  find(container, 'save').click();
  await tick(80);
  return {
    posts: posts.map((p) => p.op).sort(),
    dirty: drafts.isDirty(drafts.getDraft('REQ-001')),
    barHidden: find(container, 'savebar').hidden,
  };
});

await run('discard', async () => {
  const container = await freshItem('REQ-001');
  const area = find(container, 'body-edit');
  area.value = 'discard me';
  area.fire('input');
  const before = find(container, 'savebar').hidden;
  find(container, 'discard').click();
  await tick(80);
  return {
    beforeHidden: before,
    dirty: drafts.isDirty(drafts.getDraft('REQ-001')),
    barHidden: find(container, 'savebar').hidden,
  };
});

// ---- switching keeps the other item's draft
await run('switching', async () => {
  const container = await freshItem('REQ-001');
  const area = find(container, 'body-edit');
  area.value = 'kept across the switch';
  area.fire('input');
  await renderItem(container, 'REQ-002');
  await tick(30);
  const bHeading = find(container, 'item-heading');
  const bClean = find(container, 'savebar').hidden;
  const aDraftWhileOnB = drafts.getDraft('REQ-001').body;
  await renderItem(container, 'REQ-001');
  await tick(30);
  return {
    bRendered: bHeading ? bHeading.textContent.includes('REQ-002') : false,
    bClean,
    aDraftKept: aDraftWhileOnB,
    backOnA: find(container, 'body-edit').value,
    barHiddenBack: find(container, 'savebar').hidden,
    textBack: find(find(container, 'savebar'), 'edit-status').textContent,
  };
});

// ---- the toggle floats on the mount root through every route: item view,
// create/empty home, a failed fetch. It never lives inside the item pane.
await run('navisFallback', async () => {
  const root = mountNavis();
  await tick(5);
  const container = await freshItem('REQ-001');
  const inPaneBefore = find(container, 'navis-toggle') === null;

  homeNavisToggle();
  container.textContent = '';
  const inRoot = Boolean(find(root, 'navis-toggle'));
  const leftPane = find(container, 'navis-toggle') === null;
  const toggle = find(root, 'navis-toggle');
  const panel = find(root, 'navis-panel');
  toggle.click();
  await tick(5);
  const opens = panel.hidden === false;
  toggle.click();

  await renderItem(container, 'REQ-001');
  await tick(30);
  const inPaneBeforeFailure = find(container, 'navis-toggle') === null;
  failHandle = 'REQ-001';
  await renderItem(container, 'REQ-001');
  await tick(30);
  failHandle = null;
  return {
    inPaneBefore,
    inRoot,
    leftPane,
    opens,
    inPaneBeforeFailure,
    bannerShown: Boolean(find(container, 'banner')),
    inRootAfterFailure: Boolean(find(root, 'navis-toggle')),
    leftPaneAfterFailure: find(container, 'navis-toggle') === null,
  };
});

// ---- the floating pill follows the side panel's right edge:
// expanded 392px, railed 58px, homed (no panel) 12px.
await run('navisRight', async () => {
  localStorage.setItem('refdes.sidepanel.collapsed', '0');
  const { createSidePanel, homeSidePanel } = await import(url('sidepanel.js'));
  const host = new FakeNode('div');
  const panel = createSidePanel(host, ITEM_A, { handle: 'REQ-001', links: [], checks: [] });
  const expanded = document.documentElement.style.getPropertyValue('--navis-right');
  find(panel, 'sidepanel-toggle').click(); // collapse to the rail
  const railed = document.documentElement.style.getPropertyValue('--navis-right');
  homeSidePanel(host); // create/empty route: no panel at all
  const homed = document.documentElement.style.getPropertyValue('--navis-right');
  return { expanded, railed, homed };
});

console.log(JSON.stringify(results));
"""


_NODE_RESULT = None


def _run_harness():
    global _NODE_RESULT
    if _NODE_RESULT is not None:
        return _NODE_RESULT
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
    _NODE_RESULT = json.loads(proc.stdout.strip().splitlines()[-1])
    return _NODE_RESULT


def _scenario(name):
    result = _run_harness()[name]
    assert "error" not in result, f"scenario {name!r} failed:\n{result.get('error')}"
    return result


skip = pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")


@skip
def test_the_compact_header_folds_the_old_header_into_one_line():
    r = _scenario("header")
    assert r["hasHeader"] is True
    assert r["heading"] == "REQ-001 — Compact header works"
    # every piece of information the old header carried, plus stage and check
    for piece in ["requirement", "power", "stage: open", "check: fail", "items/reqs.yaml:3"]:
        assert piece in r["meta"], f"the metadata line is missing {piece!r}: {r['meta']!r}"
    # the Navis toggle is the one node, floating on the mount root (never
    # re-parented into the header, so it follows the pane's scrolling)
    assert r["toggleWasMounted"] is True
    assert r["toggleInHeader"] is False
    assert r["toggleStaysOnRoot"] is True
    assert r["toggleLeftRoot"] is False
    assert r["toggleLabel"] == "Navis (0)"


@skip
def test_an_imported_sealed_item_keeps_its_chips_and_amend_link():
    r = _scenario("sealedHeader")
    assert r["heading"] == "LOG-001 — Sealed log"
    assert "imported from vendor-x" in r["meta"], r["meta"]
    assert "sealed — read only" in r["meta"], r["meta"]
    assert r["amendText"] == "Amend this sealed log"
    assert "#/new?type=log&amends=LOG-001" in r["amendHref"], r["amendHref"]


@skip
def test_inherited_fields_collapse():
    r = _scenario("inherited")
    assert r["gridCells"].count("title") == 1
    assert r["titleControl"] is True
    assert r["ownerControlBefore"] is False
    assert r["tagsCell"] is True
    assert r["line"] == "Inherited: owner J. Bin · status active — override", r["line"]
    assert r["hasOverride"] is True


@skip
def test_override_reveals_the_same_controls_and_focuses_the_first():
    r = _scenario("overrideFocus")
    assert r["lineGone"] is True
    assert r["ownerControl"] is True
    assert r["statusControl"] is True
    assert r["ownerValue"] == "J. Bin"
    assert r["statusTag"] == "SELECT"
    assert r["focus"] == "field:owner", f"override focused {r['focus']!r}"


@skip
def test_an_open_override_survives_a_rerender_before_typing():
    r = _scenario("overrideRerender")
    assert r["lineGone"] is True
    assert r["ownerControl"] is True


@skip
def test_discard_folds_an_open_override_back():
    r = _scenario("overrideDiscard")
    assert r["lineBack"] is True
    assert r["ownerControl"] is False
    assert r["barHidden"] is True


@skip
def test_a_successful_save_folds_an_open_override_back():
    r = _scenario("overrideSave")
    assert r["lineBack"] is True
    assert r["ownerControl"] is False
    assert r["barHidden"] is True


@skip
def test_the_save_bar_is_hidden_and_save_is_the_only_primary_when_clean():
    r = _scenario("savebarClean")
    assert r["exists"] is True
    assert r["hidden"] is True
    assert r["saveDisabled"] is True
    assert r["savePrimary"] is True
    assert r["discardPrimary"] is False
    assert r["lastChild"] is True


@skip
def test_a_field_edit_shows_the_save_bar_with_its_count():
    r = _scenario("savebarField")
    assert r["hidden"] is False
    assert r["text"] == "Unsaved: 1 field"


@skip
def test_a_body_edit_shows_the_save_bar_with_its_count():
    r = _scenario("savebarBody")
    assert r["text"] == "Unsaved: body"


@skip
def test_a_link_add_shows_the_save_bar_with_its_count():
    r = _scenario("savebarLink")
    assert r["text"] == "Unsaved: 1 link change"


@skip
def test_save_posts_the_draft_and_hides_the_bar():
    r = _scenario("save")
    assert r["posts"] == ["add_link", "set_body", "set_field"], r["posts"]
    assert r["dirty"] is False
    assert r["barHidden"] is True


@skip
def test_discard_clears_the_draft_and_hides_the_bar():
    r = _scenario("discard")
    assert r["beforeHidden"] is False
    assert r["dirty"] is False
    assert r["barHidden"] is True


@skip
def test_switching_items_keeps_the_other_items_draft_and_does_not_refuse():
    r = _scenario("switching")
    assert r["bRendered"] is True  # the switch happened; nothing was blocked
    assert r["bClean"] is True
    assert r["aDraftKept"] == "kept across the switch"
    assert r["backOnA"] == "kept across the switch"
    assert r["barHiddenBack"] is False
    assert r["textBack"] == "Unsaved: body"


@skip
def test_navis_stays_reachable_without_an_item_header():
    r = _scenario("navisFallback")
    assert r["inPaneBefore"] is True
    assert r["inRoot"] is True
    assert r["leftPane"] is True
    assert r["opens"] is True, "the homed toggle no longer opens the Navis panel"
    assert r["inPaneBeforeFailure"] is True
    assert r["bannerShown"] is True
    assert r["inRootAfterFailure"] is True
    assert r["leftPaneAfterFailure"] is True


@skip
def test_the_floating_navis_pill_follows_the_side_panel_edge():
    r = _scenario("navisRight")
    assert r["expanded"] == "392px", r  # panel expanded: 380px + 12px gap
    assert r["railed"] == "58px", r  # panel railed: 46px + 12px gap
    assert r["homed"] == "12px", r  # create/empty view: no panel at all


def test_the_floating_navis_toggle_is_css_pinned():
    with open(os.path.join(STATIC, "style.css"), encoding="utf-8") as fh:
        css = fh.read()
    toggles = [ln.strip() for ln in css.splitlines() if ln.strip().startswith(".navis-toggle {")]
    assert len(toggles) == 1, toggles
    assert "position: fixed" in toggles[0]
    assert "top: 52px" in toggles[0]
    assert "right: var(--navis-right, 12px)" in toggles[0]
    assert "z-index: 11" in toggles[0]
    assert "transition: right .16s ease" in toggles[0]
    panels = [ln.strip() for ln in css.splitlines() if ln.strip().startswith(".navis-panel {")]
    assert len(panels) == 1, panels
    assert "position: fixed" in panels[0]
    assert "top: 86px" in panels[0]
    assert "right: var(--navis-right, 12px)" in panels[0]
    assert "z-index: 12" in panels[0]
    assert "transition: right .16s ease" in panels[0]

    with open(os.path.join(STATIC, "itemheader.css"), encoding="utf-8") as fh:
        header = fh.read()
    # the toggle is no longer embedded in the scrolling header: the static
    # override is gone and the header row reserves clearance for the pill
    assert ".item-header-row .navis-toggle" not in header
    rows = [ln.strip() for ln in header.splitlines() if ln.strip().startswith(".item-header-row {")]
    assert len(rows) == 1, rows
    assert "padding-right: 120px" in rows[0]

    with open(os.path.join(STATIC, "item.js"), encoding="utf-8") as fh:
        itemjs = fh.read()
    assert "navisToggle()" not in itemjs, "item.js must not re-parent the toggle into the header"
    assert "homeNavisToggle" in itemjs  # the mount-root safety calls stay


def test_app_homes_the_toggle_for_the_create_and_empty_routes():
    with open(os.path.join(STATIC, "app.js"), encoding="utf-8") as fh:
        app = fh.read()
    assert "homeNavisToggle" in app
    assert "from './navis-panel.js'" in app
    assert app.count("homeNavisToggle()") >= 2, (
        "app.js must home the Navis toggle on both the create and empty-selection routes"
    )
    create_at = app.index("route.name === 'create'")
    empty_at = app.index("Select an item.")
    assert create_at < app.index("homeNavisToggle()") < empty_at
    assert app.index("homeNavisToggle()", app.index("homeNavisToggle()") + 1) < empty_at


def test_the_item_header_stylesheet_is_linked_after_style():
    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    assert html.index("/edit/static/style.css") < html.index("/edit/static/itemheader.css")
