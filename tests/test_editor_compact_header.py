"""The compact item header, inherited fields and one sticky Save bar (W3).

docs/design/editor-compact-layout.md D5-D7. The item view (item.js) now renders:

- a header row with ``ID — title`` and the one Navis toggle (re-parented out of
  the body it was mounted on), then ONE metadata line carrying the type/board/
  workspace chips, the seal/import state, stage, check and ``file:line``;
- a two-column field grid for the fields set on the item, with fields that are
  only inherited folded into one ``Inherited: owner J. Bin · status active —
  override`` line; "override" turns them back into the same controls;
- one Save bar, the item pane's last child so it can stick to the bottom, hidden
  while the draft is clean and listing the unsaved counts otherwise. Save is
  the only primary button.

The switching case is pinned too: drafts are per handle in drafts.js, so
switching items keeps the other item's draft (the design's default). No switch
refusal is added, because nothing is dropped silently today.

Same posture as tests/test_editor_links_above_body.py: the REAL served modules
under node with a small DOM stub. Red before the change: no item-header, no
field-groups/inherited line, the Save/Discard bar always visible and labelled
``saved``/``unsaved``.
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
};
globalThis.Event = class Event {
  constructor(type, init = {}) { this.type = type; this.bubbles = Boolean(init.bubbles); }
};
globalThis.CustomEvent = class CustomEvent {
  constructor(type, init = {}) { this.type = type; this.detail = init.detail; }
};
globalThis.window = {
  addEventListener: () => {},
  dispatchEvent: () => true,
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
  else if (p.startsWith('/api/items')) {
    payload = { items: [ITEM_B, ITEM_A], total: 2 };
  } else if (p.startsWith('/api/navis')) {
    payload = { navis: [], counts: { active: 0, archived: 0 } };
  } else if (p.includes('/calc')) payload = { spans: [], revision: 'rev-0' };
  else {
    const handle = decodeURIComponent(p.split('/api/item/')[1] || '').split('/')[0];
    payload = handle === 'REQ-002' ? ITEM_B : ITEM_A;
  }
  return { ok: true, status: 200, statusText: 'OK', json: async () => payload };
};

const { renderItem } = await import(url('item.js'));
const { mountNavisPanel, homeNavisToggle } = await import(url('navis-panel.js'));
const drafts = await import(url('drafts.js'));

const tick = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const results = {};

// Mount the Navis panel on the body exactly as app.js does, then render the
// item and watch item.js re-parent the one toggle into the header.
mountNavisPanel(document.body, async () => ({ navis: [], counts: { active: 0, archived: 0 } }));
await tick(10);
const toggleBefore = find(document.body, 'navis-toggle');

const container = new FakeNode('div');
await renderItem(container, 'REQ-001');
await tick(30);

const header = find(container, 'item-header');
const head = find(container, 'item-header-row');
const meta = find(container, 'item-meta-line');
const heading = find(container, 'item-heading');
const toggle = find(container, 'navis-toggle');
results.header = {
  heading: heading ? heading.textContent : null,
  meta: meta ? meta.textContent : null,
  hasHeader: Boolean(header),
  toggleInHeader: Boolean(toggle) && Boolean(head) && toggle.parentNode === head,
  toggleWasMounted: Boolean(toggleBefore),
  toggleLeftBody: find(document.body, 'navis-toggle') === null,
  toggleLabel: toggle ? toggle.textContent : null,
};

// Inherited fields: title is set (a control); owner/status are inherited
// editable (folded); tags is inherited but read-only (stays in the grid).
const fields = find(container, 'fields');
const inheritedLine = find(container, 'inherited-line');
results.inherited = {
  gridCells: findAll(find(container, 'field-grid'), 'field-cell').map((c) => find(c, 'field-name').textContent),
  titleControl: Boolean(attrValue(fields, 'data-edit-key', 'field:title')),
  ownerControlBefore: Boolean(attrValue(fields, 'data-edit-key', 'field:owner')),
  tagsCell: Boolean(find(container, 'field-grid') && findAll(find(container, 'field-grid'), 'field-cell').some((c) => find(c, 'field-name').textContent === 'tags')),
  line: inheritedLine ? inheritedLine.textContent : null,
  hasOverride: Boolean(find(container, 'field-override')),
};

// "override" reveals the inputs, exactly the ones editing would use.
find(container, 'field-override').click();
await tick(5);
results.override = {
  lineGone: find(container, 'inherited-line') === null,
  ownerControl: Boolean(attrValue(container, 'data-edit-key', 'field:owner')),
  statusControl: Boolean(attrValue(container, 'data-edit-key', 'field:status')),
  ownerValue: attrValue(container, 'data-edit-key', 'field:owner').value,
  statusTag: attrValue(container, 'data-edit-key', 'field:status').tagName,
  focus: document.activeElement ? document.activeElement.getAttribute('data-edit-key') : null,
};

// The override stays open across a re-render even before a value is typed.
await renderItem(container, 'REQ-001');
await tick(30);
results.overrideRerender = {
  lineGone: find(container, 'inherited-line') === null,
  ownerControl: Boolean(attrValue(container, 'data-edit-key', 'field:owner')),
};

// Clean form: the bar exists but is hidden and Save is disabled.
let bar = find(container, 'savebar');
results.cleanBar = {
  exists: Boolean(bar),
  hidden: bar ? bar.hidden : null,
  saveDisabled: find(container, 'save').disabled,
  savePrimary: find(container, 'save').className.split(/\s+/).includes('primary'),
  discardPrimary: find(container, 'discard').className.split(/\s+/).includes('primary'),
  lastChild: container.children[container.children.length - 1] === bar,
};

// One field change: the bar appears and names the field.
const titleInput = attrValue(container, 'data-edit-key', 'field:title');
titleInput.value = 'Compact header works v2';
titleInput.fire('input');
bar = find(container, 'savebar');
results.fieldDirty = { hidden: bar.hidden, text: find(bar, 'edit-status').textContent };

// Add the body and one pending link: the line lists all three.
const area = find(container, 'body-edit');
area.value = 'edited body';
area.fire('input');
await tick(30);
const add = find(container, 'link-add');
if (add) add.click();
await tick(5);
results.allDirty = { text: find(find(container, 'savebar'), 'edit-status').textContent };

// Save: the same draft functions post the ops, then the bar disappears.
posts = [];
find(container, 'save').click();
await tick(60);
const afterSaveBar = find(container, 'savebar');
results.save = {
  posts: posts.map((p) => p.op).sort(),
  dirty: drafts.isDirty(drafts.getDraft('REQ-001')),
  barHidden: afterSaveBar.hidden,
};
drafts.clearDraft('REQ-001');

// Discard: a dirty draft is dropped and the bar hides.
await renderItem(container, 'REQ-001');
await tick(30);
const area2 = find(container, 'body-edit');
area2.value = 'discard me';
area2.fire('input');
const beforeDiscard = find(container, 'savebar').hidden;
find(container, 'discard').click();
await tick(60);
results.discard = {
  beforeHidden: beforeDiscard,
  dirty: drafts.isDirty(drafts.getDraft('REQ-001')),
  barHidden: find(container, 'savebar').hidden,
};
drafts.clearDraft('REQ-001');

// Switching: the design's default is that a draft is per item and survives a
// switch. Render A, edit it, switch to B, then back to A.
await renderItem(container, 'REQ-001');
await tick(30);
const area3 = find(container, 'body-edit');
area3.value = 'kept across the switch';
area3.fire('input');
await renderItem(container, 'REQ-002');
await tick(30);
const bHeading = find(container, 'item-heading');
const bIsClean = find(container, 'savebar').hidden;
const aDraftWhileOnB = drafts.getDraft('REQ-001').body;
await renderItem(container, 'REQ-001');
await tick(30);
results.switching = {
  bRendered: bHeading ? bHeading.textContent.includes('REQ-002') : false,
  bClean: bIsClean,
  aDraftKept: aDraftWhileOnB,
  backOnA: find(container, 'body-edit').value,
  barHiddenBack: find(container, 'savebar').hidden,
  textBack: find(find(container, 'savebar'), 'edit-status').textContent,
};
drafts.clearDraft('REQ-001');

// No item header: the create/empty views and a failed fetch home the toggle to
// the body, where style.css's fixed top-right rule applies again.
const fallback = {};
homeNavisToggle();
container.textContent = '';
fallback.toggleInBody = find(document.body, 'navis-toggle') !== null;
fallback.toggleLeftPane = find(container, 'navis-toggle') === null;
const bodyToggle = find(document.body, 'navis-toggle');
const panel = find(document.body, 'navis-panel');
bodyToggle.click();
await tick(5);
fallback.panelOpens = panel.hidden === false;
bodyToggle.click();
await tick(5);

// Failed fetch after a same-handle rebuild: the header is cleared, so the
// catch must home the toggle instead of dropping it.
await renderItem(container, 'REQ-001');
await tick(30);
const inHeaderBeforeFailure = find(container, 'navis-toggle') !== null;
failHandle = 'REQ-001';
await renderItem(container, 'REQ-001');
await tick(30);
failHandle = null;
fallback.inHeaderBeforeFailure = inHeaderBeforeFailure;
fallback.bannerShown = find(container, 'banner') !== null;
fallback.toggleInBodyAfterFailure = find(document.body, 'navis-toggle') !== null;
fallback.toggleLeftPaneAfterFailure = find(container, 'navis-toggle') === null;
results.navisFallback = fallback;

console.log(JSON.stringify(results));
"""


def _run_harness():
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
    return json.loads(proc.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_the_compact_header_folds_the_old_header_into_one_line():
    r = _run_harness()["header"]
    assert r["hasHeader"] is True
    assert r["heading"] == "REQ-001 — Compact header works"
    # every piece of information the old header carried, plus stage and check
    for piece in [
        "requirement", "power", "stage: open", "check: fail", "items/reqs.yaml:3",
    ]:
        assert piece in r["meta"], f"the metadata line is missing {piece!r}: {r['meta']!r}"
    # the Navis toggle is the one node, moved out of the body into the header
    assert r["toggleWasMounted"] is True
    assert r["toggleInHeader"] is True
    assert r["toggleLeftBody"] is True
    assert r["toggleLabel"] == "Navis (0)"


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_inherited_fields_collapse_and_override_reveals_the_same_controls():
    r = _run_harness()
    inherited = r["inherited"]
    # fields set on the item keep a control; inherited editable fields fold;
    # an inherited non-scalar keeps the read-only cell.
    assert inherited["gridCells"].count("title") == 1
    assert inherited["titleControl"] is True
    assert inherited["ownerControlBefore"] is False
    assert inherited["tagsCell"] is True
    assert inherited["line"] == "Inherited: owner J. Bin · status active — override", inherited["line"]
    assert inherited["hasOverride"] is True

    override = r["override"]
    assert override["lineGone"] is True
    assert override["ownerControl"] is True
    assert override["statusControl"] is True
    assert override["ownerValue"] == "J. Bin"
    assert override["statusTag"] == "SELECT"
    assert override["focus"] == "field:owner", (
        f"override did not focus the first revealed input: {override['focus']!r}"
    )

    after = r["overrideRerender"]
    assert after["lineGone"] is True, "a re-render folded the overridden fields again"
    assert after["ownerControl"] is True, "a re-render closed an open override before typing"


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_one_save_bar_lists_what_is_unsaved_and_stays_wired_to_the_draft():
    r = _run_harness()
    clean = r["cleanBar"]
    assert clean["exists"] is True
    assert clean["hidden"] is True
    assert clean["saveDisabled"] is True
    assert clean["savePrimary"] is True
    assert clean["discardPrimary"] is False
    assert clean["lastChild"] is True

    field = r["fieldDirty"]
    assert field["hidden"] is False
    assert field["text"] == "Unsaved: 1 field"

    every = r["allDirty"]
    assert every["text"] == "Unsaved: 1 field, body, 1 link change", every["text"]

    save = r["save"]
    assert save["posts"] == ["add_link", "set_body", "set_field"], save["posts"]
    assert save["dirty"] is False
    assert save["barHidden"] is True

    discard = r["discard"]
    assert discard["beforeHidden"] is False
    assert discard["dirty"] is False
    assert discard["barHidden"] is True


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_switching_items_keeps_the_other_items_draft_and_does_not_refuse():
    r = _run_harness()["switching"]
    assert r["bRendered"] is True  # the switch happened; nothing was blocked
    assert r["bClean"] is True  # the other item has no draft of its own
    assert r["aDraftKept"] == "kept across the switch"
    assert r["backOnA"] == "kept across the switch"
    assert r["barHiddenBack"] is False
    assert r["textBack"] == "Unsaved: body"


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_navis_stays_reachable_without_an_item_header():
    r = _run_harness()["navisFallback"]
    # the create form / empty selection path: home() then clear the pane
    assert r["toggleInBody"] is True
    assert r["toggleLeftPane"] is True
    assert r["panelOpens"] is True, "the homed toggle no longer opens the Navis panel"
    # a failed fetch of the item already on screen
    assert r["inHeaderBeforeFailure"] is True
    assert r["bannerShown"] is True
    assert r["toggleInBodyAfterFailure"] is True
    assert r["toggleLeftPaneAfterFailure"] is True


def test_app_homes_the_toggle_for_the_create_and_empty_routes():
    with open(os.path.join(STATIC, "app.js"), encoding="utf-8") as fh:
        app = fh.read()
    assert "homeNavisToggle" in app
    assert "from './navis-panel.js'" in app
    assert app.count("homeNavisToggle()") == 2, (
        "app.js must home the Navis toggle on both the create and empty-selection routes"
    )
    create_at = app.index("route.name === 'create'")
    empty_at = app.index("Select an item.")
    assert create_at < app.index("homeNavisToggle()") < empty_at
    assert app.index("homeNavisToggle()", app.index("homeNavisToggle()") + 1) < empty_at


def test_the_item_header_stylesheet_is_linked_after_style():
    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    style = html.index("/edit/static/style.css")
    sheet = html.index("/edit/static/itemheader.css")
    icons = html.index("/edit/static/icons.css")
    assert style < sheet < icons
