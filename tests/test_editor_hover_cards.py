"""Body hover cards (design D12, slice W8a: references and web links).

The copy sits under a see-through textarea and gets no pointer events, so the
wiring hit-tests the textarea pointer against the token spans' client rects.
This harness runs the real `highlight.js` and `hovercard.js` under node with a
stubbed DOM and pins the behaviours D12 and the slice brief name:

- a reference card after 250 ms carries id, type, board, title, a status dot,
  stage/check, an Open link and the Ctrl/Cmd hint, all from the rows the id
  request already fetched (no request per hover);
- an unknown id says so only when the id set actually loaded complete;
  unloaded or truncated, it shows no unknown card (and no card at all);
- a link card shows the address; only http, https and mailto are openable;
- Ctrl/Cmd+click opens a reference as a hash link (plain click does not) and a
  link only when openable, in a new tab with noopener;
- a wrapped span hit-tests on every one of its rects;
- the card closes on scroll, Escape, typing, and leaving both span and card,
  and dies with the item view (the destroyLiveCalc path via detach());
- a plain drag across a reference never navigates and is never prevented.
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

// ---------- the smallest DOM the modules touch
class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.parentNode = null;
    this.className = '';
    this._text = '';
    this.style = {};
    this.dataset = {};
    this.attrs = {};
    this.listeners = {};
    this.value = '';
    this.hidden = false;
    this.clientWidth = 400;
    this.offsetWidth = 0;
    this.offsetHeight = 0;
    this.scrollTop = 0;
    this.scrollLeft = 0;
    this.rects = null;
    this.selectionStart = 0;
    this.selectionEnd = 0;
  }
  setSelectionRange(start, end) { this.selectionStart = start; this.selectionEnd = end; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this.children.length ? this.children.map((c) => c.textContent).join('') : this._text;
  }
  get firstChild() { return this.children[0] || null; }
  appendChild(child) {
    if (child.parentNode) {
      const at = child.parentNode.children.indexOf(child);
      if (at >= 0) child.parentNode.children.splice(at, 1);
    }
    child.parentNode = this;
    this.children.push(child);
    return child;
  }
  insertBefore(child, ref) {
    if (child.parentNode) {
      const at = child.parentNode.children.indexOf(child);
      if (at >= 0) child.parentNode.children.splice(at, 1);
    }
    const at = ref ? this.children.indexOf(ref) : -1;
    child.parentNode = this;
    if (at < 0) this.children.push(child);
    else this.children.splice(at, 0, child);
    return child;
  }
  removeChild(child) {
    const at = this.children.indexOf(child);
    if (at >= 0) this.children.splice(at, 1);
    child.parentNode = null;
    return child;
  }
  remove() { if (this.parentNode) this.parentNode.removeChild(this); }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  dispatch(type, event = {}) {
    event.type = type;
    event.target = this;
    for (const fn of (this.listeners[type] || []).slice()) fn(event);
    return event;
  }
  getClientRects() { return this.rects || []; }
  getBoundingClientRect() {
    const r = (this.rects && this.rects[0]) || { top: 0, left: 0, right: 0, bottom: 0 };
    return { top: r.top, left: r.left, right: r.right, bottom: r.bottom, width: r.right - r.left, height: r.bottom - r.top };
  }
  focus() {}
}

function makeWindow() {
  const listeners = {};
  return {
    innerWidth: 1400,
    innerHeight: 900,
    open() { return null; },
    addEventListener(type, fn) { (listeners[type] ||= []).push(fn); },
    removeEventListener(type, fn) { listeners[type] = (listeners[type] || []).filter((f) => f !== fn); },
    dispatchEvent(event) { for (const fn of (listeners[event.type] || []).slice()) fn(event); return true; },
  };
}

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createElementNS: (ns, tag) => new FakeNode(tag),
  createTextNode: (text) => ({ nodeType: 3, textContent: String(text) }),
  querySelector: (sel) => (String(sel).includes('refdes-token') ? { content: 'tok' } : null),
  body: new FakeNode('body'),
  addEventListener() {},
  removeEventListener() {},
  execCommand: () => false,
};
globalThis.getComputedStyle = () => ({
  fontFamily: 'monospace', fontSize: '12px', fontWeight: '400', fontStyle: 'normal',
  lineHeight: '18px', letterSpacing: 'normal', tabSize: '4',
  paddingTop: '8px', paddingRight: '8px', paddingBottom: '8px', paddingLeft: '8px',
  borderTopWidth: '0px', borderRightWidth: '0px', borderBottomWidth: '0px', borderLeftWidth: '0px',
});
globalThis.MutationObserver = class { observe() {} disconnect() {} };
globalThis.ResizeObserver = class { observe() {} disconnect() {} };
globalThis.CustomEvent = class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } };
globalThis.requestAnimationFrame = undefined; // deterministic: the pump runs inline
globalThis.location = { hash: '#/items/OLD' };

let itemsQueue = [];
let calcQueue = [];
let itemCalls = 0;
const ok = (payload) => Promise.resolve({
  ok: true, status: 200, statusText: 'OK', json: async () => payload,
});
globalThis.fetch = async (path) => {
  if (String(path).includes('/calc')) {
    return ok(calcQueue.length ? calcQueue.shift() : { revision: 'r1', spans: [] });
  }
  if (String(path).includes('/api/items')) {
    itemCalls += 1;
    if (!itemsQueue.length) return ok({});
    return ok(itemsQueue.shift());
  }
  return ok({});
};
const flush = async () => { for (let i = 0; i < 80; i += 1) await Promise.resolve(); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function fresh() {
  const win = makeWindow();
  globalThis.window = win;
  globalThis.document.body = new FakeNode('body');
  globalThis.location = { hash: '#/items/OLD' };
  caseN += 1;
  const mod = await import(`${url('highlight.js')}?case=${caseN}`);
  return { mod, win };
}

function areaWith(value) {
  const area = new FakeNode('textarea');
  area.value = value;
  return area;
}
const innerOf = (area) => area._refdesLayer._refdesInner;
function all(node, pred, out = []) {
  if (!node) return out;
  if (pred(node)) out.push(node);
  for (const child of node.children || []) all(child, pred, out);
  return out;
}
const byClass = (root, cls) => all(root, (n) => (n.className || '').split(/\s+/).includes(cls));
function spanFor(root, kind) {
  return all(root, (n) => n.dataset && (kind === 'url' ? n.dataset.url !== undefined : n.dataset.ref !== undefined))[0] || null;
}
function cardOf() {
  return globalThis.document.body.children.find((n) => (n.className || '').split(/\s+/).includes('hovercard')) || null;
}
const calcBands = (area) => byClass(innerOf(area), 'hl-calc');
const calcRows = (lc) => byClass(lc.node, 'live-calc-row');
const bandById = (area, id) => calcBands(area).find((n) => n.dataset.calcId === id) || null;
const rowById = (lc, id) => calcRows(lc).find((n) => n.dataset.calcId === id) || null;
const hotBands = (area) => byClass(innerOf(area), 'hl-calc-hot');
const hotRows = (lc) => byClass(lc.node, 'live-calc-hot');
const hasHotRow = (lc, id) => hotRows(lc).some((n) => n.dataset.calcId === id);
const hasHotBand = (area, id) => hotBands(area).some((n) => n.dataset.calcId === id);
// Mount the W8a layer and a real live-calc controller on the same textarea.
// `fresh()` resets window/document and imports this case's highlight module;
// attach() flushes, so the caller queues `calcQueue` before calling this.
async function setupCalc(value, extra) {
  const { mod, win } = await fresh();
  const lcMod = await import(url('live-calc.js'));
  const area = areaWith(value);
  mod.mountHighlight(area);
  const lc = lcMod.createLiveCalc('H-STUB', Object.assign({
    getRevision: () => 'r1', isSaving: () => false, getFields: () => ({}),
  }, extra || {}));
  lc.attach(area);
  await flush();
  return { area, lc, win };
}
// A span row in the /calc response shape (build._preview_inline_span).
function calcSpan(text, content, extra) {
  const start = text.indexOf(content);
  const span = { line: 0, start, end: start + content.length, name: '', status: 'ok', computed: '', message: '' };
  return Object.assign(span, extra || {});
}
const at = (r) => ({ x: (r.left + r.right) / 2, y: (r.top + r.bottom) / 2 });
function move(area, x, y) { area.dispatch('mousemove', { clientX: x, clientY: y }); }
function press(area, x, y, mods) {
  return area.dispatch('mousedown', Object.assign({
    clientX: x, clientY: y, defaultPrevented: false,
    preventDefault() { this.defaultPrevented = true; },
  }, mods || {}));
}
const R = (left, top, right, bottom) => ({ left, top, right, bottom });
const ROW = {
  id: 'REQ-1', handle: 'h-req', key: 'k-req', type: 'requirement',
  board: 'power-board', title: 'The full title', stage: 'open', check: 'fail',
};

const results = {};

// -- a reference card after 250 ms, from the fetched rows, with no new request
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [ROW], total: 1 }];
  const area = areaWith('see [[REQ-1]] here');
  mod.mountHighlight(area);
  await flush();
  const ref = spanFor(innerOf(area), 'ref');
  ref.rects = [R(100, 50, 160, 68)];
  const callsBefore = itemCalls;
  move(area, 120, 60);
  results.beforeDelay = cardOf().hidden;
  await sleep(150);
  results.beforeQuarter = cardOf().hidden; // still down before 250 ms
  await sleep(170);                        // ~320 ms total
  results.afterQuarter = !cardOf().hidden;
  const card = cardOf();
  results.refCard = {
    shown: !card.hidden,
    text: card.textContent,
    dot: byClass(card, 'hovercard-dot').map((n) => n.className),
    hrefs: byClass(card, 'hovercard-open').map((n) => n.href),
    kbds: all(card, (n) => n.tagName === 'KBD').map((n) => n.textContent),
    fetchedOnHover: itemCalls - callsBefore,
    inBody: globalThis.document.body.children.includes(card),
  };
})();

// -- an open item with no failing check paints the amber (warn) dot
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{
    items: [{ id: 'OPEN-1', handle: 'h-open', type: 'requirement', title: 'Open item', stage: 'open', check: 'none' }],
    total: 1,
  }];
  const area = areaWith('[[OPEN-1]]');
  mod.mountHighlight(area);
  await flush();
  const sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 80, 28)];
  move(area, 20, 20);
  await sleep(300);
  results.warnDot = byClass(cardOf(), 'hovercard-dot').map((n) => n.className);
})();

// -- unknown ids: a full answer says "no item"; unloaded or truncated stays
//    silent, and a namespace is never an item
await (async () => {
  let { mod } = await fresh();
  itemsQueue = [{ items: [ROW], total: 1 }];
  let area = areaWith('[[NOPE-9]]');
  mod.mountHighlight(area);
  await flush();
  let sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 70, 28)];
  move(area, 20, 20);
  await sleep(300);
  results.unknownLoaded = { shown: !cardOf().hidden, text: cardOf().textContent };

  ({ mod } = await fresh());
  itemsQueue = [{}]; // malformed/empty: the set never loads
  area = areaWith('[[NOPE-9]]');
  mod.mountHighlight(area);
  await flush();
  sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 70, 28)];
  move(area, 20, 20);
  await sleep(300);
  results.unknownUnloaded = { shown: cardOf() ? !cardOf().hidden : false };

  ({ mod } = await fresh());
  itemsQueue = [{ items: [ROW], total: 2 }]; // truncated
  area = areaWith('[[NOPE-9]]');
  mod.mountHighlight(area);
  await flush();
  sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 70, 28)];
  move(area, 20, 20);
  await sleep(300);
  results.unknownTruncated = { shown: cardOf() ? !cardOf().hidden : false };

  ({ mod } = await fresh());
  itemsQueue = [{ items: [ROW], total: 1 }];
  area = areaWith('[[fig:curve]]');
  mod.mountHighlight(area);
  await flush();
  sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 70, 28)];
  move(area, 20, 20);
  await sleep(300);
  results.namespace = { shown: cardOf() ? !cardOf().hidden : false };
})();

// -- a composite reference resolves through its display half
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [{ id: 'DISP-9', handle: 'h-disp', title: 'Composite target' }], total: 1 }];
  const area = areaWith('[[DISP-9@k9]]');
  mod.mountHighlight(area);
  await flush();
  const sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 90, 28)];
  move(area, 20, 20);
  await sleep(300);
  results.compositeCard = cardOf().textContent;
})();

// -- link cards: address shown, only http/https/mailto openable
await (async () => {
  const { mod, win } = await fresh();
  const calls = [];
  win.open = (u, target, features) => { calls.push([u, target, features]); return null; };
  itemsQueue = [{ items: [], total: 0 }];
  const area = areaWith('[web](https://example.test/x) [mail](mailto:a@b.test) [js](javascript:alert) [ftp](ftp://host/x)');
  mod.mountHighlight(area);
  await flush();
  const spans = all(innerOf(area), (n) => n.dataset && n.dataset.url !== undefined);
  const seen = [];
  let y = 10;
  for (const sp of spans) {
    sp.rects = [R(10, y, 180, y + 16)];
    move(area, 20, y + 8);
    await sleep(300);
    seen.push({
      url: sp.dataset.url,
      text: cardOf().textContent,
      hint: byClass(cardOf(), 'hovercard-hint').length > 0,
    });
    y += 30;
  }
  results.links = seen;
  // Ctrl+click each span: waits are not needed; the hit test is synchronous.
  const afterHover = calls.length;
  const events = [];
  for (const sp of spans) {
    const r = sp.rects[0];
    events.push(press(area, (r.left + r.right) / 2, (r.top + r.bottom) / 2, { ctrlKey: true }));
  }
  results.linkOpens = {
    calls,
    afterHover,
    prevented: events.map((e) => e.defaultPrevented),
    hiddenAfter: cardOf() ? cardOf().hidden : 'no-card',
  };
})();

// -- Ctrl/Cmd+click a reference opens it; a plain click never does
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [ROW], total: 1 }];
  const area = areaWith('[[REQ-1]]');
  mod.mountHighlight(area);
  await flush();
  const sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 80, 28)];
  const plain = press(area, 20, 20, {});
  results.plainClick = { hash: globalThis.location.hash, prevented: plain.defaultPrevented };
  const ctrl = press(area, 20, 20, { ctrlKey: true });
  results.ctrlClick = { hash: globalThis.location.hash, prevented: ctrl.defaultPrevented };
  globalThis.location.hash = '#/items/OLD';
  const meta = press(area, 20, 20, { metaKey: true });
  results.metaClick = { hash: globalThis.location.hash, prevented: meta.defaultPrevented };
})();

// -- a ref outside the loaded set plus Ctrl: no navigation and no prevent
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [ROW], total: 1 }];
  const area = areaWith('[[NOPE-9]]');
  mod.mountHighlight(area);
  await flush();
  const sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 80, 28)];
  const ev = press(area, 20, 20, { ctrlKey: true });
  results.unknownCtrl = { hash: globalThis.location.hash, prevented: ev.defaultPrevented };
})();

// -- placement with real card dimensions: a span at the right/bottom edge is
//    clamped horizontally and the card flips above it
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [ROW], total: 1 }];
  const area = areaWith('[[REQ-1]]');
  mod.mountHighlight(area);
  await flush();
  const card = cardOf();
  card.offsetWidth = 330;
  card.offsetHeight = 140;
  const sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(1300, 820, 1380, 838)];
  move(area, 1340, 830);
  await sleep(300);
  results.placement = { left: card.style.left, top: card.style.top, shown: !card.hidden };
})();

// -- a wrapped reference is hit on every one of its client rects
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [ROW], total: 1 }];
  const area = areaWith('[[REQ-1]]');
  mod.mountHighlight(area);
  await flush();
  const sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 80, 28), R(10, 40, 60, 58)];
  move(area, 20, 48); // the wrapped second line
  await sleep(300);
  results.wrapped = { shown: !cardOf().hidden, text: cardOf().textContent };
})();

// -- close rules: Escape, scroll, typing, leaving span+card; destroy removes it
await (async () => {
  const { mod, win } = await fresh();
  itemsQueue = [{ items: [ROW], total: 1 }];
  const area = areaWith('[[REQ-1]]');
  mod.mountHighlight(area);
  await flush();
  const sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 80, 28)];
  // hide() does not clear `last`, so a later move within the same span is a
  // deliberate no-op. To arm the next rule, leave the span, wait out the hide
  // grace, come back, and wait out the show delay -- then prove it is up.
  const show = async () => { move(area, 200, 200); await sleep(260); move(area, 20, 20); await sleep(300); };
  const up = () => (cardOf() ? !cardOf().hidden : false);
  const down = () => (cardOf() ? cardOf().hidden : true);

  await show(); results.escapeShown = up();
  win.dispatchEvent({ type: 'keydown', key: 'Escape' });
  results.closeEscape = down();

  await show(); results.scrollShown = up();
  area.dispatch('scroll');
  results.closeScroll = down();

  await show(); results.inputShown = up();
  area.dispatch('input');
  results.closeInput = down();

  await show(); results.leaveShown = up();
  area.dispatch('mouseleave');
  await sleep(260);
  results.closeLeave = down();

  // leaving the span but entering the card keeps it; leaving the card closes
  await show(); results.heldShown = up();
  area.dispatch('mouseleave');
  cardOf().dispatch('mouseenter');
  await sleep(260);
  results.heldOverCard = up();
  cardOf().dispatch('mouseleave');
  await sleep(260);
  results.closedAfterCardLeave = down();

  await show(); results.destroyShown = up();
  area._refdesHighlight.detach();
  results.destroyed = cardOf() === null;
})();

// -- the card is reachable: a miss (the 6 px gap to the card) starts the grace
//    timer, entering the card or returning to the span keeps it, and moving
//    away still closes it
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [ROW], total: 1 }];
  const area = areaWith('[[REQ-1]]');
  mod.mountHighlight(area);
  await flush();
  const sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 80, 28)];
  const show = async () => { move(area, 20, 20); await sleep(300); };

  await show();
  move(area, 200, 200);                   // a miss, toward the card below
  results.graceOnMiss = cardOf() ? !cardOf().hidden : false; // must still be up
  cardOf().dispatch('mouseenter');        // the pointer reached the card
  await sleep(260);
  results.graceHeld = !cardOf().hidden;
  cardOf().dispatch('mouseleave');
  await sleep(260);
  results.graceClosed = cardOf().hidden;

  await show();
  move(area, 200, 200);                   // miss...
  move(area, 20, 20);                     // ...then back to the span
  await sleep(260);
  results.graceReturn = !cardOf().hidden;

  move(area, 200, 200);                   // miss and stay away
  await sleep(260);
  results.missClosed = cardOf().hidden;
})();

// -- setKnownIds() has ids but no rows: a known id shows NO card (never a
//    false "No item"), while an absent id still gets the unknown card
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{}]; // malformed: the mount fetch must not replace the set
  const area = areaWith('[[KNOWN-1]] [[NOPE-1]]');
  mod.mountHighlight(area);
  mod.setKnownIds(['KNOWN-1']);
  await flush();
  const known = all(innerOf(area), (n) => n.dataset && n.dataset.ref === 'KNOWN-1')[0];
  known.rects = [R(10, 10, 80, 28)];
  move(area, 20, 20);
  await sleep(300);
  results.knownNoRow = { shown: cardOf() ? !cardOf().hidden : false, text: cardOf() ? cardOf().textContent : '' };

  move(area, 200, 200); await sleep(260);
  const absent = all(innerOf(area), (n) => n.dataset && n.dataset.ref === 'NOPE-1')[0];
  absent.rects = [R(10, 60, 80, 78)];
  move(area, 20, 70);
  await sleep(300);
  results.absentWithSet = { shown: cardOf() ? !cardOf().hidden : false, text: cardOf() ? cardOf().textContent : '' };
})();

// -- onShow/onHide pair with the anchor the attempt is for: a new anchor whose
//    render returns false reports onHide for ITSELF (not the previous anchor)
await (async () => {
  globalThis.window = makeWindow();
  globalThis.document.body = new FakeNode('body');
  const { createHoverCard } = await import(`${url('hovercard.js')}?unit=${caseN++}`);
  const area = new FakeNode('textarea');
  const a = new FakeNode('span'); a.rects = [R(10, 10, 80, 28)];
  const b = new FakeNode('span'); b.rects = [R(10, 60, 80, 78)];
  let anchor = a;
  const events = [];
  const card = createHoverCard({
    area,
    anchorAt: () => anchor,
    render: (node, span) => span !== b,
    onShow: (span) => events.push(`show:${span === a ? 'a' : 'b'}`),
    onHide: (span) => events.push(`hide:${span === a ? 'a' : 'b'}`),
    showDelay: 5,
    hideDelay: 5,
  });
  move(area, 20, 20);
  await sleep(20);
  anchor = b;
  move(area, 20, 70);
  await sleep(20);
  results.callbacks = events;
  card.destroy();
})();

// -- a plain drag across a reference is not a click: no nav, not prevented
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [ROW], total: 1 }];
  const area = areaWith('[[REQ-1]]');
  mod.mountHighlight(area);
  await flush();
  const sp = spanFor(innerOf(area), 'ref');
  sp.rects = [R(10, 10, 80, 28)];
  const down = press(area, 5, 5, {});
  const over = area.dispatch('mousemove', {
    clientX: 20, clientY: 20, defaultPrevented: false,
    preventDefault() { this.defaultPrevented = true; },
  });
  area.dispatch('mouseup', { clientX: 20, clientY: 20 });
  results.drag = {
    hash: globalThis.location.hash,
    downPrevented: down.defaultPrevented,
    movePrevented: over.defaultPrevented,
  };
})();

// ================= W8b: calc hover cards and cross-highlighting =================

// -- id survives the merge-adjacent-ranges case: two ranges that touch but
//    carry different ids stay two bands, not one merged region
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [];
  const area = areaWith('`ABCDE`');
  mod.mountHighlight(area);
  await flush();
  area._refdesHighlight.setCalcMarks({
    text: area.value,
    ranges: [
      { start: 1, end: 3, id: '0:A', row: { name: 'A' } },
      { start: 3, end: 5, id: '0:B', row: { name: 'B' } },
    ],
  });
  const bands = calcBands(area);
  results.mergeAdjacent = {
    count: bands.length,
    ids: bands.map((n) => n.dataset.calcId),
    texts: bands.map((n) => n.textContent),
  };
  // The other half of the rule: two touching ranges with the SAME id coalesce
  // into one band (the byte-identical invariant), unlike the different-id pair.
  area._refdesHighlight.setCalcMarks({
    text: area.value,
    ranges: [
      { start: 1, end: 3, id: '0:S', row: { name: 'S' } },
      { start: 3, end: 5, id: '0:S', row: { name: 'S' } },
    ],
  });
  const same = calcBands(area);
  results.sameIdMerge = {
    count: same.length,
    ids: same.map((n) => n.dataset.calcId),
    texts: same.map((n) => n.textContent),
  };
})();

// -- hovering a calc span shows the calc card and outlines the span + its row
//    together; the two adjacent spans are distinct
(globalThis.__calcFixtures = {});
await (async () => {
  const text = '`A := 1 V * 1 | V = 5 V` `B := 2 V | V = 2 V`';
  const spanA = calcSpan(text, 'A := 1 V * 1 | V = 5 V', {
    name: 'A', status: 'stale', computed: '1 V',
    message: 'inline calc A: stored result says 5 V, now computes 1 V',
  });
  spanA.result_start = text.indexOf('5 V', spanA.start);
  spanA.result_end = spanA.result_start + 3;
  const spanB = calcSpan(text, 'B := 2 V | V = 2 V', { name: 'B', status: 'ok', computed: '2 V' });
  globalThis.__calcFixtures.two = { text, spanA, spanB };
  calcQueue = [{ revision: 'r1', spans: [spanA, spanB] }];
  itemsQueue = [];
  const { area, lc } = await setupCalc(text);
  results.calcBands = {
    count: calcBands(area).length,
    ids: calcBands(area).map((n) => n.dataset.calcId),
    rows: calcRows(lc).map((n) => n.dataset.calcId),
  };
  const bandA = bandById(area, '0:A');
  bandA.rects = [R(10, 10, 170, 28)];
  move(area, 30, 18);
  await sleep(40);
  // D12: the outline appears on hover, before the 250 ms card delay.
  results.calcImmediate = {
    hotBand: hasHotBand(area, '0:A'),
    hotRow: hasHotRow(lc, '0:A'),
    cardHidden: cardOf() ? cardOf().hidden : true,
  };
  await sleep(300);
  const card = cardOf();
  results.calcCard = {
    shown: card ? !card.hidden : false,
    name: card ? byClass(card, 'hovercard-id').map((n) => n.textContent) : [],
    text: card ? card.textContent : '',
    fill: card ? byClass(card, 'hovercard-fill').length : 0,
  };
  results.calcSpanHot = {
    bandA: hasHotBand(area, '0:A'),
    rowA: hasHotRow(lc, '0:A'),
    bandB: hasHotBand(area, '0:B'),
    rowB: hasHotRow(lc, '0:B'),
  };
})();

// -- the card's name comes from the row's name (not text scraped from the
//    stale message), pinned with a name that is not otherwise on the card
await (async () => {
  const text = '`Vname := 2 V | V = 2 V`';
  const span = calcSpan(text, 'Vname := 2 V | V = 2 V', {
    name: 'Vname', status: 'stale', computed: '2 V',
    message: 'inline calc Vname: stored result says 2 V, now computes 2 V',
  });
  calcQueue = [{ revision: 'r1', spans: [span] }];
  itemsQueue = [];
  const { area } = await setupCalc(text);
  const band = bandById(area, '0:Vname');
  band.rects = [R(10, 10, 180, 28)];
  move(area, 30, 18);
  await sleep(340);
  const card = cardOf();
  results.calcCardName = {
    ids: card ? byClass(card, 'hovercard-id').map((n) => n.textContent) : [],
    text: card ? card.textContent : '',
  };
})();

// -- hovering a result row outlines its calc span and row together
await (async () => {
  const { text, spanA, spanB } = globalThis.__calcFixtures.two;
  calcQueue = [{ revision: 'r1', spans: [spanA, spanB] }];
  itemsQueue = [];
  const { area, lc } = await setupCalc(text);
  const rowB = rowById(lc, '0:B');
  rowB.dispatch('mouseenter');
  results.rowHover = {
    bandB: hasHotBand(area, '0:B'),
    rowB: hasHotRow(lc, '0:B'),
    bandA: hasHotBand(area, '0:A'),
    rowA: hasHotRow(lc, '0:A'),
    // D12 asks only for the outline from the results side: no card.
    cardHidden: cardOf() ? cardOf().hidden : true,
  };
  rowB.dispatch('mouseleave');
  await sleep(260); // the row-side clear is deferred through the same 200 ms grace
  results.rowLeaveClears = {
    hotBands: hotBands(area).length,
    hotRows: hotRows(lc).length,
  };
})();

// -- Fill button presence tracks live-calc's own stale+result-slot gate exactly
await (async () => {
  const text = '`P := 1 | V = 5 V` `Q := 2 | V` `R := 3 | V = 3 V`';
  const spanP = calcSpan(text, 'P := 1 | V = 5 V', {
    name: 'P', status: 'stale', computed: '1 V',
    message: 'inline calc P: stored result says 5 V, now computes 1 V',
  });
  spanP.result_start = text.indexOf('5 V', spanP.start);
  spanP.result_end = spanP.result_start + 3;
  // Q is stale but has no result pair at all: not fillable.
  const spanQ = calcSpan(text, 'Q := 2 | V', { name: 'Q', status: 'stale', computed: '2 V' });
  // R is ok AND has a full result pair, so its false gate is pinned by the
  // status half alone (not by a missing result slot).
  const spanR = calcSpan(text, 'R := 3 | V = 3 V', { name: 'R', status: 'ok', computed: '3 V' });
  spanR.result_start = text.indexOf('3 V', spanR.start);
  spanR.result_end = spanR.result_start + 3;
  calcQueue = [{ revision: 'r1', spans: [spanP, spanQ, spanR] }];
  itemsQueue = [];
  const { area, lc } = await setupCalc(text);
  const rowFill = {};
  for (const span of [spanP, spanQ, spanR]) {
    rowFill[span.name] = byClass(rowById(lc, `0:${span.name}`), 'live-calc-fill').length;
  }
  const cardFill = {};
  let y = 10;
  for (const span of [spanP, spanQ, spanR]) {
    const band = bandById(area, `0:${span.name}`);
    band.rects = [R(10, y, 170, y + 16)];
    move(area, 20, y + 8);
    await sleep(320);
    cardFill[span.name] = byClass(cardOf(), 'hovercard-fill').length;
    y += 40;
  }
  results.fillGate = {
    canFill: { P: lc.canFill(spanP), Q: lc.canFill(spanQ), R: lc.canFill(spanR) },
    rowFill,
    cardFill,
  };
})();

// -- the cross-highlight survives a genuine rebuild (an UNHOVERED span's content
//    changes, so the bands are re-created) and clears when the hovered span is
//    gone
await (async () => {
  const text = '`A := 1 V * 1 | V = 5 V` `B := 2 V | V = 2 V`';
  const spanA = calcSpan(text, 'A := 1 V * 1 | V = 5 V', {
    name: 'A', status: 'stale', computed: '1 V',
    message: 'inline calc A: stored result says 5 V, now computes 1 V',
  });
  const spanB = calcSpan(text, 'B := 2 V | V = 2 V', { name: 'B', status: 'ok', computed: '2 V' });
  // B is not hovered; its content changes with the same offsets, so calcKey
  // differs and render() rebuilds the band DOM (the non-vacuous rebuild).
  const spanB2 = calcSpan(text, 'B := 2 V | V = 2 V', {
    name: 'B', status: 'stale', computed: '3 V',
    message: 'inline calc B: stored result says 2 V, now computes 3 V',
  });
  const same = { revision: 'r1', spans: [spanA, spanB] };
  const changed = { revision: 'r1', spans: [spanA, spanB2] };
  const gone = { revision: 'r1', spans: [spanB2] };
  calcQueue = [same, changed, gone];
  itemsQueue = [];
  const { area, lc } = await setupCalc(text);
  const bandA = bandById(area, '0:A');
  bandA.rects = [R(10, 10, 170, 28)];
  move(area, 30, 18);
  await sleep(320);
  results.recomputeHovered = { bandA: hasHotBand(area, '0:A'), rowA: hasHotRow(lc, '0:A') };
  area.dispatch('focus'); // the un-hovered B changes: a real band rebuild
  await flush();
  results.recomputeSame = { bandA: hasHotBand(area, '0:A'), rowA: hasHotRow(lc, '0:A') };
  area.dispatch('focus');
  await flush();
  results.recomputeGone = { hotBands: hotBands(area).length, hotRows: hotRows(lc).length };
})();

// -- no outline when ids do not match or a span has no document offsets; a
//    no-band row hover also clears a row that was outlined before it
await (async () => {
  const text = '`NORM := 1 | V = 1 V` `NOOFF := 1 | V = 1 V`';
  const norm = calcSpan(text, 'NORM := 1 | V = 1 V', { name: 'NORM', status: 'ok', computed: '1 V' });
  const span = { line: 0, name: 'NOOFF', status: 'stale', computed: '1 V', message: '' };
  calcQueue = [{ revision: 'r1', spans: [norm, span] }];
  itemsQueue = [];
  const { area, lc } = await setupCalc(text);
  const mismatch = area._refdesHighlight.setCalcHot('nonesuch');
  rowById(lc, '0:NORM').dispatch('mouseenter');
  results.noOutlineNorm = { hotBands: hotBands(area).length, hotRows: hotRows(lc).length };
  rowById(lc, '0:NOOFF').dispatch('mouseenter');
  results.noOutline = {
    bands: calcBands(area).length,
    rows: calcRows(lc).length,
    mismatchFound: mismatch,
    hotBands: hotBands(area).length,
    hotRows: hotRows(lc).length,
  };
})();

// -- close rules (scroll, Escape, leave) clear the card and the outline; the
//    card is visibly up right before each trigger (the W8a re-arm discipline)
await (async () => {
  const { text, spanA, spanB } = globalThis.__calcFixtures.two;
  calcQueue = [{ revision: 'r1', spans: [spanA, spanB] }];
  itemsQueue = [];
  const { area, lc, win } = await setupCalc(text);
  const bandA = bandById(area, '0:A');
  bandA.rects = [R(10, 10, 170, 28)];
  const up = () => (cardOf() ? !cardOf().hidden : false);
  const hot = () => hasHotBand(area, '0:A') && hasHotRow(lc, '0:A');
  const show = async () => { move(area, 300, 300); await sleep(260); move(area, 30, 18); await sleep(320); };
  await show(); results.calcEscapeShown = up() && hot();
  win.dispatchEvent({ type: 'keydown', key: 'Escape' });
  results.calcCloseEscape = { down: !up(), hot: hot() };
  await show(); results.calcScrollShown = up() && hot();
  area.dispatch('scroll');
  results.calcCloseScroll = { down: !up(), hot: hot() };
  await show(); results.calcLeaveShown = up() && hot();
  area.dispatch('mouseleave');
  await sleep(260);
  results.calcCloseLeave = { down: !up(), hot: hot() };
  // Moving row -> card within the grace keeps the pair up; the card's own
  // mouseleave then closes it.
  await show();
  const rowA = rowById(lc, '0:A');
  rowA.dispatch('mouseenter');
  rowA.dispatch('mouseleave');
  cardOf().dispatch('mouseenter');
  await sleep(260);
  results.rowToCardShown = up() && hot();
  cardOf().dispatch('mouseleave');
  await sleep(260);
  results.rowToCardClosed = { down: !up(), hot: hot() };
  // Typing closes the calc outline/card like a reference card (item 1's doc
  // claim relies on this). Do it last: the input schedules a recalculation.
  await show(); results.calcInputShown = up() && hot();
  area.dispatch('input');
  results.calcCloseInput = { down: !up(), hot: hot() };
  lc.destroy();
})();

// -- Fill works through the card and closes it
await (async () => {
  const text = '`P := 1 | V = 5 V`';
  const spanP = calcSpan(text, 'P := 1 | V = 5 V', {
    name: 'P', status: 'stale', computed: '1 V',
    message: 'inline calc P: stored result says 5 V, now computes 1 V',
  });
  const rs = text.indexOf('5 V', spanP.start);
  spanP.result_start = rs;
  spanP.result_end = rs + 3;
  calcQueue = [{ revision: 'r1', spans: [spanP] }];
  itemsQueue = [];
  const { area, lc } = await setupCalc(text);
  const band = bandById(area, '0:P');
  band.rects = [R(10, 10, 160, 28)];
  move(area, 30, 18);
  await sleep(320);
  const button = byClass(cardOf(), 'hovercard-fill')[0];
  results.fillButtonShown = !!button;
  if (button) button.dispatch('click');
  results.fillThroughCard = {
    value: area.value,
    expected: `${text.slice(0, rs)}1 V${text.slice(rs + 3)}`,
    cardHidden: cardOf() ? cardOf().hidden : true,
    hotBands: hotBands(area).length,
    hotRows: hotRows(area._refdesLiveCalc).length,
  };
  lc.destroy(); // a Case B splice schedules a 400 ms recalculation; do not let it
                // steal a later scenario's queued /calc payload
})();

// -- a field edit changes a row's status/computed with the text (and offsets)
//    unchanged: the open card must show the NEW row, and Fill must write the NEW
//    computed value, not the old one
await (async () => {
  const text = '`P := 1 | V = 5 V`';
  const mk = (status, computed, message) => {
    const s = calcSpan(text, 'P := 1 | V = 5 V', { name: 'P', status, computed, message });
    s.result_start = text.indexOf('5 V', s.start);
    s.result_end = s.result_start + 3;
    return s;
  };
  calcQueue = [
    { revision: 'r1', spans: [mk('stale', '1 V', 'inline calc P: stored result says 5 V, now computes 1 V')] },
    { revision: 'r1', spans: [mk('ok', '1 V', '')] },
    { revision: 'r1', spans: [mk('stale', '4 V', 'inline calc P: stored result says 5 V, now computes 4 V')] },
  ];
  itemsQueue = [];
  const { area, lc } = await setupCalc(text);
  const band = bandById(area, '0:P');
  band.rects = [R(10, 10, 170, 28)];
  move(area, 30, 18);
  await sleep(340); // card open on the first (stale 1 V) row
  const snap = () => ({
    text: cardOf() ? cardOf().textContent : '',
    status: cardOf() ? byClass(cardOf(), 'hovercard-status').map((n) => n.textContent) : [],
    fill: cardOf() ? byClass(cardOf(), 'hovercard-fill').length : 0,
  });
  results.fieldEditBefore = snap();
  lc.fieldsChanged();
  await sleep(520); // payload 2: ok
  results.fieldEditOk = snap();
  lc.fieldsChanged();
  await sleep(520); // payload 3: stale 4 V
  results.fieldEditAfter = snap();
  const button = cardOf() ? byClass(cardOf(), 'hovercard-fill')[0] : null;
  const rs = text.indexOf('5 V');
  if (button) button.dispatch('click');
  results.fieldEditFill = {
    value: area.value,
    expected: `${text.slice(0, rs)}4 V${text.slice(rs + 3)}`,
    cardHidden: cardOf() ? cardOf().hidden : true,
  };
  lc.destroy(); // the fill's Case B splice schedules a recalculation; end it here
})();

// -- the compact unspaced result separator `=4 V` still splits expr and unit
await (async () => {
  const text = '`Vcompact := 1*4|V=4 V`';
  const span = calcSpan(text, 'Vcompact := 1*4|V=4 V', { name: 'Vcompact', status: 'ok', computed: '4 V' });
  calcQueue = [{ revision: 'r1', spans: [span] }];
  itemsQueue = [];
  const { area } = await setupCalc(text);
  const band = bandById(area, '0:Vcompact');
  band.rects = [R(10, 10, 200, 28)];
  move(area, 30, 18);
  await sleep(340);
  results.compactExpr = { text: cardOf() ? cardOf().textContent : '' };
})();

// -- a 'new' row (valid expression, missing stored result) with a computed value
//    shows the value in the large slot and the "add a stored result" note
await (async () => {
  const text = '`Vnew := 2*2|V=4 V`';
  const span = calcSpan(text, 'Vnew := 2*2|V=4 V', {
    name: 'Vnew', status: 'error', computed: '4 V',
    message: "inline calc Vnew: stored result missing; write '= <quantity>'",
  });
  calcQueue = [{ revision: 'r1', spans: [span] }];
  itemsQueue = [];
  const { area } = await setupCalc(text);
  const band = bandById(area, '0:Vnew');
  band.rects = [R(10, 10, 200, 28)];
  move(area, 30, 18);
  await sleep(340);
  const card = cardOf();
  results.newRow = {
    status: card ? byClass(card, 'hovercard-status').map((n) => n.textContent) : [],
    value: card ? (byClass(card, 'hovercard-calc-value')[0] || {}).textContent : '',
    note: card ? (byClass(card, 'hovercard-calc-note')[0] || {}).textContent : '',
    fill: card ? byClass(card, 'hovercard-fill').length : 0,
  };
})();

results.itemCalls = itemCalls;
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
def test_reference_and_link_hover_cards(tmp_path):
    results = run_harness(tmp_path)

    assert results["beforeDelay"] is True, "no card until the quarter-second delay"
    assert results["beforeQuarter"] is True, "the card is still down at ~150 ms (delay is ~250 ms)"
    assert results["afterQuarter"] is True, "the card is up once the quarter second passes"
    card = results["refCard"]
    assert card["shown"] is True, "hovering a reference shows its card"
    for part in ("REQ-1", "requirement", "power-board", "The full title", "stage: open", "check: fail"):
        assert part in card["text"], f"the reference card shows {part!r}: {card['text']!r}"
    assert "Ctrl/" in card["text"] and "+ click to open" in card["text"], (
        "the footer keeps D12's Ctrl/⌘ + click to open wording: " + repr(card["text"])
    )
    assert any(cls.split()[-1] == "bad" for cls in card["dot"]), (
        "a failing check paints the status dot red: " + repr(card["dot"])
    )
    assert any(cls.split()[-1] == "warn" for cls in results["warnDot"]), (
        "an open item with no failing check paints the dot amber: " + repr(results["warnDot"])
    )
    assert any("h-req" in href for href in card["hrefs"]), card["hrefs"]
    assert card["kbds"] == ["Ctrl", "\u2318"], card["kbds"]
    assert card["fetchedOnHover"] == 0, "a hover never makes a request"
    assert card["inBody"] is True

    assert results["unknownLoaded"]["shown"] is True
    assert "No item with this id in the project." in results["unknownLoaded"]["text"]
    assert results["unknownUnloaded"]["shown"] is False, (
        "an id set that has not loaded cannot prove an id unknown"
    )
    assert results["unknownTruncated"]["shown"] is False, (
        "a truncated id set cannot prove an id unknown"
    )
    assert results["namespace"]["shown"] is False, "a fig:/cite: namespace is never an item card"
    assert "Composite target" in results["compositeCard"], results["compositeCard"]

    links = {row["url"]: row for row in results["links"]}
    assert "https://example.test/x" in links["https://example.test/x"]["text"]
    assert links["https://example.test/x"]["hint"] is True, "an openable link shows the click hint"
    assert links["mailto:a@b.test"]["hint"] is True
    assert links["javascript:alert"]["hint"] is False, "an unopenable link shows no open hint"
    assert links["ftp://host/x"]["hint"] is False

    opens = results["linkOpens"]
    assert opens["afterHover"] == 0, "hovering a link never opens it"
    assert opens["calls"] == [
        ["https://example.test/x", "_blank", "noopener"],
        ["mailto:a@b.test", "_blank", "noopener"],
    ], opens["calls"]
    assert opens["prevented"] == [True, True, False, False], opens["prevented"]
    assert opens["hiddenAfter"] is True, "an open action hides the card"

    assert results["placement"] == {"left": "1062px", "top": "674px", "shown": True}, (
        "the card is clamped inside the viewport and flips above an edge span: "
        + repr(results["placement"])
    )

    assert results["plainClick"]["hash"] == "#/items/OLD", "a plain click only places the caret"
    assert results["plainClick"]["prevented"] is False
    assert results["ctrlClick"]["hash"] == "#/items/h-req", "Ctrl+click opens the item"
    assert results["ctrlClick"]["prevented"] is True
    assert results["metaClick"]["hash"] == "#/items/h-req", "Cmd+click opens the item"
    assert results["unknownCtrl"]["hash"] == "#/items/OLD", "an unknown id cannot be opened"
    assert results["unknownCtrl"]["prevented"] is False

    assert results["wrapped"]["shown"] is True, "a wrapped span is hit on its later rects"
    assert "REQ-1" in results["wrapped"]["text"]

    for key in (
        "escapeShown", "scrollShown", "inputShown", "leaveShown", "heldShown", "destroyShown",
    ):
        assert results[key] is True, f"{key} must be visibly up before its close trigger"
    for key in ("closeEscape", "closeScroll", "closeInput", "closeLeave", "closedAfterCardLeave"):
        assert results[key] is True, f"{key} must hide the card"
    assert results["heldOverCard"] is True, "the card stays while the pointer is over it"
    assert results["destroyed"] is True, "the card dies with the item view"

    assert results["graceOnMiss"] is True, (
        "a miss (the gap to the card) keeps the card during the grace timer"
    )
    assert results["graceHeld"] is True, "entering the card keeps it, so Open is reachable"
    assert results["graceClosed"] is True, "leaving the card closes it"
    assert results["graceReturn"] is True, "returning to the span cancels the grace timer"
    assert results["missClosed"] is True, "moving away and staying away closes the card"

    assert results["knownNoRow"]["shown"] is False and "No item" not in results["knownNoRow"]["text"], (
        "an id supplied by setKnownIds without a row is known, so it must not "
        "claim to be absent: " + repr(results["knownNoRow"])
    )
    assert results["absentWithSet"]["shown"] is True
    assert "No item with this id in the project." in results["absentWithSet"]["text"]

    assert results["callbacks"] == ["show:a", "hide:a", "hide:b"], (
        "onHide must report the anchor whose card attempt ended, not the "
        "previous anchor: " + repr(results["callbacks"])
    )

    assert results["drag"] == {"hash": "#/items/OLD", "downPrevented": False, "movePrevented": False}, (
        "a plain drag across a reference never navigates and is never prevented"
    )
    assert results["itemCalls"] == 28, (
        "one id-list request per mounted body, no more: " + repr(results["itemCalls"])
    )


def test_the_card_is_dom_built_and_wired():
    """The card is built with createElement/textContent only (no innerHTML), the
    stylesheet loads after style.css, and highlight.js tears the card down on
    the destroyLiveCalc path (detach)."""
    with open(os.path.join(STATIC, "hovercard.js"), encoding="utf-8") as fh:
        card = fh.read()
    assert "innerHTML" not in card
    assert "from './dom.js'" in card
    assert "addEventListener('keydown'" in card
    assert "addEventListener('scroll'" in card

    with open(os.path.join(STATIC, "highlight.js"), encoding="utf-8") as fh:
        highlight = fh.read()
    assert "from './hovercard.js'" in highlight
    assert "from './live-calc.js'" in highlight
    assert "anchorAt: tokenAt" in highlight
    assert "const card = createHoverCard(cardOptions);" in highlight
    assert "cardOptions.onShow = showCalcHot" in highlight
    assert "cardOptions.onHide = handleCardHide" in highlight
    # The calc/ref branch and the W8a fallback are pinned exactly, so a later
    # edit cannot silently route a calc span through the reference card (or
    # drop the fallback) while the looser contains-checks still pass.
    assert "if (d && d.calcId !== undefined) {" in highlight
    assert "openCalcId = String(d.calcId);" in highlight
    assert "return fillCalcCard(node, span, { area, hide: () => card.hide() });" in highlight
    assert "return fillHoverCard(node, span);" in highlight
    assert "card.destroy();" in highlight
    assert "innerHTML" not in highlight

    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    assert 'href="/edit/static/hovercard.css"' in html
    assert html.index('href="/edit/static/hovercard.css"') > html.index('href="/edit/static/style.css"'), (
        "hovercard.css loads after style.css"
    )
    assert 'href="/edit/static/calc-hovercard.css"' in html
    assert html.index('href="/edit/static/calc-hovercard.css"') > html.index('href="/edit/static/style.css"'), (
        "calc-hovercard.css loads after style.css"
    )
    with open(os.path.join(STATIC, "hovercard.css"), encoding="utf-8") as fh:
        css = fh.read()
    assert ".hovercard {" in css
    assert ".hovercard-dot.bad" in css
    with open(os.path.join(STATIC, "calc-hovercard.css"), encoding="utf-8") as fh:
        calc_css = fh.read()
    assert ".live-calc-row.live-calc-hot" in calc_css
    # calc-hovercard.css loads before highlight.css/hovercard.css, so the rules
    # it collides with on those files must out-specify them without reordering.
    assert ".hl-inner .hl-calc-hot" in calc_css, (
        "the hot band must out-specify highlight.css's .hl-calc background"
    )
    for kind in ("ok", "stale", "new", "error"):
        assert f".hovercard .hovercard-status-{kind}" in calc_css, (
            f"the {kind} badge must out-specify hovercard.css's .hovercard-chip"
        )


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_calc_hover_cards_and_cross_highlighting(tmp_path):
    """W8b (D12, second half): calc cards from the text, cross-highlighting in
    both directions, the threaded row id, Fill parity with live-calc, and a
    re-render that neither flashes nor leaves a stale outline."""
    results = run_harness(tmp_path)

    merge = results["mergeAdjacent"]
    assert merge["count"] == 2, "two touching different-id ranges stay two bands: " + repr(merge)
    assert merge["ids"] == ["0:A", "0:B"], merge
    assert merge["texts"] == ["AB", "CD"], "each band keeps its own text: " + repr(merge)
    same = results["sameIdMerge"]
    assert same == {"count": 1, "ids": ["0:S"], "texts": ["ABCD"]}, (
        "two touching same-id ranges coalesce into one band (no duplicated glyph): " + repr(same)
    )

    bands = results["calcBands"]
    assert bands["count"] == 2, bands
    assert bands["ids"] == ["0:A", "0:B"], bands
    assert bands["rows"] == ["0:A", "0:B"], "each row carries the same id as its band: " + repr(bands)

    immediate = results["calcImmediate"]
    assert immediate == {"hotBand": True, "hotRow": True, "cardHidden": True}, (
        "the outline appears on hover, before the card's quarter-second delay: " + repr(immediate)
    )

    card = results["calcCard"]
    assert card["shown"] is True, "hovering a calc span shows its card"
    assert card["name"] == ["A"], "the card's name element is the row's name: " + repr(card["name"])
    for part in ("A", "stale", "1 V", "text says 5 V", "1 V * 1"):
        assert part in card["text"], f"the calc card shows {part!r}: {card['text']!r}"
    assert "| V" in card["text"], "the card shows the expression and its unit: " + repr(card["text"])
    assert card["fill"] == 1, "a stale span with a result slot gets a Fill button"

    name = results["calcCardName"]
    assert name["ids"] == ["Vname"], (
        "the id element is the row's distinctive name, not text from the message: " + repr(name)
    )

    hot = results["calcSpanHot"]
    assert hot == {"bandA": True, "rowA": True, "bandB": False, "rowB": False}, (
        "the open card outlines exactly its span and row: " + repr(hot)
    )

    row = results["rowHover"]
    assert row == {
        "bandB": True, "rowB": True, "bandA": False, "rowA": False, "cardHidden": True,
    }, (
        "hovering a result row outlines it and its span together with no card: " + repr(row)
    )
    assert results["rowLeaveClears"] == {"hotBands": 0, "hotRows": 0}, (
        "leaving the row clears the pair: " + repr(results["rowLeaveClears"])
    )

    gate = results["fillGate"]
    assert gate["canFill"] == {"P": True, "Q": False, "R": False}, gate
    assert gate["rowFill"] == {"P": 1, "Q": 0, "R": 0}, (
        "the row Fill button follows live-calc's stale+result-slot gate: " + repr(gate["rowFill"])
    )
    assert gate["cardFill"] == gate["rowFill"], (
        "the card Fill button matches the row's exactly (same inputs, same answer): "
        + repr(gate)
    )

    assert results["recomputeHovered"] == {"bandA": True, "rowA": True}, results["recomputeHovered"]
    assert results["recomputeSame"] == {"bandA": True, "rowA": True}, (
        "the outline survives a re-render when the hovered span is unchanged: "
        + repr(results["recomputeSame"])
    )
    assert results["recomputeGone"] == {"hotBands": 0, "hotRows": 0}, (
        "the outline clears when the hovered span disappears: " + repr(results["recomputeGone"])
    )

    assert results["noOutlineNorm"] == {"hotBands": 1, "hotRows": 1}, results["noOutlineNorm"]
    no = results["noOutline"]
    assert no["bands"] == 1 and no["rows"] == 2, no
    assert no["mismatchFound"] is False, "an unmatched id finds no band"
    assert no["hotBands"] == 0 and no["hotRows"] == 0, (
        "a span with no offsets lights neither its row nor a band, and clears "
        "the row that was hot before it: " + repr(no)
    )

    for shown in ("calcEscapeShown", "calcScrollShown", "calcLeaveShown", "calcInputShown"):
        assert results[shown] is True, f"{shown}: the card and outline are up before the trigger"
    for closed in ("calcCloseEscape", "calcCloseScroll", "calcCloseLeave", "calcCloseInput"):
        assert results[closed] == {"down": True, "hot": False}, (
            f"{closed}: the trigger closes the card and clears the outline: " + repr(results[closed])
        )
    assert results["rowToCardShown"] is True, (
        "moving row -> card within the grace keeps the pair outlined: "
        + repr(results["rowToCardShown"])
    )
    assert results["rowToCardClosed"] == {"down": True, "hot": False}, (
        "leaving the card after a row->card move closes it: " + repr(results["rowToCardClosed"])
    )

    assert results["fillButtonShown"] is True
    fill = results["fillThroughCard"]
    assert fill["value"] == fill["expected"], (
        "Fill through the card rewrites the stored result: " + repr(fill)
    )
    assert fill["cardHidden"] is True, "Fill closes the card"
    assert fill["hotBands"] == 0 and fill["hotRows"] == 0, (
        "Fill clears the outline on both sides: " + repr(fill)
    )

    # High: a field edit with unchanged span offsets must refresh the open card
    # and make Fill write the new computed value, not the old one.
    before = results["fieldEditBefore"]
    assert before["status"] == ["stale"] and "= 1 V" in before["text"] and before["fill"] == 1, (
        "the card opens on the first stale row: " + repr(before)
    )
    ok = results["fieldEditOk"]
    assert ok["status"] == ["up to date"], "the open card takes the new ok status: " + repr(ok)
    assert "= 1 V" in ok["text"] and ok["fill"] == 0, (
        "an ok row updates the value and drops Fill: " + repr(ok)
    )
    after = results["fieldEditAfter"]
    assert after["status"] == ["stale"] and "= 4 V" in after["text"] and after["fill"] == 1, (
        "the open card takes the new stale computed value: " + repr(after)
    )
    fefill = results["fieldEditFill"]
    assert fefill["value"] == fefill["expected"], (
        "Fill after a field edit writes the NEW value, not the old one: " + repr(fefill)
    )

    compact = results["compactExpr"]["text"]
    assert "1*4" in compact and "| V" in compact and "V=4 V" not in compact, (
        "the compact `=4 V` separator still splits expression and unit: " + repr(compact)
    )

    new = results["newRow"]
    assert new["status"] == ["no stored result"], new
    assert new["value"] == "= 4 V", "a 'new' row with a computed value shows it: " + repr(new)
    assert "Add a stored result" in new["note"], (
        "the 'new' note asks for a stored result, not an expression fix: " + repr(new)
    )
    assert new["fill"] == 0, "a 'new' row is not fillable"
