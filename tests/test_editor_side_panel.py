"""The docked side panel: tabs, rail, counts, lazy preview and re-render state.

docs/design/editor-compact-layout.md D8, slice W4a. The item view now renders
one panel on the right with Links / Checks / Coverage / Preview tabs (opening
on Links), a Checks label carrying the failing-check count, a 46 px rail when
collapsed, and a rail that shows the link count and a red failing count. The
preview iframe is created only when its tab is first shown. The open tab and
rail state persist in localStorage; the scroll position and focus in the link
pickers survive the item pane's revision re-render through update.js.

Same posture as tests/test_editor_compact_header.py: the REAL served modules
(item.js, sidepanel.js, editor.js, links.js, drafts.js) under node with a small
DOM stub. Each scenario catches its own error.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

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
    this.scrollTop = 0;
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
  // A real browser clamps scrollTop to the scrollable range on assignment and
  // reads the clamped value back. Nodes without layout numbers (scrollHeight/
  // clientHeight unset) keep the plain property so other harnesses are stable.
  get scrollTop() { return this._scrollTop; }
  set scrollTop(value) {
    const max = typeof this.scrollHeight === 'number' && typeof this.clientHeight === 'number'
      ? Math.max(0, this.scrollHeight - this.clientHeight)
      : null;
    this._scrollTop = max === null ? value : Math.max(0, Math.min(value, max));
  }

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
  for (const node of root.querySelectorAll(`[${name}]`)) {
    if (node.getAttribute(name) === value) return node;
  }
  return null;
}
function allPanes(panel) { return panel.querySelectorAll('[data-pane]'); }
function sectionNode(root, title) {
  return findAll(root, 'detail-block').find(
    (section) => section.children[0] && section.children[0].textContent === title,
  ) || null;
}

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createTextNode: (text) => ({ nodeType: 3, textContent: String(text) }),
  querySelector: (selector) => (selector.includes('refdes-token') ? { content: 'tok' } : null),
  activeElement: null,
  body: new FakeNode('body'),
};
globalThis.Event = class Event {
  constructor(type, init = {}) { this.type = type; this.bubbles = Boolean(init.bubbles); }
};
globalThis.CustomEvent = class CustomEvent {
  constructor(type, init = {}) { this.type = type; this.detail = init.detail; }
};
globalThis.window = { addEventListener: () => {}, dispatchEvent: () => true };

// update.js's scroll re-apply watches the scroller for late-growing rows;
// the stub lets a scenario deliver those mutations on demand.
const _mobs = [];
globalThis.MutationObserver = class {
  constructor(cb) { this.cb = cb; this._on = false; }
  observe() { this._on = true; _mobs.push(this); }
  disconnect() { this._on = false; }
};
function flushMutations() {
  for (const obs of [..._mobs]) if (obs._on) obs.cb([]);
}

function makeStorage() {
  const store = new Map();
  return {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, value) => store.set(key, String(value)),
    removeItem: (key) => store.delete(key),
    _store: store,
  };
}
globalThis.localStorage = makeStorage();
globalThis.sessionStorage = makeStorage();
globalThis.innerWidth = 1400;

function item(handle, overrides = {}) {
  const base = {
    id: handle,
    handle,
    title: `${handle} title`,
    type: 'requirement',
    board: 'power',
    workspace: null,
    source_file: 'items/reqs.yaml',
    source_line: 1,
    fields: { title: `${handle} title` },
    inherited_fields: [],
    body: 'body text',
    links: { outgoing: {}, incoming: {} },
    coverage: { stage: 'open', addressed_by: [], claimed_by: [], satisfied_by: [], verified_by: [] },
    checks: [],
    diagnostics: [],
    check: 'none',
    page: `items/${handle.toLowerCase()}.html`,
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

const ITEM = item('REQ-001', {
  check: 'fail',
  links: {
    outgoing: { governs: ['BND-001'], refines: ['REQ-000', 'REQ-002'] },
    incoming: { verified_by: ['TST-001'] },
  },
  coverage: { stage: 'open', addressed_by: ['REQ-009'], claimed_by: [], satisfied_by: [], verified_by: [] },
  checks: [
    { value_name: 'P', against: 'BND-001', ok: false, detail: 'too high', actual: '0.2' },
    { value_name: 'Q', against: 'BND-002', ok: true },
    { value_name: 'R', against: 'BND-003', ok: null },
  ],
  diagnostics: [
    { level: 'error', code: 'check_violation', message: 'P violates BND-001' },
    { level: 'warning', code: 'w', message: 'a warning' },
  ],
  edit: {
    editable: true,
    file_revision: 'rev-0',
    fields: { title: { editable: true, control: 'text', value_type: 'string' } },
    body: { editable: true },
    links: { governs: { editable: true, target_types: ['bound'], targets: ['BND-001'] } },
  },
});

const ANYTYPE = item('REQ-003', {
  links: { outgoing: {}, incoming: { verified_by: ['TST-001'] } },
  edit: {
    editable: true,
    file_revision: 'rev-0',
    fields: {},
    body: { editable: true },
    links: { blocks: { editable: true, target_types: [], targets: [] } },
  },
});

const PLAIN = item('REQ-002', {
  check: 'pass',
  revision: 'rev-lazy',
  links: { outgoing: {}, incoming: { verified_by: ['TST-001'] } },
});

const SEALED = item('LOG-001', {
  title: 'Sealed log',
  type: 'log',
  external: true,
  origin: 'vendor-x',
  sealed: true,
  append_only: true,
  coverage: null,
  body: '',
  links: { outgoing: { follows: ['LOG-000'], relates_to: [] }, incoming: {} },
  edit: {
    editable: false,
    reason: 'a sealed entry is append-only',
    fields: {},
    body: { editable: false },
    links: {},
  },
});

const SURROGATE = item('REQ-007@k9', {
  id: 'REQ-007',
  links: { outgoing: { governs: ['BND-001'] }, incoming: {} },
  edit: {
    editable: true,
    file_revision: 'rev-0',
    fields: {},
    body: { editable: true },
    links: { governs: { editable: true, target_types: ['bound'], targets: ['BND-001'] } },
  },
});

// The payload shapes as the server really sends them (serve/api.py):
// links.outgoing carries BARE resolved ids, edit.links[verb].targets the
// RAW stored text (DISPLAY-ID@key -- here a stale label of a renamed
// target), draft removes the raw text and draft adds a candidate HANDLE.
const REALSHAPE = item('REQ-009@z9', {
  id: 'REQ-009',
  links: { outgoing: { governs: ['BND-001'] }, incoming: {} },
  edit: {
    editable: true,
    file_revision: 'rev-0',
    fields: {},
    body: { editable: true },
    links: { governs: { editable: true, target_types: ['bound'], targets: ['BND-009@k9'] } },
  },
});

const ITEMS = {
  'REQ-001': ITEM, 'REQ-002': PLAIN, 'REQ-003': ANYTYPE, 'REQ-007': SURROGATE,
  'REQ-009': REALSHAPE, 'LOG-001': SEALED,
};
const CANDIDATES = [
  { handle: 'BND-001', id: 'BND-001', key: 'k9', title: 'Bound one', type: 'bound', board: 'power' },
  { handle: 'BND-002', id: 'BND-002', key: 'k3', title: 'Bound two', type: 'bound', board: 'power' },
  { handle: 'kk7x2q', id: 'BND-003', title: 'Bound three', type: 'bound', board: 'power' },
  { handle: 'TST-001', id: 'TST-001', title: 'Test one', type: 'test', board: 'power' },
];

let posts = [];
let listFetches = 0;
let incomingFetches = 0;
globalThis.fetch = async (path, init) => {
  const p = String(path);
  let payload = {};
  if (p.includes('/edit')) {
    posts.push(init && init.body ? JSON.parse(init.body) : null);
    payload = { revision: 'rev-1' };
  } else if (p.startsWith('/api/images')) payload = { images: [], asset_dirs: [] };
  else if (p.includes('/sources')) payload = { files: [] };
  else if (p.startsWith('/api/items')) {
    listFetches += 1;
    if (!p.includes('&type=')) incomingFetches += 1; // the no-type page is the incoming-titles fetch
    if (globalThis.fetchDelay) await new Promise((resolve) => setTimeout(resolve, globalThis.fetchDelay));
    payload = { items: CANDIDATES, total: CANDIDATES.length };
  }
  else if (p.startsWith('/api/navis')) payload = { navis: [], counts: { active: 0, archived: 0 } };
  else if (p.includes('/calc')) payload = { spans: [], revision: 'rev-0' };
  else {
    const handle = decodeURIComponent(p.split('/api/item/')[1] || '').split('/')[0];
    payload = ITEMS[handle] || PLAIN;
  }
  return { ok: true, status: 200, statusText: 'OK', json: async () => payload };
};

const { renderItem } = await import(url('item.js'));
const drafts = await import(url('drafts.js'));
const { restoreScroll } = await import(url('update.js'));
const { homeSidePanel } = await import(url('sidepanel.js'));

const tick = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const results = {};

function reset() {
  posts = [];
  listFetches = 0;
  incomingFetches = 0;
  document.activeElement = null;
  globalThis.localStorage = makeStorage();
  globalThis.sessionStorage = makeStorage();
  globalThis.innerWidth = 1400;
  globalThis.fetchDelay = 0;
  _mobs.length = 0;
  for (const handle of ['REQ-001', 'REQ-002', 'REQ-007', 'REQ-009', 'LOG-001']) drafts.clearDraft(handle);
}

async function run(name, fn) {
  reset();
  try {
    results[name] = await fn();
  } catch (e) {
    results[name] = { error: String((e && e.stack) || e) };
  }
}

async function freshItem(handle, container) {
  const pane = container || new FakeNode('div');
  await renderItem(pane, handle);
  await tick(30);
  return pane;
}

function tabState(panel) {
  return panel.querySelectorAll('.sidepanel-tab').map((button) => ({
    tab: button.getAttribute('data-tab'),
    on: (button.className || '').split(/\s+/).includes('on'),
    selected: button.getAttribute('aria-selected'),
    label: (find(button, 'sidepanel-label') || {}).textContent || null,
    count: (find(button, 'sidepanel-count') || {}).textContent || null,
    countClass: (find(button, 'sidepanel-count') || {}).className || '',
    title: button.getAttribute('title'),
    aria: button.getAttribute('aria-label'),
  }));
}

function paneState(panel) {
  return allPanes(panel).map((pane) => ({
    name: pane.getAttribute('data-pane'),
    hidden: pane.hidden,
  }));
}

// ---- structure and default tab
await run('defaults', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  const linksPane = allPanes(panel).find((pane) => pane.getAttribute('data-pane') === 'links');
  return {
    hasPanel: Boolean(panel),
    tabs: tabState(panel),
    panes: paneState(panel),
    rail: (panel.className || '').split(/\s+/).includes('rail'),
    host: container.className,
    linksEdit: Boolean(find(panel, 'links-edit')),
    // W5: an editable item's Links tab is the D9 editor, not the old
    // detail-block list; it has an Outgoing group heading and an Incoming one.
    outgoing: findAll(panel, 'link-group-head').some((n) => n.textContent === 'Outgoing'),
    incoming: findAll(panel, 'link-group-head').some((n) => n.textContent === 'Incoming'),
    checksBlock: Boolean(sectionNode(panel, 'Checks')),
    diagnosticsBlock: Boolean(sectionNode(panel, 'Diagnostics')),
    coverageBlock: Boolean(sectionNode(panel, 'Coverage')),
    openPreview: Boolean(find(panel, 'open-preview')),
    frame: Boolean(find(panel, 'preview-frame')),
    toggle: (() => {
      const button = find(panel, 'sidepanel-toggle');
      return button ? {
        title: button.getAttribute('title'),
        aria: button.getAttribute('aria-label'),
        expanded: button.getAttribute('aria-expanded'),
        icon: Boolean(button.querySelector('svg')),
      } : null;
    })(),
  };
});

// ---- tab switching and persistence across a reload
await run('switching', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  attrValue(panel, 'data-tab', 'checks').click();
  const afterClick = { tabs: tabState(panel), panes: paneState(panel) };
  const stored = globalThis.localStorage.getItem('refdes.sidepanel.tab');
  // a reload: a new host, the same browser storage
  const reloaded = await freshItem('REQ-001');
  const panel2 = find(reloaded, 'sidepanel');
  return {
    afterClick,
    stored,
    reloadTabs: tabState(panel2),
    reloadPanes: paneState(panel2),
  };
});

// ---- collapse/expand, rail click, and persistence
await run('collapse', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  const toggle = find(panel, 'sidepanel-toggle');
  toggle.click();
  const collapsed = {
    rail: (panel.className || '').split(/\s+/).includes('rail'),
    host: container.className,
    title: toggle.getAttribute('title'),
    aria: toggle.getAttribute('aria-label'),
    expanded: toggle.getAttribute('aria-expanded'),
    tabs: tabState(panel),
    stored: globalThis.localStorage.getItem('refdes.sidepanel.collapsed'),
  };
  // clicking a rail icon opens the panel on that tab
  attrValue(panel, 'data-tab', 'coverage').click();
  const opened = {
    rail: (panel.className || '').split(/\s+/).includes('rail'),
    host: container.className,
    tabs: tabState(panel),
    panes: paneState(panel),
    stored: globalThis.localStorage.getItem('refdes.sidepanel.collapsed'),
    title: toggle.getAttribute('title'),
  };
  // collapse again, then a reload keeps the rail
  toggle.click();
  const reloaded = await freshItem('REQ-001');
  const panel2 = find(reloaded, 'sidepanel');
  return {
    collapsed,
    opened,
    reloadRail: (panel2.className || '').split(/\s+/).includes('rail'),
    reloadHost: reloaded.className,
  };
});

// ---- below 1200 px the fresh page starts as a rail; an expand lasts the page
await run('narrow', async () => {
  globalThis.innerWidth = 1100;
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  const started = {
    rail: (panel.className || '').split(/\s+/).includes('rail'),
    host: container.className,
  };
  attrValue(panel, 'data-tab', 'coverage').click(); // a rail icon opens it
  const expanded = {
    rail: (panel.className || '').split(/\s+/).includes('rail'),
    tabs: tabState(panel),
  };
  await renderItem(container, 'REQ-001'); // a revision re-render, same page
  await tick(30);
  const panel2 = find(container, 'sidepanel');
  const rerendered = {
    rail: (panel2.className || '').split(/\s+/).includes('rail'),
    tabs: tabState(panel2),
  };
  const reloaded = await freshItem('REQ-001'); // the same narrow width, a reload
  const panel3 = find(reloaded, 'sidepanel');
  return {
    started,
    expanded,
    rerendered,
    reloadRail: (panel3.className || '').split(/\s+/).includes('rail'),
  };
});

// ---- the preview iframe is lazy
await run('lazyPreview', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  const before = Boolean(find(panel, 'preview-frame'));
  attrValue(panel, 'data-tab', 'preview').click();
  const frame = find(panel, 'preview-frame');
  const after = frame ? { src: frame.src, title: frame.getAttribute('title') } : null;
  attrValue(panel, 'data-tab', 'coverage').click();
  attrValue(panel, 'data-tab', 'preview').click();
  return {
    before,
    after,
    frames: panel.querySelectorAll('.preview-frame').length,
    openHref: (find(panel, 'open-preview') || {}).href || null,
  };
});

await run('lazyPreviewCollapsed', async () => {
  globalThis.localStorage.setItem('refdes.sidepanel.tab', 'preview');
  globalThis.localStorage.setItem('refdes.sidepanel.collapsed', '1');
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  const collapsed = {
    rail: (panel.className || '').split(/\s+/).includes('rail'),
    frame: Boolean(find(panel, 'preview-frame')),
  };
  find(panel, 'sidepanel-toggle').click(); // expand
  return {
    collapsed,
    framesAfterExpand: panel.querySelectorAll('.preview-frame').length,
    openHref: (find(panel, 'open-preview') || {}).href || null,
  };
});

// ---- a re-render keeps the open tab, rail state, scroll and picker focus
await run('rerender', async () => {
  const container = await freshItem('REQ-001');
  let panel = find(container, 'sidepanel');
  attrValue(panel, 'data-tab', 'coverage').click();
  const scroller = attrValue(panel, 'data-scroll-key', 'sidepanel-body');
  scroller.scrollTop = 123;
  await renderItem(container, 'REQ-001');
  await tick(30);
  panel = find(container, 'sidepanel');
  const otherTab = {
    tabs: tabState(panel),
    scrollTop: attrValue(panel, 'data-scroll-key', 'sidepanel-body').scrollTop,
  };
  // focus in the link editor's type-ahead survives too
  attrValue(panel, 'data-tab', 'links').click();
  const filter = find(panel, 'link-search');
  filter.focus();
  const key = filter.getAttribute('data-edit-key');
  await renderItem(container, 'REQ-001');
  await tick(30);
  panel = find(container, 'sidepanel');
  return {
    otherTab,
    key,
    tabsAfterFocus: tabState(panel),
    focusKey: document.activeElement ? document.activeElement.getAttribute('data-edit-key') : null,
    scrollAfterFocus: attrValue(panel, 'data-scroll-key', 'sidepanel-body').scrollTop,
  };
});

// ---- read-only items keep every block in the tabs
await run('readOnly', async () => {
  const container = await freshItem('LOG-001');
  const panel = find(container, 'sidepanel');
  const linksPane = allPanes(panel).find((pane) => pane.getAttribute('data-pane') === 'links');
  return {
    tabs: tabState(panel).map((tab) => tab.label),
    panes: paneState(panel),
    linksEdit: Boolean(find(panel, 'links-edit')),
    outgoing: (linksPane.textContent || '').includes('Outgoing')
      && (linksPane.textContent || '').includes('Incoming'),
    coverage: (sectionNode(panel, 'Coverage') || {}).textContent || null,
    checks: (sectionNode(panel, 'Checks') || {}).textContent || null,
    diagnostics: (sectionNode(panel, 'Diagnostics') || {}).textContent || null,
    openPreview: Boolean(find(panel, 'open-preview')),
  };
});

// ---- a link add inside the Links tab still reaches the one Save bar
await run('linkSave', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  const linksPane = allPanes(panel).find((pane) => pane.getAttribute('data-pane') === 'links');
  const add = find(panel, 'link-add-btn');
  const inLinks = Boolean(linksPane.querySelector('.link-add-btn'));
  if (!add) throw new Error('no link add button rendered inside the panel');
  add.click();
  const search = find(panel, 'link-search');
  search.value = 'BND-002';
  search.fire('input');
  const pick = findAll(panel, 'link-option').find(
    (option) => !(option.className || '').split(/\s+/).includes('dim')
  );
  if (!pick) throw new Error('no pickable link option rendered inside the panel');
  pick.click();
  await tick(5);
  const beforeSave = {
    text: (find(find(container, 'savebar'), 'edit-status') || {}).textContent || null,
    hidden: find(container, 'savebar').hidden,
    inLinks,
    posts: posts.length,
  };
  find(container, 'save').click();
  await tick(80);
  return {
    beforeSave,
    ops: posts.map((one) => (one ? one.op : null)),
    dirty: drafts.isDirty(drafts.getDraft('REQ-001')),
  };
});

// ---- the rail summary line: absent while the panel is open, present in the rail
await run('summary', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  const line = find(container, 'link-summary');
  const inHead = Boolean(line && line.parentNode.className.includes('item-header'));
  const openState = { present: Boolean(line), hidden: line ? line.hidden : null };
  const toggle = find(panel, 'sidepanel-toggle');
  toggle.click(); // collapse: the line appears with the rail
  const railedHidden = line.hidden;
  const ids = line.querySelectorAll('.link-sum-id').map((a) => ({ text: a.textContent, href: a.href }));
  const edit = find(line, 'link-sum-edit');
  const groups = (find(line, 'link-sum-groups') || { textContent: null }).textContent;
  toggle.click(); // expand: the line is absent again
  const reopenedHidden = line.hidden;
  // an item with nothing to summarise still offers the edit affordance
  const plain = await freshItem('REQ-002');
  const plainLine = find(plain, 'link-summary');
  const plainHidden = plainLine.hidden;
  find(find(plain, 'sidepanel'), 'sidepanel-toggle').click();
  return {
    inHead,
    openState,
    railedHidden,
    groups,
    text: line.textContent,
    ids,
    editTitle: edit.getAttribute('title'),
    reopenedHidden,
    plainHidden,
    plainText: plainLine.textContent,
  };
});

// ---- the narrow-window rail default shows the line from the first paint
await run('summaryNarrow', async () => {
  globalThis.innerWidth = 1100;
  const container = await freshItem('REQ-001');
  const line = find(container, 'link-summary');
  const atBuild = line.hidden;
  attrValue(find(container, 'sidepanel'), 'data-tab', 'checks').click(); // expand
  return { atBuild, afterOpen: line.hidden };
});

// ---- "edit links" opens the panel on the Links tab
await run('summaryEdit', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  const toggle = find(panel, 'sidepanel-toggle');
  toggle.click(); // collapse
  attrValue(panel, 'data-tab', 'coverage').click(); // open on Coverage
  toggle.click(); // collapse again
  find(find(container, 'link-summary'), 'link-sum-edit').click();
  return {
    rail: (panel.className || '').split(/\s+/).includes('rail'),
    on: tabState(panel).filter((tab) => tab.on).map((tab) => tab.tab),
    hidden: find(container, 'link-summary').hidden,
  };
});

// ---- a read-only item's outgoing links are summarised too
await run('summaryReadOnly', async () => {
  const container = await freshItem('LOG-001');
  const panel = find(container, 'sidepanel');
  find(panel, 'sidepanel-toggle').click();
  return { text: find(container, 'link-summary').textContent };
});

// ---- the rail's summary line follows the draft (pending adds/removes)
await run('summaryPending', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  find(panel, 'sidepanel-toggle').click(); // rail: the line is visible
  const line = () => find(container, 'link-summary').textContent;
  const start = line();
  drafts.draftLinkAdd('REQ-001', 'governs', 'BND-002');
  await tick(50); // a pending add resolves its label from the candidate rows
  const added = line();
  drafts.draftLinkRemove('REQ-001', 'governs', 'BND-001');
  const removed = line();
  drafts.draftLinkCancel('REQ-001', 'governs', 'BND-002');
  drafts.draftLinkCancel('REQ-001', 'governs', 'BND-001');
  return { start, added, removed, undone: line() };
});

// ---- the summary follows the draft under the ROUTE handle, not item.handle
await run('summarySurrogate', async () => {
  const container = await freshItem('REQ-007');
  const panel = find(container, 'sidepanel');
  find(panel, 'sidepanel-toggle').click();
  const line = () => find(container, 'link-summary').textContent;
  const start = line();
  drafts.draftLinkAdd('REQ-007', 'governs', 'BND-002'); // the route handle
  await tick(50); // the added handle resolves against the candidate rows
  return { start, added: line(), badge: tabState(panel).find((tab) => tab.tab === 'links').count };
});

// ---- the payload's REAL shapes: bare outgoing, composite (renamed) edit
// targets, removes as raw text, adds as candidate handles. Under these
// shapes the old summary arithmetic (raw removes matched against bare ids,
// adds shown as raw text) fails on every step.
await run('realShapes', async () => {
  const container = await freshItem('REQ-009');
  const panel = find(container, 'sidepanel');
  find(panel, 'sidepanel-toggle').click(); // rail: the line is visible
  const line = () => find(container, 'link-summary').textContent;
  const badge = () => tabState(panel).find((tab) => tab.tab === 'links').count;
  const hrefs = () => find(container, 'link-summary')
    .querySelectorAll('.link-sum-id').map((a) => a.href);
  await tick(50); // the composite kept target resolves against the rows
  const start = { text: line(), badge: badge() };
  drafts.draftLinkRemove('REQ-009', 'governs', 'BND-009@k9'); // the RAW text
  const removed = { text: line(), badge: badge() };
  drafts.draftLinkCancel('REQ-009', 'governs', 'BND-009@k9');
  const undoneRemove = { text: line(), badge: badge() };
  drafts.draftLinkAdd('REQ-009', 'governs', 'BND-002@k3'); // the HANDLE
  const added = { text: line(), badge: badge(), hrefs: hrefs() };
  drafts.draftLinkCancel('REQ-009', 'governs', 'BND-002@k3');
  return { start, removed, undoneRemove, added, undoneAdd: line() };
});

// ---- a pending add reads as a plain ellipsis until the candidate rows
// resolve it -- never as the key/handle it is waiting to shed
await run('summaryPlaceholder', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  find(panel, 'sidepanel-toggle').click();
  const line = () => find(container, 'link-summary').textContent;
  const start = line();
  drafts.draftLinkAdd('REQ-001', 'governs', 'kk7x2q'); // bare-key handle, rows in flight
  const immediate = line();
  await tick(50); // rows arrive, the label resolves
  return {
    start,
    immediate,
    hasKey: immediate.includes('k3'),
    resolved: line(),
    hrefs: find(container, 'link-summary').querySelectorAll('.link-sum-id').map((a) => a.href),
  };
});

// ---- a fetch discarded mid-flight (rail event while the label rows are in
// flight) must REFETCH: the add can't stay stuck at `…` until a re-render
await run('summaryLateFetch', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  find(panel, 'sidepanel-toggle').click(); // rail
  globalThis.fetchDelay = 120;
  drafts.draftLinkAdd('REQ-001', 'governs', 'kk7x2q'); // rows in flight
  const mid = find(container, 'link-summary').textContent;
  globalThis.fetchDelay = 0;
  find(panel, 'sidepanel-toggle').click(); // expand: repaints, the pane moves on
  find(panel, 'sidepanel-toggle').click(); // collapse: a newer paint, rowsFetched set
  const afterRail = find(container, 'link-summary').textContent;
  await tick(450); // the discarded fetch lands, is dropped, refetches, resolves
  return { mid, afterRail, final: find(container, 'link-summary').textContent };
});

// ---- an EXPAND must not repaint the summary (it is hidden the moment it
// is painted); a draft event while open leaves the hidden line stale
await run('summaryExpandSkip', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  find(panel, 'sidepanel-toggle').click(); // rail
  drafts.draftLinkAdd('REQ-001', 'governs', 'kk7x2q');
  await tick(50); // rows resolve: the railed line reads BND-003
  const railed = find(container, 'link-summary').textContent;
  find(panel, 'sidepanel-toggle').click(); // expand: no repaint of the hidden line
  drafts.draftLinkCancel('REQ-001', 'governs', 'kk7x2q'); // links event, panel open
  const openText = find(container, 'link-summary').textContent;
  const openHidden = find(container, 'link-summary').hidden;
  find(panel, 'sidepanel-toggle').click(); // collapse: repaints, current story
  return { railed, openText, openHidden, back: find(container, 'link-summary').textContent };
});

// ---- homing the item tears the panel's draft subscription down
await run('teardown', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  find(panel, 'sidepanel-toggle').click();
  const linksCount = () => tabState(panel).find((tab) => tab.tab === 'links').count;
  const start = linksCount();
  drafts.draftLinkAdd('REQ-001', 'governs', 'BND-002');
  const withDraft = linksCount();
  homeSidePanel(container);
  drafts.draftLinkAdd('REQ-001', 'refines', 'BND-002');
  const afterHome = linksCount(); // dead subscription: the count must not move
  return { start, withDraft, afterHome };
});

// ---- the Links count follows pending (unsaved) link ops, no re-render
await run('pendingCounts', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  panel.setAttribute('data-marker', '1'); // no full render may replace this panel
  const linksCount = () => tabState(panel).find((tab) => tab.tab === 'links').count;
  const start = linksCount();
  // W5: an add is popup -> type -> click the (unlinked) option.
  const add = findAll(panel, 'link-add-btn').find(
    (button) => (button.getAttribute('title') || '').includes('governs'),
  );
  add.click();
  const input = findAll(panel, 'link-search').find(
    (node) => (node.getAttribute('data-edit-key') || '').includes('governs'),
  );
  input.value = 'BND';
  input.fire('input');
  findAll(panel, 'link-option').find((option) => !(option.className || '').includes('dim')).click();
  const afterAdd = linksCount();
  const remove = findAll(panel, 'link-remove')[0];
  remove.click();
  const afterRemove = linksCount();
  const undo = findAll(panel, 'link-undo').find(
    (button) => (button.parentNode.className || '').includes('remove'),
  );
  undo.click();
  return {
    start,
    afterAdd,
    afterRemove,
    afterUndo: linksCount(),
    samePanel: Boolean(attrValue(container, 'data-marker', '1')),
    posts: posts.length,
  };
});

// ---- restoreScroll stops re-applying once the reader scrolls
await run('scrollGuard', async () => {
  const container = new FakeNode('div');
  const node = new FakeNode('div');
  node.setAttribute('data-scroll-key', 'pane');
  node.scrollHeight = 100;
  node.clientHeight = 100;
  container.appendChild(node);
  restoreScroll(container, [{ key: 'pane', top: 80 }]);
  const first = node.scrollTop; // clamped: the target is not reachable yet
  node.scrollHeight = 500; // the late rows arrive
  flushMutations();
  const restored = node.scrollTop; // the loop must have re-applied: clamped 0 is not a reader
  // a reader who scrolls right after the rebuild is not yanked back
  const pane2 = new FakeNode('div');
  pane2.setAttribute('data-scroll-key', 'pane2');
  pane2.scrollHeight = 100;
  pane2.clientHeight = 100;
  const container2 = new FakeNode('div');
  container2.appendChild(pane2);
  restoreScroll(container2, [{ key: 'pane2', top: 80 }]);
  pane2.scrollHeight = 200;
  pane2.scrollTop = 12; // the reader scrolls away
  pane2.fire('scroll');
  pane2.scrollHeight = 500; // late rows arrive under the reader
  flushMutations();
  const kept = pane2.scrollTop;
  // a reader who does NOT scroll keeps the re-applies until reachable
  const pane3 = new FakeNode('div');
  pane3.setAttribute('data-scroll-key', 'pane3');
  pane3.scrollHeight = 100;
  pane3.clientHeight = 100;
  const container3 = new FakeNode('div');
  container3.appendChild(pane3);
  restoreScroll(container3, [{ key: 'pane3', top: 60 }]);
  pane3.scrollHeight = 500;
  flushMutations();
  const held = pane3.scrollTop;
  // once the target is reachable the observer is done: later scrolls stand
  pane3.scrollHeight = 200;
  pane3.scrollTop = 30;
  pane3.fire('scroll');
  flushMutations();
  return { first, restored, kept, held, afterReach: pane3.scrollTop };
});

// ---- the Links tab keeps ONE "Links" heading
await run('linksHeadings', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  const pane = allPanes(panel).find((node) => node.getAttribute('data-pane') === 'links');
  return { headings: pane.querySelectorAll('h2, h3').map((h) => h.textContent) };
});

// ---- popup state survives a same-item re-render, not navigation to a new item
await run('popupState', async () => {
  const container = new FakeNode('div');
  await renderItem(container, 'REQ-001');
  await tick(30);
  let panel = find(container, 'sidepanel');
  find(panel, 'link-add-btn').click();
  const search = find(panel, 'link-search');
  search.value = 'BND';
  search.fire('input');
  const openQuery = { open: !search.parentNode.hidden, query: search.value };
  // a revision re-render of the SAME item keeps it
  await renderItem(container, 'REQ-001');
  await tick(30);
  panel = find(container, 'sidepanel');
  const search2 = find(panel, 'link-search');
  const sameItem = { open: !search2.parentNode.hidden, query: search2.value };
  // navigating to another item evicts it
  const other = new FakeNode('div');
  await renderItem(other, 'REQ-002');
  await tick(30);
  // and coming back starts closed and empty
  await renderItem(container, 'REQ-001');
  await tick(30);
  panel = find(container, 'sidepanel');
  const search3 = find(panel, 'link-search');
  return {
    openQuery,
    sameItem,
    backHome: { open: !search3.parentNode.hidden, query: search3.value },
  };
});

// ---- incoming titles are fetched only when the Links tab is shown, once per revision
await run('incomingLazy', async () => {
  globalThis.localStorage.setItem('refdes.sidepanel.tab', 'checks');
  const container = await freshItem('REQ-002');
  const panel = find(container, 'sidepanel');
  const hiddenFetches = incomingFetches; // Links pane built hidden: no titles fetch
  attrValue(panel, 'data-tab', 'links').click();
  await tick(30);
  const afterShow = incomingFetches;
  const row = findAll(panel, 'link-incoming-row')[0];
  const titles = row
    ? { verb: (find(row, 'link-incoming-verb') || {}).textContent,
        id: (find(row, 'link-incoming-id') || {}).textContent,
        title: (find(row, 'link-incoming-title') || {}).textContent }
    : null;
  // a revision re-render of the same item reuses the cached page
  await renderItem(container, 'REQ-002');
  await tick(30);
  return { hiddenFetches, afterShow, titles, reusedAfterRerender: incomingFetches === afterShow };
});

// ---- incoming rows and the "any type" verb label
await run('incomingLabels', async () => {
  const container = await freshItem('REQ-001');
  const panel = find(container, 'sidepanel');
  await tick(30);
  const rows = findAll(panel, 'link-incoming-row').map((row) => ({
    verb: (find(row, 'link-incoming-verb') || {}).textContent,
    id: (find(row, 'link-incoming-id') || {}).textContent,
    title: (find(row, 'link-incoming-title') || {}).textContent,
  }));
  const anyType = await freshItem('REQ-003');
  const anyPanel = find(anyType, 'sidepanel');
  return {
    rows,
    anyTypeLabel: (find(anyPanel, 'link-verb-type') || {}).textContent || null,
  };
});

console.log(JSON.stringify(results));
"""


_NODE_RESULT = None


def _run_harness():
    global _NODE_RESULT
    if _NODE_RESULT is not None:
        return _NODE_RESULT
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    # A -e command line crosses the 32k CreateProcess limit on Windows once
    # the scenarios grow; a file on disk has no such limit (the live-calc
    # harness already runs this way).
    with tempfile.TemporaryDirectory() as td:
        harness = Path(td) / "harness.mjs"
        harness.write_text(script, encoding="utf-8")
        proc = subprocess.run(
            [NODE, str(harness)],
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
def test_the_panel_has_the_four_tabs_and_opens_on_links():
    r = _scenario("defaults")
    assert r["hasPanel"] is True
    assert [tab["label"] for tab in r["tabs"]] == ["Links", "Checks", "Coverage", "Preview"]
    assert [tab["tab"] for tab in r["tabs"] if tab["on"]] == ["links"]
    assert {pane["name"]: pane["hidden"] for pane in r["panes"]} == {
        "links": False, "checks": True, "coverage": True, "preview": True,
    }
    assert r["rail"] is False
    assert "sidepanel-host" in r["host"].split()
    assert "sidepanel-railed" not in r["host"].split()
    # every block still renders, now inside the panel
    assert r["linksEdit"] is True
    assert r["outgoing"] is True
    assert r["checksBlock"] is True
    assert r["diagnosticsBlock"] is True
    assert r["coverageBlock"] is True
    assert r["openPreview"] is True
    # the preview iframe is built only when its tab is shown
    assert r["frame"] is False
    assert r["toggle"]["title"] == "Collapse the panel"
    assert r["toggle"]["aria"] == "Collapse the panel"
    assert r["toggle"]["expanded"] == "true"
    assert r["toggle"]["icon"] is True


@skip
def test_the_checks_label_counts_only_failing_checks():
    r = _scenario("defaults")
    checks = next(tab for tab in r["tabs"] if tab["tab"] == "checks")
    # one ok:false check; the ok:null check and the check_violation diagnostic
    # (which duplicates that failing check) are not counted twice.
    assert checks["count"] == "1", checks
    assert "bad" in checks["countClass"].split()
    links = next(tab for tab in r["tabs"] if tab["tab"] == "links")
    assert links["count"] == "3", links
    assert "bad" not in links["countClass"].split()


@skip
def test_switching_tabs_persists_the_open_tab_across_a_reload():
    r = _scenario("switching")
    on = [tab["tab"] for tab in r["afterClick"]["tabs"] if tab["on"]]
    assert on == ["checks"]
    hidden = {pane["name"]: pane["hidden"] for pane in r["afterClick"]["panes"]}
    assert hidden["checks"] is False and hidden["links"] is True
    assert r["stored"] == "checks"
    assert [tab["tab"] for tab in r["reloadTabs"] if tab["on"]] == ["checks"]
    assert {pane["name"]: pane["hidden"] for pane in r["reloadPanes"]}["checks"] is False


@skip
def test_collapse_expand_and_rail_icons_persist():
    r = _scenario("collapse")
    assert r["collapsed"]["rail"] is True
    assert "sidepanel-railed" in r["collapsed"]["host"].split()
    assert r["collapsed"]["title"] == "Expand the panel"
    assert r["collapsed"]["aria"] == "Expand the panel"
    assert r["collapsed"]["expanded"] == "false"
    assert r["collapsed"]["stored"] == "1"
    # a rail hides the labels, so every tab keeps a tooltip and a name
    for tab in r["collapsed"]["tabs"]:
        assert tab["title"], tab
        assert tab["aria"], tab
    # a rail icon opens the panel on its tab
    assert r["opened"]["rail"] is False
    assert "sidepanel-railed" not in r["opened"]["host"].split()
    assert [tab["tab"] for tab in r["opened"]["tabs"] if tab["on"]] == ["coverage"]
    assert {pane["name"]: pane["hidden"] for pane in r["opened"]["panes"]}["coverage"] is False
    assert r["opened"]["stored"] == "0"
    assert r["opened"]["title"] == "Collapse the panel"
    # collapsed again, then a reload starts as a rail
    assert r["reloadRail"] is True
    assert "sidepanel-railed" in r["reloadHost"].split()


@skip
def test_below_1200px_starts_as_a_rail_and_an_expand_lasts_the_page():
    r = _scenario("narrow")
    assert r["started"]["rail"] is True
    assert "sidepanel-railed" in r["started"]["host"].split()
    assert r["expanded"]["rail"] is False
    assert [tab["tab"] for tab in r["expanded"]["tabs"] if tab["on"]] == ["coverage"]
    # a revision re-render is still the same page: the expand wins
    assert r["rerendered"]["rail"] is False
    assert [tab["tab"] for tab in r["rerendered"]["tabs"] if tab["on"]] == ["coverage"]
    # a reload at the narrow width goes back to the rail
    assert r["reloadRail"] is True


@skip
def test_the_preview_iframe_is_lazy():
    r = _scenario("lazyPreview")
    assert r["before"] is False
    assert r["after"] is not None
    assert r["after"]["src"] == "/preview/items%2Freq-001.html", r["after"]
    assert r["after"]["title"] == "Rendered preview of this item"
    assert r["frames"] == 1
    assert r["openHref"] == "/preview/items%2Freq-001.html"


@skip
def test_a_collapsed_panel_does_not_load_the_preview_until_expanded():
    r = _scenario("lazyPreviewCollapsed")
    assert r["collapsed"]["rail"] is True
    assert r["collapsed"]["frame"] is False
    assert r["framesAfterExpand"] == 1
    assert r["openHref"] == "/preview/items%2Freq-001.html"


@skip
def test_a_rerender_keeps_the_tab_rail_scroll_and_picker_focus():
    r = _scenario("rerender")
    assert [tab["tab"] for tab in r["otherTab"]["tabs"] if tab["on"]] == ["coverage"]
    assert r["otherTab"]["scrollTop"] == 123
    assert r["key"] == "link-search:governs"
    assert [tab["tab"] for tab in r["tabsAfterFocus"] if tab["on"]] == ["links"]
    assert r["focusKey"] == "link-search:governs"
    assert r["scrollAfterFocus"] == 123


@skip
def test_read_only_items_keep_every_block_in_the_tabs():
    r = _scenario("readOnly")
    assert r["tabs"] == ["Links", "Checks", "Coverage", "Preview"]
    assert r["linksEdit"] is False
    assert r["outgoing"] is True
    assert "not coverable" in r["coverage"]
    assert "Checks" in r["checks"]
    assert "Diagnostics" in r["diagnostics"]
    assert r["openPreview"] is True


@skip
def test_a_link_add_in_the_tab_reaches_the_save_bar_and_saves():
    r = _scenario("linkSave")
    assert r["beforeSave"]["inLinks"] is True
    assert r["beforeSave"]["hidden"] is False
    assert r["beforeSave"]["text"] == "Unsaved: 1 link change"
    assert r["beforeSave"]["posts"] == 0
    assert "add_link" in r["ops"], r["ops"]
    assert r["dirty"] is False


@skip
def test_popup_state_survives_a_same_item_rerender_not_a_navigation():
    r = _scenario("popupState")
    assert r["openQuery"] == {"open": True, "query": "BND"}
    # a revision re-render of the SAME item keeps the open popup and its query
    assert r["sameItem"] == {"open": True, "query": "BND"}
    # navigating to another item and back starts the popup closed and empty
    assert r["backHome"] == {"open": False, "query": ""}


@skip
def test_incoming_titles_fetch_only_when_the_links_tab_shows_and_once_per_revision():
    r = _scenario("incomingLazy")
    assert r["hiddenFetches"] == 0, r
    assert r["afterShow"] == 1, r
    assert r["titles"] == {"verb": "verified_by", "id": "TST-001", "title": "Test one"}, r["titles"]
    assert r["reusedAfterRerender"] is True, r


@skip
def test_incoming_rows_and_the_any_type_verb_label_render():
    r = _scenario("incomingLabels")
    assert r["rows"] == [{"verb": "verified_by", "id": "TST-001", "title": "Test one"}], r["rows"]
    assert r["anyTypeLabel"] == "→ any type", r["anyTypeLabel"]


def test_the_sidepanel_stylesheet_is_linked_after_style():
    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    assert html.index("/edit/static/style.css") < html.index("/edit/static/sidepanel.css")


def test_the_item_view_builds_the_panel_and_homes_it_off_an_item():
    with open(os.path.join(STATIC, "item.js"), encoding="utf-8") as fh:
        item = fh.read()
    with open(os.path.join(STATIC, "app.js"), encoding="utf-8") as fh:
        app = fh.read()
    assert "from './sidepanel.js'" in item
    assert "createSidePanel(container, item" in item
    assert app.count("homeSidePanel(detailPane)") >= 2


def _css_rule(name: str, selector: str) -> str:
    """The declaration block of one rule, '' when the file has no such rule."""
    import re

    with open(os.path.join(STATIC, name), encoding="utf-8") as fh:
        css = fh.read()
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    return match.group(1) if match else ""


def test_the_rail_marks_which_tab_is_open():
    # A rail tab's indicator is the border the rail rule reserves; the .on
    # rule must paint it with a colour, not leave it transparent.
    rule = _css_rule("sidepanel.css", ".sidepanel.rail .sidepanel-tab.on")
    assert rule, "the rail .on rule is missing"
    assert "transparent" not in rule, rule
    assert "var(--accent)" in rule, rule


@skip
def test_the_summary_line_hides_while_the_panel_is_open():
    r = _scenario("summary")
    assert r["inHead"] is True
    assert r["openState"] == {"present": True, "hidden": True}
    assert r["railedHidden"] is False
    assert r["reopenedHidden"] is True


@skip
def test_the_summary_line_lists_targets_and_the_empty_verbs():
    r = _scenario("summary")
    assert r["groups"] == "governs BND-001 · refines REQ-000, REQ-002", r["groups"]
    assert r["text"] == "governs BND-001 · refines REQ-000, REQ-002 · edit links"
    assert r["plainHidden"] is True
    assert r["plainText"] == "show links"


@skip
def test_the_summary_ids_are_links_to_their_items():
    r = _scenario("summary")
    assert [one["text"] for one in r["ids"]] == ["BND-001", "REQ-000", "REQ-002"]
    assert r["ids"][0]["href"] == "#/items/BND-001"
    assert "Links tab" in (r["editTitle"] or "")


@skip
def test_the_summary_line_is_there_in_the_narrow_rail_default():
    r = _scenario("summaryNarrow")
    assert r["atBuild"] is False
    assert r["afterOpen"] is True


@skip
def test_edit_links_opens_the_panel_on_the_links_tab():
    r = _scenario("summaryEdit")
    assert r["rail"] is False
    assert r["on"] == ["links"]
    assert r["hidden"] is True


@skip
def test_a_read_only_item_gets_a_summary_line_too():
    r = _scenario("summaryReadOnly")
    assert r["text"] == "follows LOG-000 · relates_to: none · show links", r["text"]


@skip
def test_the_rail_summary_follows_the_draft():
    r = _scenario("summaryPending")
    assert r["start"] == "governs BND-001 · refines REQ-000, REQ-002 · edit links", r["start"]
    assert r["added"] == "governs BND-001, BND-002 · refines REQ-000, REQ-002 · edit links", r["added"]
    assert r["removed"] == "governs BND-002 · refines REQ-000, REQ-002 · edit links", r["removed"]
    assert r["undone"] == r["start"], r["undone"]


@skip
def test_the_summary_follows_the_draft_under_a_surrogate_item_handle():
    r = _scenario("summarySurrogate")
    assert r["start"] == "governs BND-001 · edit links", r["start"]
    assert r["added"] == "governs BND-001, BND-002 · edit links", r["added"]
    assert r["badge"] == "2", r


@skip
def test_the_summary_and_badge_survive_the_real_payload_shapes():
    # outgoing carries bare ids, edit.links carries the RAW stored text
    # (a composite label of a renamed target), removes arrive as raw text,
    # adds arrive as candidate handles -- exactly as serve/api.py sends them.
    r = _scenario("realShapes")
    assert r["start"] == {"text": "governs BND-001 · edit links", "badge": "1"}, r["start"]
    # a pending remove of the RAW text registers: badge drops, id goes
    assert r["removed"] == {"text": "governs: none · edit links", "badge": "0"}, r["removed"]
    assert r["undoneRemove"] == r["start"], r["undoneRemove"]
    # a pending add of a HANDLE shows and links the candidate's display id
    assert r["added"]["text"] == "governs BND-001, BND-002 · edit links", r["added"]
    assert r["added"]["badge"] == "2", r["added"]
    assert r["added"]["hrefs"] == ["#/items/BND-001", "#/items/BND-002"], r["added"]
    assert r["undoneAdd"] == r["start"]["text"], r["undoneAdd"]


@skip
def test_a_pending_add_is_an_ellipsis_until_its_rows_resolve_it():
    r = _scenario("summaryPlaceholder")
    assert r["start"] == "governs BND-001 · refines REQ-000, REQ-002 · edit links", r["start"]
    assert r["immediate"] == "governs BND-001, … · refines REQ-000, REQ-002 · edit links", r["immediate"]
    assert r["hasKey"] is False
    assert r["resolved"] == "governs BND-001, BND-003 · refines REQ-000, REQ-002 · edit links", r["resolved"]
    assert "#/items/BND-003" in r["hrefs"], r["hrefs"]
    assert not any("kk7x2q" in href for href in r["hrefs"]), r["hrefs"]


@skip
def test_a_discarded_label_fetch_refetches_instead_of_stalling():
    r = _scenario("summaryLateFetch")
    assert "…" in r["mid"] and "BND-003" not in r["mid"], r
    assert "…" in r["afterRail"], r
    assert "BND-003" in r["final"] and "…" not in r["final"], r


@skip
def test_an_expand_does_not_repaint_the_hidden_summary():
    r = _scenario("summaryExpandSkip")
    assert "BND-003" in r["railed"], r
    assert r["openText"] == r["railed"], r
    assert r["openHidden"] is True, r
    assert "BND-003" not in r["back"], r


@skip
def test_homing_the_item_tears_the_panel_draft_subscription_down():
    r = _scenario("teardown")
    assert r["start"] == "3", r
    assert r["withDraft"] == "4", r
    assert r["afterHome"] == "4", r


@skip
def test_the_links_count_follows_pending_link_ops_without_a_render():
    r = _scenario("pendingCounts")
    assert r["start"] == "3", r
    assert r["afterAdd"] == "4", r
    assert r["afterRemove"] == "3", r
    assert r["afterUndo"] == "4", r
    assert r["samePanel"] is True
    assert r["posts"] == 0


@skip
def test_restore_scroll_restores_late_and_leaves_a_scrolling_reader():
    r = _scenario("scrollGuard")
    assert r["first"] == 0, r  # clamped: the target is not reachable yet
    assert r["restored"] == 80, r  # late rows arriving must restore the position
    assert r["kept"] == 12, r  # the rebuild must not yank the reader back
    assert r["held"] == 60, r  # a reader who stays keeps the re-applies
    assert r["afterReach"] == 30, r


@skip
def test_the_links_tab_keeps_one_links_heading():
    r = _scenario("linksHeadings")
    assert r["headings"].count("Links") == 1, r


def test_the_summary_line_clips_without_reflowing_the_header():
    css = _css_rule("sidepanel.css", ".link-sum-groups")
    assert "text-overflow: ellipsis" in css, css
    assert "white-space: nowrap" in css, css
    edit = _css_rule("sidepanel.css", ".link-sum-edit")
    assert "flex: none" in edit, edit
    hidden = _css_rule("sidepanel.css", ".link-summary[hidden]")
    assert "display: none" in hidden, hidden
