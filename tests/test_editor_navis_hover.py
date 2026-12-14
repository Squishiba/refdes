"""Hover cards on the editor Navis pane rows.

The Navis panel's rows are dense: key, item link, marker text and actions.
Hovering a `.navis-row` shows the same hover-card shell the body uses
(quarter-second delay, clamped inside the viewport), placed to the LEFT of the
panel so it never covers the rows, carrying the full untruncated Navi text and
the fetched item's title/body/status. Item previews are fetched lazily through
the injected api helper and cached per mount until `refdes:rebuilt`; a
stale fetch (another row hovered, or the panel closed) never paints.

The real served `navis-panel.js` + `hovercard.js` run under node with a fake
DOM; the hostile-input cases prove createElement/textContent only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

STATIC = os.environ.get(
    "REFDES_STATIC",
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "src",
        "refdes",
        "serve",
        "static",
    ),
)

NODE = shutil.which("node")
NODE_TIMEOUT_S = 120

HARNESS = r"""
const STATIC = __STATIC__;
const url = (name) => `file://${STATIC}/${name}`;
let caseN = 0;

class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this._parent = null;
    this._cls = '';
    this._text = '';
    this.style = {};
    this.dataset = {};
    this.attrs = {};
    this.listeners = {};
    this.value = '';
    this.disabled = false;
    this.hidden = false;
    this.offsetWidth = 0;
    this.offsetHeight = 0;
    this.rects = null;
  }
  set className(v) { this._cls = v == null ? '' : String(v); }
  get className() { return this._cls; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this.children.length
      ? this.children.map((c) => c.textContent).join('')
      : this._text;
  }
  get parentNode() { return this._parent; }
  get firstChild() { return this.children[0] || null; }
  appendChild(child) {
    if (child._parent) {
      const at = child._parent.children.indexOf(child);
      if (at >= 0) child._parent.children.splice(at, 1);
    }
    child._parent = this;
    this.children.push(child);
    return child;
  }
  insertBefore(child, ref) {
    if (child._parent) {
      const at = child._parent.children.indexOf(child);
      if (at >= 0) child._parent.children.splice(at, 1);
    }
    const at = ref ? this.children.indexOf(ref) : -1;
    child._parent = this;
    if (at < 0) this.children.push(child);
    else this.children.splice(at, 0, child);
    return child;
  }
  removeChild(child) {
    const at = this.children.indexOf(child);
    if (at >= 0) this.children.splice(at, 1);
    child._parent = null;
    return child;
  }
  remove() { if (this._parent) this._parent.removeChild(this); }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null;
  }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  dispatch(type, event = {}) {
    if (!event.type) event.type = type;
    if (!event.target) event.target = this;
    let node = this;
    while (node) {
      for (const fn of (node.listeners[type] || []).slice()) fn(event);
      if (type === 'mouseenter' || type === 'mouseleave') break;
      node = node._parent;
    }
    return event;
  }
  click() { this.dispatch('click', {}); }
  focus() { globalThis.document.activeElement = this; }
  getClientRects() { return this.rects || []; }
  getBoundingClientRect() {
    const r = (this.rects && this.rects[0]) || { top: 0, left: 0, right: 0, bottom: 0 };
    return {
      top: r.top, left: r.left, right: r.right, bottom: r.bottom,
      width: r.right - r.left, height: r.bottom - r.top,
    };
  }
}

class WindowStub {
  constructor() {
    this.innerWidth = 1400;
    this.innerHeight = 900;
    this.listeners = {};
  }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  dispatchEvent(event) {
    if (!event.target) event.target = this;
    for (const fn of (this.listeners[event.type] || []).slice()) fn(event);
    return true;
  }
}

function makeDocument() {
  return {
    createElement: (tag) => new FakeNode(tag),
    createTextNode: (text) => ({ nodeType: 3, textContent: String(text) }),
    querySelector: (sel) => (String(sel).includes('refdes-token') ? { content: 'tok' } : null),
    body: new FakeNode('body'),
    activeElement: null,
    addEventListener() {},
    removeEventListener() {},
  };
}

globalThis.CustomEvent = class {
  constructor(type, init) { this.type = type; this.detail = init && init.detail; }
};
globalThis.requestAnimationFrame = undefined; // deterministic: pump runs inline
globalThis.location = { hash: '#/items/OLD' };

function resetEnv() {
  globalThis.window = new WindowStub();
  globalThis.document = makeDocument();
  globalThis.location = { hash: '#/items/OLD' };
}

resetEnv();

const flush = async () => { for (let i = 0; i < 80; i += 1) await Promise.resolve(); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const clone = (value) => JSON.parse(JSON.stringify(value));
const R = (left, top, right, bottom) => ({ left, top, right, bottom });

function all(node, pred, out = []) {
  if (!node) return out;
  if (pred(node)) out.push(node);
  for (const child of node.children || []) all(child, pred, out);
  return out;
}
const byClass = (root, cls) => all(
  root, (n) => (n.className || '').split(/\s+/).includes(cls)
);
const find = (root, cls) => byClass(root, cls)[0] || null;
function rowByText(panel, text) {
  return all(panel, (n) => (n.className || '').split(/\s+/).includes('navis-row'))
    .find((li) => {
      const span = find(li, 'navis-text');
      return span && span.textContent === text;
    }) || null;
}
function cardOf() {
  return globalThis.document.body.children
    .find((n) => (n.className || '').split(/\s+/).includes('hovercard')) || null;
}

const { mountNavisPanel } = await import(url('navis-panel.js'));

function makeApi(payload, itemHandler) {
  const state = { calls: [], itemCalls: [], payload: clone(payload) };
  const apiFn = async (path, opts) => {
    state.calls.push(path);
    if (path === '/api/navis') return clone(state.payload);
    if (path === '/api/navis/archive'
      || path === '/api/navis/restore'
      || path === '/api/navis/mint') {
      return {};
    }
    if (path.startsWith('/api/item/')) {
      state.itemCalls.push(path);
      return itemHandler ? itemHandler(path, state.itemCalls.length) : {};
    }
    throw new Error(`unexpected api path: ${path}`);
  };
  return { apiFn, state };
}

async function mount(payload, itemHandler) {
  resetEnv();
  caseN += 1;
  const mod = await import(`${url('navis-panel.js')}?case=${caseN}`);
  const { apiFn, state } = makeApi(payload, itemHandler);
  const root = new FakeNode('div');
  mod.mountNavisPanel(root, apiFn);
  const toggle = find(root, 'navis-toggle');
  const panel = find(root, 'navis-panel');
  const card = cardOf();
  card.offsetWidth = 330;
  card.offsetHeight = 140;
  await flush();
  return { root, toggle, panel, card, state };
}

async function openPanel(ctx, payload) {
  ctx.toggle.click();
  await flush();
  if (payload) {
    // refresh-on-open re-renders from the api payload; keep state aligned
    ctx.state.payload = clone(payload);
  }
}

const results = {};

const NAVI_A = {
  key: 'aaaaaa11111', key6: 'aaaaaa',
  text: 'Check the bus voltage before power-on.',
  item: 'NOTE-001', href: 'note-001.html', file: 'items/note-a.md', line: 5,
  archived: false, changed: false, orphan: false,
};
const VIEW_A = {
  type: 'requirement', board: 'power-board', title: 'Bus voltage budget',
  body: 'The supply must stay between 4.5 V and 5.25 V.\nLine two.',
  stage: 'open', check: 'fail',
};
const payloadOf = (rows) => ({
  navis: rows,
  counts: {
    active: rows.filter((r) => !r.archived).length,
    archived: rows.filter((r) => r.archived).length,
  },
});

// -- A: hovering a row opens the card after 250 ms with the full preview
await (async () => {
  const ctx = await mount(payloadOf([NAVI_A]), async () => VIEW_A);
  await openPanel(ctx);
  const row = rowByText(ctx.panel, NAVI_A.text);
  row.rects = [R(900, 100, 1180, 150)];
  ctx.panel.rects = [R(700, 80, 1180, 500)];
  ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 120 });
  results.basicBefore = ctx.card.hidden;
  await sleep(150);
  results.basicBeforeQuarter = ctx.card.hidden;
  await sleep(170);
  await flush();
  const card = ctx.card;
  results.basic = {
    shown: !card.hidden,
    text: card.textContent,
    id: byClass(card, 'hovercard-id').map((n) => n.textContent),
    chips: byClass(card, 'hovercard-chip').map((n) => n.textContent),
    title: (find(card, 'hovercard-title') || {}).textContent || '',
    body: (find(card, 'hovercard-body') || {}).textContent || '',
    meta: (find(card, 'hovercard-meta') || {}).textContent || '',
    dots: byClass(card, 'hovercard-dot').map((n) => n.className),
    file: (find(card, 'hovercard-file') || {}).textContent || '',
    openHref: (find(card, 'hovercard-open') || {}).href || null,
    left: card.style.left,
    top: card.style.top,
    itemCalls: ctx.state.itemCalls.slice(),
  };
})();

// -- B: item previews are cached per mount; refdes:rebuilt invalidates
await (async () => {
  let viewN = 1;
  const ctx = await mount(payloadOf([NAVI_A]), async () => ({
    type: 'requirement', board: 'power-board', title: `Title ${viewN}`,
    body: `body text ${viewN}`, stage: 'open', check: viewN === 1 ? 'none' : 'fail',
  }));
  await openPanel(ctx);
  const hover = async () => {
    const row = rowByText(ctx.panel, NAVI_A.text);
    row.rects = [R(900, 100, 1180, 150)];
    ctx.panel.rects = [R(700, 80, 1180, 500)];
    ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 120 });
    await sleep(300);
    await flush();
  };
  await hover();
  results.cacheFirst = {
    body: (find(ctx.card, 'hovercard-body') || {}).textContent || '',
    dots: byClass(ctx.card, 'hovercard-dot').map((n) => n.className),
    calls: ctx.state.itemCalls.slice(),
  };
  ctx.panel.dispatch('mouseleave');
  await sleep(260);
  await hover();
  results.cacheSecond = {
    body: (find(ctx.card, 'hovercard-body') || {}).textContent || '',
    calls: ctx.state.itemCalls.slice(),
  };
  viewN = 2;
  globalThis.window.dispatchEvent(new CustomEvent('refdes:rebuilt', { detail: {} }));
  await flush();
  await hover();
  results.cacheAfterRebuild = {
    body: (find(ctx.card, 'hovercard-body') || {}).textContent || '',
    dots: byClass(ctx.card, 'hovercard-dot').map((n) => n.className),
    calls: ctx.state.itemCalls.slice(),
  };
})();

// -- C: a stale fetch cannot overwrite row B's card or reopen a closed panel
await (async () => {
  const rowB = {
    key: 'bbbbbb22222', key6: 'bbbbbb', text: 'Beta marker',
    item: 'NOTE-002', href: 'note-002.html', file: 'items/note-b.md', line: 9,
    archived: false, changed: false, orphan: false,
  };
  let resolveA;
  const pendingA = new Promise((r) => { resolveA = r; });
  const ctx = await mount(payloadOf([NAVI_A, rowB]), async (path, n) => {
    if (path.endsWith('NOTE-001')) return pendingA;
    return {
      type: 'requirement', board: 'board-b', title: 'Beta title',
      body: 'Beta body', stage: 'addressed', check: 'pass',
    };
  });
  await openPanel(ctx);
  const rowA = rowByText(ctx.panel, NAVI_A.text);
  const rowBNode = rowByText(ctx.panel, rowB.text);
  rowA.rects = [R(900, 100, 1180, 150)];
  rowBNode.rects = [R(900, 180, 1180, 230)];
  ctx.panel.rects = [R(700, 80, 1180, 500)];
  ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 120 });
  await sleep(300);
  await flush();
  results.staleLoading = {
    shown: !ctx.card.hidden,
    loading: !!find(ctx.card, 'hovercard-loading'),
  };
  ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 200 });
  await sleep(300);
  await flush();
  results.staleOnB = ctx.card.textContent;
  resolveA({
    type: 'requirement', board: 'board-a', title: 'Alpha title',
    body: 'Alpha body', stage: 'open', check: 'fail',
  });
  await flush();
  results.staleAfterA = {
    text: ctx.card.textContent,
    shown: !ctx.card.hidden,
  };

  // close the panel while another pending fetch is in flight
  let resolveClosed;
  const pendingClosed = new Promise((r) => { resolveClosed = r; });
  const ctx2 = await mount(payloadOf([NAVI_A]), async () => pendingClosed);
  await openPanel(ctx2);
  const row2 = rowByText(ctx2.panel, NAVI_A.text);
  row2.rects = [R(900, 100, 1180, 150)];
  ctx2.panel.rects = [R(700, 80, 1180, 500)];
  ctx2.panel.dispatch('mousemove', { clientX: 1000, clientY: 120 });
  await sleep(300);
  await flush();
  results.closedLoadingShown = !ctx2.card.hidden;
  ctx2.toggle.click(); // close
  await flush();
  results.closedImmediate = {
    cardHidden: ctx2.card.hidden,
    panelHidden: ctx2.panel.hidden,
  };
  resolveClosed({
    type: 'requirement', board: 'power-board', title: 'Should not appear',
    body: 'Stale body', stage: 'open', check: 'fail',
  });
  await flush();
  results.closedAfterResolve = {
    cardHidden: ctx2.card.hidden,
    text: ctx2.card.textContent,
  };
})();

// -- D: itemless and orphan rows, archived/changed chips, fetch failure
await (async () => {
  const itemless = {
    key: 'bbbbbb22222', key6: 'bbbbbb', text: 'Itemless reminder.',
    item: null, href: null, file: 'items/note-x.md', line: 7,
    archived: false, changed: false, orphan: false,
  };
  const orphan = {
    key: 'dddddd44444', key6: 'dddddd', text: 'Archived orphan note',
    item: 'NOTE-002', href: 'note-002.html', file: 'items/note-b.md', line: 0,
    archived: true, changed: true, orphan: true,
  };
  let fail = true;
  const ctx = await mount(payloadOf([itemless, orphan]), async () => {
    if (fail) throw new Error('item gone');
    return {
      type: 'requirement', board: 'board-b', title: 'Recovered title',
      body: 'Recovered body', stage: 'addressed', check: 'pass',
    };
  });
  await openPanel(ctx);
  const il = rowByText(ctx.panel, itemless.text);
  il.rects = [R(900, 100, 1180, 150)];
  ctx.panel.rects = [R(700, 80, 1180, 500)];
  ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 120 });
  await sleep(300);
  await flush();
  results.itemless = {
    id: byClass(ctx.card, 'hovercard-id').map((n) => n.textContent),
    text: ctx.card.textContent,
    open: byClass(ctx.card, 'hovercard-open').length,
    file: (find(ctx.card, 'hovercard-file') || {}).textContent || '',
    itemCalls: ctx.state.itemCalls.slice(),
  };
  ctx.panel.dispatch('mouseleave');
  await sleep(260);
  const or = rowByText(ctx.panel, orphan.text);
  or.rects = [R(900, 300, 1180, 350)];
  ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 320 });
  await sleep(300);
  await flush();
  results.orphan = {
    shown: !ctx.card.hidden,
    text: ctx.card.textContent,
    chips: byClass(ctx.card, 'hovercard-chip').map((n) => n.textContent),
    navi: (find(ctx.card, 'hovercard-navi-text') || {}).textContent || '',
    note: (find(ctx.card, 'hovercard-note') || {}).textContent || '',
    file: (find(ctx.card, 'hovercard-file') || {}).textContent || '',
    openHref: (find(ctx.card, 'hovercard-open') || {}).href || null,
    itemCalls: ctx.state.itemCalls.slice(),
  };
  // a failed fetch is not cached forever: the next hover retries and succeeds
  ctx.panel.dispatch('mouseleave');
  await sleep(260);
  fail = false;
  const or2 = rowByText(ctx.panel, orphan.text);
  or2.rects = [R(900, 300, 1180, 350)];
  ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 320 });
  await sleep(300);
  await flush();
  results.orphanRetry = {
    shown: !ctx.card.hidden,
    title: (find(ctx.card, 'hovercard-title') || {}).textContent || '',
    body: (find(ctx.card, 'hovercard-body') || {}).textContent || '',
    note: (find(ctx.card, 'hovercard-note') || {}).textContent || '',
    itemCalls: ctx.state.itemCalls.slice(),
  };
})();

// -- E: hostile HTML in Navi text and item body stays literal text
await (async () => {
  const hostileNavi = 'Dirty <img src=x onerror="evil()"> & "quoted" text';
  const hostileBody = '<script>alert(1)</script> & <b>bold?</b>';
  const row = Object.assign({}, NAVI_A, { text: hostileNavi });
  const ctx = await mount(payloadOf([row]), async () => ({
    type: 'requirement', board: 'power-board', title: 'Title <b>x</b>',
    body: hostileBody, stage: 'open', check: 'fail',
  }));
  await openPanel(ctx);
  const r = rowByText(ctx.panel, hostileNavi);
  r.rects = [R(900, 100, 1180, 150)];
  ctx.panel.rects = [R(700, 80, 1180, 500)];
  ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 120 });
  await sleep(300);
  await flush();
  results.hostile = {
    shown: !ctx.card.hidden,
    navi: (find(ctx.card, 'hovercard-navi-text') || {}).textContent || '',
    body: (find(ctx.card, 'hovercard-body') || {}).textContent || '',
    title: (find(ctx.card, 'hovercard-title') || {}).textContent || '',
    badNodes: all(ctx.card, (n) => ['SCRIPT', 'IMG', 'B'].includes(n.tagName)).length,
  };
})();

// -- F: close rules, Escape, archive action, and action hover
await (async () => {
  const ctx = await mount(payloadOf([NAVI_A]), async () => VIEW_A);
  await openPanel(ctx);
  const place = () => {
    const row = rowByText(ctx.panel, NAVI_A.text);
    row.rects = [R(900, 100, 1180, 150)];
    ctx.panel.rects = [R(700, 80, 1180, 500)];
    return row;
  };
  let row = place();
  ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 120 });
  await sleep(300);
  await flush();
  results.actionHoverBefore = !ctx.card.hidden;
  const archive = find(row, 'navis-archive');
  archive.rects = [R(1100, 110, 1170, 140)];
  archive.dispatch('mousemove', { clientX: 1120, clientY: 125 });
  await sleep(300);
  results.actionHoverCardHidden = ctx.card.hidden;

  // act() hides immediately and the panel stays open
  row = place();
  ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 120 });
  await sleep(300);
  await flush();
  results.actBefore = !ctx.card.hidden;
  const archive2 = find(row, 'navis-archive');
  archive2.click();
  results.actHiddenImmediately = ctx.card.hidden;
  results.actPanelStaysOpen = !ctx.panel.hidden;
  await flush();

  // Escape closes the panel and hides the card
  row = place();
  ctx.panel.dispatch('mousemove', { clientX: 1000, clientY: 120 });
  await sleep(300);
  await flush();
  results.escapeBefore = !ctx.card.hidden;
  globalThis.window.dispatchEvent({ type: 'keydown', key: 'Escape' });
  results.escapeAfter = {
    cardHidden: ctx.card.hidden,
    panelHidden: ctx.panel.hidden,
  };
})();

// -- G: placement:'left' itself, event forwarding, refresh clamp, narrow fallback
await (async () => {
  resetEnv();
  const { createHoverCard } = await import(`${url('hovercard.js')}?unit=${caseN++}`);
  const area = new FakeNode('div');
  const anchor = new FakeNode('li');
  anchor.className = 'navis-row';
  anchor.rects = [R(900, 200, 1150, 260)];
  const panel = new FakeNode('div');
  panel.className = 'navis-panel';
  panel.rects = [R(700, 100, 1180, 500)];
  const seen = [];
  const card = createHoverCard({
    area,
    placement: 'left',
    anchorPanel: panel,
    anchorAt: (x, y, event) => {
      seen.push(event && event.target && event.target.tagName);
      return anchor;
    },
    render: (node) => { node.textContent = 'preview'; return true; },
    showDelay: 5,
    hideDelay: 5,
  });
  card.node.offsetWidth = 330;
  card.node.offsetHeight = 100;
  area.dispatch('mousemove', { clientX: 1000, clientY: 210 });
  await sleep(30);
  results.leftPlacement = {
    shown: !card.node.hidden,
    left: card.node.style.left,
    top: card.node.style.top,
    seen,
  };
  card.node.offsetHeight = 700;
  card.refresh();
  results.leftRefreshClamp = {
    left: card.node.style.left,
    top: card.node.style.top,
  };
  card.node.offsetHeight = 100;
  globalThis.window.innerWidth = 350;
  panel.rects = [R(12, 100, 338, 500)];
  card.reposition();
  results.leftNarrowFallback = {
    left: card.node.style.left,
    top: card.node.style.top,
  };
  card.destroy();
})();

console.log(JSON.stringify(results));
"""


def run_harness(tmp_path):
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    harness = tmp_path / "harness.mjs"
    harness.write_text(script, encoding="utf-8")
    proc = subprocess.run(
        [NODE, str(harness)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    out = proc.stdout.strip()
    assert proc.returncode == 0, f"node harness failed:\n{proc.stderr}"
    assert out, f"node harness produced no output:\n{proc.stderr}"
    return json.loads(out.splitlines()[-1])


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_navis_rows_are_hoverable(tmp_path):
    r = run_harness(tmp_path)

    assert r["basicBefore"] is True, "no card before the 250 ms delay"
    assert r["basicBeforeQuarter"] is True, "the card is still down at ~150 ms"
    basic = r["basic"]
    assert basic["shown"] is True, "hovering a Navis row opens its card"
    assert basic["id"] == ["NOTE-001"], basic["id"]
    assert basic["chips"] == ["requirement", "power-board"], basic["chips"]
    assert basic["title"] == "Bus voltage budget", basic["title"]
    assert basic["body"] == "The supply must stay between 4.5 V and 5.25 V.\nLine two.", basic["body"]
    assert "stage: open" in basic["meta"] and "check: fail" in basic["meta"], basic["meta"]
    assert any(c.split()[-1] == "bad" for c in basic["dots"]), basic["dots"]
    assert basic["file"] == "items/note-a.md:5", basic["file"]
    assert basic["openHref"] == "#/items/NOTE-001", basic["openHref"]
    assert "Check the bus voltage before power-on." in basic["text"], basic["text"]
    assert basic["itemCalls"] == ["/api/item/NOTE-001"], basic["itemCalls"]
    assert basic["left"] == "362px", "placement left of the panel: " + repr(basic["left"])
    assert basic["top"] == "100px", basic["top"]

    first = r["cacheFirst"]
    assert first["body"] == "body text 1", first
    assert first["calls"] == ["/api/item/NOTE-001"], first["calls"]
    assert any(c.split()[-1] == "warn" for c in first["dots"]), (
        "an open item with no failing check paints the amber dot: " + repr(first["dots"])
    )
    second = r["cacheSecond"]
    assert second["body"] == "body text 1", "a cached preview is reused: " + repr(second)
    assert second["calls"] == ["/api/item/NOTE-001"], (
        "second hover on the same item does not fetch again: " + repr(second["calls"])
    )
    rebuilt = r["cacheAfterRebuild"]
    assert rebuilt["body"] == "body text 2", "refdes:rebuilt invalidates the cache: " + repr(rebuilt)
    assert rebuilt["calls"] == ["/api/item/NOTE-001", "/api/item/NOTE-001"], rebuilt["calls"]
    assert any(c.split()[-1] == "bad" for c in rebuilt["dots"]), rebuilt["dots"]

    assert r["staleLoading"] == {"shown": True, "loading": True}, r["staleLoading"]
    assert "Beta title" in r["staleOnB"] and "Beta body" in r["staleOnB"], r["staleOnB"]
    after_a = r["staleAfterA"]
    assert "Beta title" in after_a["text"] and "Alpha title" not in after_a["text"], (
        "stale row A's late fetch must not overwrite row B's card: " + repr(after_a)
    )
    assert after_a["shown"] is True
    assert r["closedLoadingShown"] is True
    assert r["closedImmediate"] == {"cardHidden": True, "panelHidden": True}, r["closedImmediate"]
    assert r["closedAfterResolve"] == {"cardHidden": True, "text": ""}, (
        "a late fetch must not resurrect a closed panel's card: " + repr(r["closedAfterResolve"])
    )

    itemless = r["itemless"]
    assert itemless["id"] == ["bbbbbb"], itemless["id"]
    assert "Itemless reminder." in itemless["text"], itemless["text"]
    assert itemless["open"] == 0, "an itemless row has no Open link"
    assert itemless["file"] == "items/note-x.md:7", itemless["file"]
    assert itemless["itemCalls"] == [], "an itemless row never fetches an item"
    orphan = r["orphan"]
    assert orphan["shown"] is True
    assert orphan["chips"] == ["archived", "orphan"], orphan["chips"]
    assert "Archived orphan note" in orphan["navi"], orphan["navi"]
    assert "marker text has changed since archived" in orphan["navi"], orphan["navi"]
    assert orphan["note"] == "Could not load item text.", orphan["note"]
    assert orphan["file"] == "items/note-b.md:0", orphan["file"]
    assert orphan["openHref"] == "#/items/NOTE-002", orphan["openHref"]
    assert orphan["itemCalls"] == ["/api/item/NOTE-002"], orphan["itemCalls"]
    retry = r["orphanRetry"]
    assert retry["shown"] is True, "a failed fetch retries on the next hover"
    assert retry["title"] == "Recovered title", retry
    assert retry["body"] == "Recovered body", retry
    assert retry["note"] == "", retry
    assert retry["itemCalls"] == ["/api/item/NOTE-002", "/api/item/NOTE-002"], retry

    hostile = r["hostile"]
    assert hostile["shown"] is True
    assert hostile["navi"] == 'Dirty <img src=x onerror="evil()"> & "quoted" text', hostile["navi"]
    assert hostile["body"] == '<script>alert(1)</script> & <b>bold?</b>', hostile["body"]
    assert hostile["title"] == "Title <b>x</b>", hostile["title"]
    assert hostile["badNodes"] == 0, "hostile markup must stay literal text, not elements"

    assert r["actionHoverBefore"] is True
    assert r["actionHoverCardHidden"] is True, "hovering Archive does not open/keep a card"
    assert r["actBefore"] is True
    assert r["actHiddenImmediately"] is True, "act() hides the card at once"
    assert r["actPanelStaysOpen"] is True
    assert r["escapeBefore"] is True
    assert r["escapeAfter"] == {"cardHidden": True, "panelHidden": True}, r["escapeAfter"]

    left = r["leftPlacement"]
    assert left == {
        "shown": True, "left": "362px", "top": "200px", "seen": ["DIV"],
    }, "left placement beside the panel and event forwarding: " + repr(left)
    assert r["leftRefreshClamp"] == {"left": "362px", "top": "192px"}, (
        "refresh() re-clamps once async content grows the card: " + repr(r["leftRefreshClamp"])
    )
    assert r["leftNarrowFallback"] == {"left": "12px", "top": "266px"}, (
        "on a narrow viewport left placement falls back below the anchor: "
        + repr(r["leftNarrowFallback"])
    )


def test_navis_hover_static_assets():
    with open(os.path.join(STATIC, "navis-panel.js"), encoding="utf-8") as fh:
        panel = fh.read()
    assert "from './hovercard.js'" in panel
    assert "placement: 'left'" in panel
    for sink in ("innerHTML", "insertAdjacentHTML", "outerHTML", "document.write", "eval("):
        assert sink not in panel
    with open(os.path.join(STATIC, "hovercard.css"), encoding="utf-8") as fh:
        css = fh.read()
    assert ".navis-row:hover" in css
    assert ".hovercard-navi-text" in css
    assert ".hovercard-body" in css
