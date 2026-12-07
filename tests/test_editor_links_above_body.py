"""The editable link pickers moved from above the body into the side panel's
Links tab (W4a; they were mounted between the field table and the body by an
earlier slice).

docs/design/editor-compact-layout.md D8 replaces everything that used to sit
below the body with the docked side panel, and D9 puts the link editor in its
Links tab. The item view now passes ``editor.linksSection`` to
``sidepanel.js`` instead of appending it directly, so the picker is inside the
panel's Links pane -- after the body in document order -- and a read-only item
still renders no picker at all.

Same posture as test_editor_font_setting.py: no browser, the REAL served
modules under node -- item.js's renderItem over editor.js/links.js/sidepanel.js
and the real drafts.js -- with a small DOM stub.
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
    this._parent = null;
    this._text = '';
    this.value = '';
    this.type = '';
    this.name = '';
    this.checked = false;
    this.disabled = false;
    this.hidden = false;
    this.rows = 0;
    this.readOnly = false;
    this.placeholder = '';
    this.src = '';
    this.alt = '';
    this.loading = '';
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

  set textContent(value) { this._text = String(value); this.children = []; }
  get textContent() {
    return this.children.length
      ? this.children.map((child) => child.textContent).join('')
      : this._text;
  }

  get firstChild() { return this.children[0] || null; }

  appendChild(child) {
    child.parentNode = this;
    child._parent = this;
    this.children.push(child);
    return child;
  }

  replaceChild(newChild, oldChild) {
    const at = this.children.indexOf(oldChild);
    if (at >= 0) this.children[at] = newChild;
    newChild.parentNode = this;
    oldChild.parentNode = null;
    return oldChild;
  }

  remove() {
    const parent = this.parentNode || this._parent;
    if (parent) parent.children = parent.children.filter((child) => child !== this);
  }

  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((candidate) => candidate !== fn);
  }
  dispatchEvent(type, event = {}) {
    const detail = Object.assign({ type, target: this }, event);
    for (const fn of this.listeners[type] || []) fn(detail);
    if (this.parentNode) this.parentNode.dispatchEvent(type, detail);
  }
  click() { this.dispatchEvent('click'); }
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
  querySelectorAll(selector) {
    const out = [];
    const matches = (node) => {
      if (selector.startsWith('.')) {
        return (node.className || '').split(/\s+/).includes(selector.slice(1));
      }
      if (selector.startsWith('[') && selector.endsWith(']')) {
        return node.getAttribute(selector.slice(1, -1)) !== null;
      }
      if (selector.includes('.')) {
        const [tag, cls] = selector.split('.');
        return (!tag || node.tagName === tag.toUpperCase())
          && (node.className || '').split(/\s+/).includes(cls);
      }
      return node.tagName === selector.toUpperCase();
    };
    const walk = (node) => {
      for (const child of node.children) {
        if (matches(child)) out.push(child);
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

function findAllTag(root, tag) {
  const out = [];
  const walk = (node) => {
    if (node && node.tagName === tag.toUpperCase()) out.push(node);
    for (const child of (node && node.children) || []) walk(child);
  };
  walk(root);
  return out;
}

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createTextNode: (text) => ({ nodeType: 3, textContent: String(text) }),
  querySelector: (selector) => (selector.includes('refdes-token') ? { content: 'tok' } : null),
  activeElement: null,
  body: new FakeNode('body'),
};
globalThis.window = { addEventListener: () => {}, dispatchEvent: () => false };
globalThis.CustomEvent = class CustomEvent {
  constructor(type, init = {}) { this.type = type; this.detail = init.detail; }
};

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

function item(handle, links, editable) {
  return {
    id: handle,
    handle,
    title: 'Placement',
    type: 'DEC',
    board: 'main',
    source_file: 'decisions.md',
    source_line: 1,
    fields: { title: 'Placement' },
    inherited_fields: [],
    body: 'test body',
    links: { outgoing: {}, incoming: {} },
    coverage: null,
    checks: [],
    diagnostics: [],
    page: 'items/dec-001',
    revision: 'rev-0',
    edit: {
      editable,
      file_revision: 'rev-0',
      fields: {},
      body: { editable },
      links,
    },
  };
}

const ITEMS = {
  'DEC-001': item('DEC-001', {
    satisfies: { editable: true, targets: [], target_types: ['requirement'] },
  }, true),
  'LOG-001': item('LOG-001', {}, false),
};

globalThis.fetch = async (path) => {
  const p = String(path);
  let payload = {};
  if (p.startsWith('/api/images')) payload = { images: [], asset_dirs: [] };
  else if (p.startsWith('/api/items')) payload = { items: [], total: 0 };
  else if (p.includes('/sources')) payload = { files: [] };
  else {
    const handle = decodeURIComponent(p.split('/api/item/')[1] || '').split('/')[0];
    payload = ITEMS[handle] || {};
  }
  return { ok: true, status: 200, statusText: 'OK', json: async () => payload };
};

const { renderItem } = await import(url('item.js'));

const tick = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// The direct child of the container that holds `node`, or -1.
function topLevelIndex(container, node) {
  let cursor = node;
  while (cursor && cursor.parentNode && cursor.parentNode !== container) cursor = cursor.parentNode;
  return cursor ? container.children.indexOf(cursor) : -1;
}

// Whether an ancestor between `node` and `container` carries `cls`.
function insideClass(node, container, cls) {
  let cursor = node;
  while (cursor && cursor !== container) {
    if ((cursor.className || '').split(/\s+/).includes(cls)) return true;
    cursor = cursor.parentNode;
  }
  return false;
}

const results = {};

{
  const container = new FakeNode('div');
  await renderItem(container, 'DEC-001');
  await tick(30);
  const table = find(container, 'fields');
  const links = find(container, 'links-edit');
  const area = find(container, 'body-edit');
  results.editable = {
    hasTable: Boolean(table),
    hasLinks: Boolean(links),
    linksHeading: links ? (findAllTag(links, 'h3')[0] || {}).textContent || null : null,
    hasBody: Boolean(area),
    tableIndex: table ? topLevelIndex(container, table) : -1,
    linksIndex: links ? topLevelIndex(container, links) : -1,
    bodyIndex: area ? topLevelIndex(container, area) : -1,
    inPanel: links ? insideClass(links, container, 'sidepanel-pane') : false,
    // the Edit block's Save bar still exists, just no longer around the picker
    saveInBody: find(container, 'save') ? topLevelIndex(container, find(container, 'save')) : -1,
  };
}

{
  const container = new FakeNode('div');
  await renderItem(container, 'LOG-001');
  await tick(30);
  results.readOnly = {
    hasLinks: Boolean(find(container, 'links-edit')),
    linksHeadings: findAllTag(container, 'h3').map((h) => h.textContent),
    hasBody: Boolean(find(container, 'body-edit')),
  };
}

console.log(JSON.stringify(results));
"""


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_the_link_pickers_live_in_the_side_panels_links_tab():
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

    page = results["editable"]
    assert page["hasTable"] and page["hasLinks"] and page["hasBody"], page
    assert page["linksHeading"] == "Links"
    assert page["inPanel"] is True, (
        "the editable link pickers are not inside the side panel's Links tab: "
        f"linksIndex={page['linksIndex']} bodyIndex={page['bodyIndex']}"
    )
    assert page["bodyIndex"] < page["linksIndex"], (
        "the side panel must follow the body it now sits beside: "
        f"body={page['bodyIndex']} panel={page['linksIndex']}"
    )

    read_only = results["readOnly"]
    assert read_only["hasLinks"] is False, (
        "a read-only item rendered a link picker section"
    )
    assert "Links" not in read_only["linksHeadings"], (
        f"a read-only item rendered a stray editable-link heading: {read_only['linksHeadings']!r}"
    )
    assert read_only["hasBody"] is False
