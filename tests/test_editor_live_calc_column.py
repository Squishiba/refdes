"""The live calc results column (live calc style, ```calc fences only), driven
under node with the REAL ``live-calc.js`` controller and a DOM stub that can
measure: every node has a layout rect, mirror markers answer ``getClientRects``
from a test-controlled table, ``ResizeObserver``/``MutationObserver``/
``requestAnimationFrame`` are recorded, and the divider drag runs through the
document.

Two layers are covered:

- the pure helpers ``live-calc.js`` exports: the two row kinds the server
  statuses map onto, the one-line summary, the width clamp, the stacked row
  tops and the wrapped-span end;
- the mounted controller: the empty-state fence hint, the ok row's
  `name = computed` triple and the error row's chip/name/diag triple, the
  wrap-mirror line placement (a wrapped line places its row on its LAST
  visual line; same-line rows stack by height), the rows track's minHeight,
  the freeze-while-stale and scroll sync, the font-change re-place, the
  ResizeObserver on BOTH box and column, the divider drag (width applied,
  rows re-measured through requestAnimationFrame), and the show/hide
  localStorage persistence;
- and (in Python) that ``livecalc.css`` cannot clip a row: rows wrap, the
  column scrolls vertically, the headline wraps, the diagnostics wrap.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

# `REFDES_STATIC` lets the red-first run point at the pre-change modules.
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

const TEXT = '```calc\nV_long = a * long * expression * that * wraps = 3.96 W\nV1 = 2 V\nbad = 1 V + 2 A\n```';

// ---------- storage stubs
const localStore = new Map();
globalThis.localStorage = {
  getItem: (k) => (localStore.has(k) ? localStore.get(k) : null),
  setItem: (k, v) => localStore.set(k, String(v)),
  removeItem: (k) => localStore.delete(k),
};

// ---------- fake DOM (enough for the controller's mount/measure path)
class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.attrs = {};
    this.listeners = {};
    this.dataset = {};
    this.className = '';
    this._text = '';
    this.value = '';
    this.hidden = false;
    this.checked = false;
    this.type = '';
    this.scrollTop = 0;
    this.clientWidth = 400;
    this.offsetHeight = 20;
    this.rect = { top: 0, left: 0, right: 400, bottom: 300, width: 400, height: 300 };
    this._parent = null;
    this.style = {
      _props: {},
      setProperty(name, value) { this._props[name] = String(value); },
      getPropertyValue(name) { return this._props[name] || ''; },
    };
  }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this.children.length ? this.children.map((c) => c.textContent).join('') : this._text;
  }
  get firstChild() { return this.children[0] || null; }
  appendChild(child) { child._parent = this; this.children.push(child); return child; }
  remove() {
    const parent = this._parent;
    if (parent) parent.children = parent.children.filter((c) => c !== this);
  }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  dispatch(type, event = {}) {
    const detail = Object.assign({ type, target: this, preventDefault() {} }, event);
    for (const fn of this.listeners[type] || []) fn(detail);
  }
  click() { this.dispatch('click'); }
  focus() { globalThis.document.activeElement = this; }
  getBoundingClientRect() { return this.rect; }
  getClientRects() {
    // The test presets a wrapped/last-rect table by the mirror marker's row.
    const table = globalThis.__rowRects || {};
    const key = this.dataset && this.dataset.calcRow;
    if (key !== undefined && table[key]) return table[key];
    return [this.rect];
  }
}

function findAll(node, cls) {
  const out = [];
  const walk = (n) => {
    if (n && (n.className || '').split(/\s+/).includes(cls)) out.push(n);
    for (const c of (n && n.children) || []) walk(c);
  };
  walk(node);
  return out;
}
function find(node, cls) { return findAll(node, cls)[0] || null; }

// The divider drag listens on the document: record and fire from the test.
const docListeners = {};
globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createElementNS: (ns, tag) => new FakeNode(tag),
  createTextNode: (text) => ({ nodeType: 3, textContent: String(text), _parent: null }),
  querySelector: (sel) => (sel.includes('refdes-token') ? { content: 'tok' } : null),
  activeElement: null,
  body: new FakeNode('body'),
  addEventListener: (type, fn) => { (docListeners[type] ||= []).push(fn); },
  removeEventListener: (type, fn) => {
    docListeners[type] = (docListeners[type] || []).filter((f) => f !== fn);
  },
};
globalThis.__fireDoc = (type, event = {}) => {
  for (const fn of docListeners[type] || []) {
    fn(Object.assign({ type, target: globalThis.document, preventDefault() {} }, event));
  }
};
globalThis.window = {
  addEventListener: () => {},
  removeEventListener: () => {},
  dispatchEvent: () => true,
};
globalThis.__cs = {
  font: '13px monospace', fontFamily: 'monospace', fontSize: '13px',
  lineHeight: '20px', letterSpacing: 'normal', tabSize: '4',
  paddingTop: '8px', paddingRight: '8px', paddingBottom: '8px', paddingLeft: '8px',
};
globalThis.getComputedStyle = () => globalThis.__cs;

const flushMicro = async () => { for (let i = 0; i < 40; i += 1) await Promise.resolve(); };

// ---------- fake timers (the debounce is pinned, never real-waited)
let now = 0;
let timerSeq = 0;
const timers = new Map();
globalThis.setTimeout = (fn, ms) => { const id = ++timerSeq; timers.set(id, { at: now + ms, fn }); return id; };
globalThis.clearTimeout = (id) => { timers.delete(id); };
async function advance(ms) {
  now += ms;
  for (;;) {
    const due = [...timers.entries()].filter(([, t]) => t.at <= now).sort((a, b) => a[1].at - b[1].at);
    if (!due.length) break;
    for (const [id, t] of due) {
      timers.delete(id);
      t.fn();
      await flushMicro();
    }
  }
  await flushMicro();
}

// A style mutation on the textarea is how fontsetting.js applies a font
// change (it writes --refdes-editor-* inline): the controller observes it so
// the rows re-place. The fake records the observer so the test can fire it.
const mutationObservers = [];
globalThis.MutationObserver = class {
  constructor(cb) { this.cb = cb; this.disconnected = false; mutationObservers.push(this); }
  observe(node, opts) { this.node = node; this.opts = opts; }
  disconnect() { this.disconnected = true; }
  fire() { this.cb([]); }
};

// The column must re-measure when EITHER the box (default width) or the
// calc column (its own re-wrap) resizes: the fake records what was observed.
const resizeObservers = [];
globalThis.ResizeObserver = class {
  constructor(cb) { this.cb = cb; this.nodes = []; this.disconnected = false; resizeObservers.push(this); }
  observe(node) { this.nodes.push(node); }
  disconnect() { this.disconnected = true; }
  fire() { this.cb([]); }
};

// The drag re-measures AFTER the browser reflows: a synchronous rAF stub
// makes that ordering observable.
let rafCalls = 0;
globalThis.requestAnimationFrame = (cb) => { rafCalls += 1; cb(0); return rafCalls; };

// ---------- fetch: /calc resolves with the fixture rows at once
let fetchCount = 0;
let nextPayload = { revision: 'rev-0', rows: [] };
globalThis.fetch = async (path, init) => {
  if (path.includes('/calc')) {
    fetchCount += 1;
    const call = { signal: init && init.signal, body: JSON.parse(init.body) };
    if (call.signal) {
      call.signal.addEventListener('abort', () => { call.aborted = true; });
      if (call.signal.aborted) call.aborted = true;
    }
    return { ok: true, status: 200, statusText: 'OK', json: async () => nextPayload };
  }
  return { ok: true, status: 200, statusText: 'OK', json: async () => ({}) };
};

const mod = await import(url('live-calc.js'));
const { createLiveCalc, statusKind, summaryText, defaultColumnWidth,
  clampColumnWidth, stackRowTops, spanEndTop, hasCalcSyntax } = mod;

function areaWith(value) {
  const area = new FakeNode('textarea');
  area.value = value;
  area.setSelectionRange = (s, e) => { area.selectionStart = s; area.selectionEnd = e; };
  area.style.lineHeight = '20px';
  return area;
}
function controller() {
  return createLiveCalc('DEC-COL', {
    getRevision: () => 'rev-0', isSaving: () => false,
    getFields: () => ({}), revisionFromDraft: () => false,
  });
}
function mount(ctrl, area) {
  const box = new FakeNode('div');
  box.className = 'body-box';
  box.rect = { top: 0, left: 0, right: 800, bottom: 300, width: 800, height: 300 };
  const source = new FakeNode('div');
  const column = new FakeNode('div');
  ctrl.bindLayout({ box, source, column, area });
  return { box, source, column };
}

const results = {};

// -- the pure placement/mapping helpers
{
  results.statusKind = {
    ok: statusKind({ status: 'ok' }),
    error: statusKind({ status: 'error', message: 'cannot add V and A' }),
    other: statusKind({ status: 'anything-else' }),
  };
  results.summary = {
    none: summaryText([]),
    one: summaryText([{ status: 'ok' }]),
    plural: summaryText([{ status: 'ok' }, { status: 'ok' }, { status: 'ok' }]),
    errors: summaryText([{ status: 'ok' }, { status: 'error' }, { status: 'error' }]),
    allErrors: summaryText([{ status: 'error' }]),
  };
  results.widths = {
    small: defaultColumnWidth(400),
    mid: defaultColumnWidth(800),
    large: defaultColumnWidth(1000),
    clampLow: clampColumnWidth(800, 100),
    clampHigh: clampColumnWidth(800, 700),
    clampMid: clampColumnWidth(800, 300),
  };
  results.tops = {
    wrapped: spanEndTop([{ top: 0 }, { top: 20 }]),
    single: spanEndTop([{ top: 7 }]),
    empty: spanEndTop([]),
    // a wrapped line ends on its second visual line (20); the two rows on
    // the next line share that line's top (40) and stack by row height.
    stacked: stackRowTops([20, 40, 40], [20, 20, 20]),
    overlap: stackRowTops([0, 0], [20, 24]),
  };
  results.gate = {
    fence: hasCalcSyntax('```calc\nV = 1 V\n```'),
    inline: hasCalcSyntax('V := 1 V = 2 V'),
  };
}

// -- empty state + summary on a body with no fence (the inline := is inert)
{
  const area = areaWith('No fence here, only `Vbad := 2 V * 2 = 5 V`.');
  const ctrl = controller();
  const { box } = mount(ctrl, area);
  const before = fetchCount;
  ctrl.attach(area); // open flush: the pre-gate fires no request, shows the hint
  await flushMicro();
  const hint = find(ctrl.empty, 'live-calc-hint');
  const code = hint && hint.children.find((c) => c.tagName === 'CODE');
  const title = find(ctrl.head, 'live-calc-strip-title');
  results.empty = {
    noRequest: fetchCount === before,
    emptyShown: ctrl.empty.hidden === false,
    panelHidden: ctrl.node.hidden === true,
    summary: find(ctrl.head, 'live-calc-summary').textContent,
    defaultWidth: box.style.getPropertyValue('--livecalc-width'),
    hintHasFence: Boolean(code && code.textContent.includes('```calc')),
    hintHasVout: Boolean(code && code.textContent.includes('V_out = 3.3 V')),
    hintHasPout: Boolean(code && code.textContent.includes('P_out = V_out * 1.2 A | W')),
    stripIcon: Boolean(title && title.children.some((c) => c.tagName === 'SVG')),
    toggleLabel: find(ctrl.head, 'live-calc-show').textContent,
  };
  ctrl.destroy();
}

// -- the mirror carries EVERY line above the last row's, not just the row
//    lines: a marker's offset in the mirror is its offset in the textarea
//    only if the mirror reflows the whole text prefix above it (the 0.7.2
//    regression: mirroring only the fenced lines collapsed every top to the
//    document top, and the -scrollTop shift parked the whole stack
//    off-screen in any body taller than the visible box).
{
  const fenceBody = 'Heading line\n\npara one\npara two\npara three\npara four\n'
    + '```calc\nV1 = 2 V\nbad = 1 V + 2 A\n```\n';
  const area = areaWith(fenceBody);
  const ctrl = controller();
  mount(ctrl, area);
  globalThis.__rowRects = {};
  nextPayload = {
    revision: 'rev-0',
    rows: [
      { line: 7, name: 'V1', expr: '2 V', unit: '', status: 'ok', computed: '2 V', message: '' },
      { line: 8, name: 'bad', expr: '1 V + 2 A', unit: '', status: 'error', computed: '', message: 'cannot add V and A' },
    ],
  };
  ctrl.attach(area);
  await flushMicro();
  const mir = find(globalThis.document.body, 'live-calc-mirror');
  const mirLines = mir ? mir.children : [];
  const markerAt = (lineIndex) => {
    const lineEl = mirLines[lineIndex];
    const marker = lineEl && lineEl.children[0];
    return marker && marker.dataset && marker.dataset.calcRow;
  };
  results.deepFence = {
    // rows sit on lines 7 and 8: the mirror must carry lines 0..8, and only
    // those two lines carry a marker dataset.
    lineCount: mirLines.length,
    markerOnRowLines: [markerAt(7), markerAt(8)],
    noMarkerAbove: [0, 1, 2, 3, 4, 5, 6].every((i) => markerAt(i) === undefined),
    noMarkerAfter: markerAt(9) === undefined,
  };
  ctrl.destroy();
}

// -- rows render (live calc triples) and ride the mirrored line tops
{
  const area = areaWith(TEXT);
  const ctrl = controller();
  mount(ctrl, area);
  // The mirror returns the VISUAL rects: the V_long line wraps onto a second
  // line; V1 and the error row share the next line.
  globalThis.__rowRects = {
    0: [{ top: 0 }, { top: 20 }],
    1: [{ top: 40 }],
    3: [{ top: 60 }],
  };
  nextPayload = {
    revision: 'rev-0',
    rows: [
      { line: 1, name: 'V_long', expr: 'a * ...', unit: 'W', status: 'ok', computed: '3.96 W', message: '' },
      { line: 2, name: 'V1', expr: '2 V', unit: '', status: 'ok', computed: '4 V', message: '' },
      { line: 2, name: 'V1b', expr: '2 V', unit: '', status: 'ok', computed: '4 V', message: '' },
      { line: 3, name: 'bad', expr: '1 V + 2 A', unit: '', status: 'error', computed: '', message: 'cannot add V and A' },
    ],
  };
  ctrl.attach(area); // open flush
  await flushMicro();
  const rowEls = findAll(ctrl.node, 'live-calc-row');
  const okRow = rowEls[0];
  const errRow = rowEls[3];
  const rowsTrack = find(ctrl.node, 'live-calc-rows');
  results.rows = {
    count: rowEls.length,
    tops: rowEls.map((r) => r.style.top),
    minHeight: rowsTrack.style.minHeight,
    kinds: rowEls.map((r) => r.className),
    okTexts: okRow.children.map((c) => c.className),
    okContent: okRow.children.map((c) => c.textContent),
    errTexts: errRow.children.map((c) => c.className),
    errContent: errRow.children.map((c) => c.textContent),
    errTitle: errRow.title,
    summary: find(ctrl.head, 'live-calc-summary').textContent,
    emptyHidden: ctrl.empty.hidden === true,
    panelHidden: ctrl.node.hidden === true,
  };

  // A wrapped error row is TALLER: the next stacked top and the scrollable
  // track height must follow the measured height, not a fixed line.
  rowEls[3].offsetHeight = 40;
  const styleObserver = mutationObservers.find((o) => o.node === area && !o.disconnected);
  if (styleObserver) styleObserver.fire();
  results.taller = {
    observed: Boolean(styleObserver),
    attributes: styleObserver ? styleObserver.opts.attributes === true : false,
    tops: findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top),
    minHeight: find(ctrl.node, 'live-calc-rows').style.minHeight,
  };

  // A font change (an inline style mutation on the textarea) rewraps the
  // text: the rows re-place and follow the body font.
  globalThis.__cs = Object.assign({}, globalThis.__cs, { font: '20px monospace', fontSize: '20px', lineHeight: '30px' });
  globalThis.__rowRects = {
    0: [{ top: 0 }, { top: 30 }],
    1: [{ top: 80 }],
    3: [{ top: 100 }],
  };
  if (styleObserver) styleObserver.fire();
  results.fontChange = {
    tops: findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top),
    fonts: findAll(ctrl.node, 'live-calc-row').map((r) => r.style.font),
  };

  // Typing past the snapshot FREEZES the placement (never hides); scrolling
  // the textarea moves the frozen rows in step.
  const topsBefore = findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top);
  area.value += ' x';
  area.dispatch('input');
  const frozenTops = findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top);
  const rowsTrack2 = find(ctrl.node, 'live-calc-rows');
  const visibleWhileStale = rowsTrack2.style.visibility || 'visible';
  area.scrollTop = 40;
  area.dispatch('scroll');
  const scrollTransform = rowsTrack2.style.transform;
  // Typing on to a body WITHOUT a fence clears the panel on the next run.
  area.value = 'plain prose, no fence at all';
  area.dispatch('input');
  await advance(400);
  results.stalePlacement = {
    topsBefore,
    frozenTops,
    visibleWhileStale,
    scrollTransform,
    clearedRows: findAll(ctrl.node, 'live-calc-row').length,
    clearedHidden: ctrl.node.hidden === true,
  };
  globalThis.__rowRects = null;
  ctrl.destroy();
}

// -- the ResizeObserver watches BOTH the box and the calc column, and its
//    callback re-places the rows
{
  const area = areaWith(TEXT);
  const ctrl = controller();
  const { box, column } = mount(ctrl, area);
  // (keys: the mirror marker's first-row index, set by the controller)
  globalThis.__rowRects = { 0: [{ top: 10 }], 1: [{ top: 40 }], 2: [{ top: 60 }] };
  nextPayload = {
    revision: 'rev-0',
    rows: [
      { line: 1, name: 'V_long', status: 'ok', computed: '3.96 W' },
      { line: 2, name: 'V1', status: 'ok', computed: '4 V' },
      { line: 3, name: 'bad', status: 'error', computed: '', message: 'cannot add V and A' },
    ],
  };
  ctrl.attach(area);
  await flushMicro();
  const observer = resizeObservers.find((o) => !o.disconnected);
  const observed = observer ? { box: observer.nodes.includes(box), column: observer.nodes.includes(column) } : null;
  const topsBefore = findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top);
  globalThis.__rowRects = { 0: [{ top: 15 }], 1: [{ top: 45 }], 2: [{ top: 65 }] };
  if (observer) observer.fire();
  const topsAfter = findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top);

  // -- the divider drag: width applied, rows re-measured through rAF, drag
  //    ends on pointerup
  const divider = ctrl.divider;
  divider.dispatch('pointerdown');
  globalThis.__rowRects = { 0: [{ top: 30 }], 1: [{ top: 60 }], 2: [{ top: 90 }] };
  const rafBefore = rafCalls;
  globalThis.__fireDoc('pointermove', { buttons: 1, clientX: 500 });
  const draggedWidth = box.style.getPropertyValue('--livecalc-width');
  const rafFired = rafCalls > rafBefore;
  const topsDragged = findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top);
  globalThis.__fireDoc('pointerup', { buttons: 0 });
  globalThis.__fireDoc('pointermove', { buttons: 1, clientX: 100 });
  const widthAfterUp = box.style.getPropertyValue('--livecalc-width');
  results.resize = {
    observed,
    topsBefore,
    topsAfter,
    draggedWidth,
    rafFired,
    topsDragged,
    widthAfterUp,
  };
  globalThis.__rowRects = null;
  ctrl.destroy();
}

// -- the height grip under the box: dragging sets the box height (clamped),
//    pointerup ends the drag and persists it, later pointermoves are inert
{
  const area = areaWith('text');
  const ctrl = controller();
  const { box } = mount(ctrl, area);
  ctrl.attach(area);
  await flushMicro();
  const grip = ctrl.grip;
  grip.dispatch('pointerdown');
  globalThis.__fireDoc('pointermove', { buttons: 1, clientY: 600 });
  const draggedHeight = box.style.height;
  globalThis.__fireDoc('pointerup', { buttons: 0 });
  globalThis.__fireDoc('pointermove', { buttons: 1, clientY: 50 });
  const heightAfterUp = box.style.height;
  const storedMid = globalThis.localStorage.getItem('refdes.live-calc.box-height');
  grip.dispatch('pointerdown');
  globalThis.__fireDoc('pointermove', { buttons: 1, clientY: -400 });
  const minHeight = box.style.height;
  globalThis.__fireDoc('pointerup', { buttons: 0 });
  results.heightResize = { draggedHeight, heightAfterUp, storedMid, minHeight };
  ctrl.destroy();
}

// -- a fresh mount (reload, item switch) restores the persisted box height
{
  const area = areaWith('text');
  const ctrl = controller();
  const { box } = mount(ctrl, area);
  results.heightRestore = box.style.height;
  ctrl.destroy();
  globalThis.localStorage.removeItem('refdes.live-calc.box-height');
}

// -- the show/hide toggle persists the author's choice in localStorage
{
  const area = areaWith('nothing');
  const ctrl = controller();
  const { box } = mount(ctrl, area);
  ctrl.attach(area);
  await flushMicro();
  const button = find(ctrl.head, 'live-calc-show');
  const before = button.textContent;
  button.click();
  const after = button.textContent;
  const stored = globalThis.localStorage.getItem('refdes.live-calc.column');
  ctrl.destroy();
  // a fresh controller (a reload/item switch) reads the stored choice
  const area2 = areaWith('nothing');
  const ctrl2 = controller();
  const mounted2 = mount(ctrl2, area2);
  ctrl2.attach(area2);
  await flushMicro();
  const button2 = find(ctrl2.head, 'live-calc-show');
  results.toggle = {
    before, after, stored,
    hiddenBox: (box.className || '').split(/\s+/).includes('calc-hidden'),
    reloadHidden: (mounted2.box.className || '').split(/\s+/).includes('calc-hidden'),
    reloadText: button2.textContent,
  };
  globalThis.localStorage.removeItem('refdes.live-calc.column');
  ctrl2.destroy();
}

console.log(JSON.stringify(results));
"""


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_live_calc_column_helpers_and_mount(tmp_path):
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    harness = tmp_path / "harness.mjs"
    harness.write_text(script, encoding="utf-8")
    proc = subprocess.run(
        [NODE, str(harness)],
        capture_output=True,
        text=True,
        # node speaks UTF-8; a Windows runner's cp1252 would mangle the "·".
        encoding="utf-8",
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, f"node harness failed:\n{proc.stderr}"
    results = json.loads(proc.stdout.strip().splitlines()[-1])

    sk = results["statusKind"]
    assert sk == {"ok": "ok", "error": "error", "other": "ok"}, (
        "an error row is red, everything else is a clean ok row: " + repr(sk)
    )

    summary = results["summary"]
    assert summary["none"] == "none yet", summary
    assert summary["one"] == "1 result", summary
    assert summary["plural"] == "3 results", summary
    assert summary["errors"] == "3 results · 2 errors", summary
    assert summary["allErrors"] == "1 result · 1 error", summary

    widths = results["widths"]
    assert widths["small"] == 230 and widths["mid"] == 336 and widths["large"] == 340, (
        f"default width must be clamp(230, 42%, 340): {widths}"
    )
    assert widths["clampLow"] == 200 and widths["clampHigh"] == 480 and widths["clampMid"] == 300, (
        f"the divider must clamp between 200px and 60% of the box: {widths}"
    )

    tops = results["tops"]
    assert tops["wrapped"] == 20 and tops["single"] == 7 and tops["empty"] == 0, (
        "a wrapped line must be placed on its LAST visual line: " + repr(tops)
    )
    assert tops["stacked"] == [20, 40, 60], (
        "two rows on one visual line must stack by row height, not overlap: "
        + repr(tops["stacked"])
    )
    assert tops["overlap"] == [0, 20], tops

    gate = results["gate"]
    assert gate["fence"] is True and gate["inline"] is False, gate

    empty = results["empty"]
    assert empty["noRequest"] is True, (
        "a body with no calc fence must cost no request (the inline := syntax is inert)"
    )
    assert empty["emptyShown"] is True and empty["panelHidden"] is True, (
        "an item with no fences must show the empty-state hint while the rows "
        f"panel stays hidden: {empty}"
    )
    assert empty["summary"] == "none yet", empty
    assert empty["defaultWidth"] == "336px", (
        f"the body box must get the default width: {empty}"
    )
    assert empty["hintHasFence"] and empty["hintHasVout"] and empty["hintHasPout"], (
        "the empty hint must show a ```calc fence example inside <code>: " + repr(empty)
    )
    assert empty["stripIcon"] is True, "the strip title must carry the calculator icon"
    assert empty["toggleLabel"] == "Hide", empty

    deep = results["deepFence"]
    assert deep["lineCount"] == 9, (
        "a fence on lines 7-8 of a 10-line body must get a mirror carrying every "
        f"line 0..8, not one of the 2 row lines: {deep}"
    )
    assert deep["markerOnRowLines"] == ["0", "1"], (
        f"the markers on the fence's own lines must name the row indices: {deep}"
    )
    assert deep["noMarkerAbove"] is True and deep["noMarkerAfter"] is True, (
        "plain text lines join the mirror for wrapping, unmarked: " + repr(deep)
    )

    rows = results["rows"]
    assert rows["count"] == 4, rows
    assert rows["tops"] == ["20px", "40px", "60px", "80px"], (
        "rows must sit level with the visual line their row's line ends on, "
        f"and stack when they would overlap: {rows['tops']}"
    )
    assert rows["minHeight"] == "100px", (
        "the rows track must be at least as tall as the lowest stacked row: "
        + repr(rows["minHeight"])
    )
    assert rows["kinds"][0] == "live-calc-row live-calc-ok", rows["kinds"]
    assert rows["okTexts"] == ["live-calc-name", "live-calc-eq", "live-calc-computed"], rows
    assert rows["okContent"] == ["V_long", "=", "3.96 W"], (
        "a live calc ok row reads name = computed: " + repr(rows["okContent"])
    )
    assert rows["kinds"][3] == "live-calc-row live-calc-error", rows["kinds"]
    assert rows["errTexts"] == ["calc-chip calc-chip-error", "live-calc-name", "diag diag-error"], rows
    assert rows["errContent"] == ["error", "bad", "cannot add V and A"], rows
    assert rows["errTitle"] == "cannot add V and A", rows
    assert rows["summary"] == "4 results · 1 error", rows
    assert rows["emptyHidden"] is True and rows["panelHidden"] is False, rows

    taller = results["taller"]
    assert taller["observed"] is True and taller["attributes"] is True, (
        "a font change (an inline style mutation on the textarea) must re-place "
        f"the rows: no style observer was wired ({taller})"
    )
    assert taller["tops"] == ["20px", "40px", "60px", "80px"], taller
    assert taller["minHeight"] == "120px", (
        "the track's minHeight must follow the LOWEST stacked row's bottom "
        f"(a wrapped row is taller): {taller['minHeight']}"
    )

    fonts = results["fontChange"]
    assert fonts["tops"] == ["30px", "80px", "100px", "120px"], (
        "the style observer fired but the rows kept their old positions: " + repr(fonts)
    )
    assert fonts["fonts"] and all(f == "20px monospace" for f in fonts["fonts"]), (
        "rows must follow the body font after a font change: " + repr(fonts)
    )

    stale = results["stalePlacement"]
    assert stale["frozenTops"] == stale["topsBefore"], (
        "rows must keep their last placement while the text differs from the "
        "snapshot they were computed from (freeze, not hide): " + repr(stale)
    )
    assert stale["visibleWhileStale"] != "hidden", (
        "the results column must stay visible while the text is stale: " + repr(stale)
    )
    assert stale["scrollTransform"] == "translateY(-40px)", (
        "scrolling the textarea must move the frozen rows in step: " + repr(stale)
    )
    assert stale["clearedRows"] == 0 and stale["clearedHidden"] is True, (
        "typing on to a body without a fence must clear the panel on the next "
        f"request (no request for a fence-less body): {stale}"
    )

    resize = results["resize"]
    assert resize["observed"] == {"box": True, "column": True}, (
        "the ResizeObserver must watch BOTH the box and the calc column: "
        + repr(resize["observed"])
    )
    assert resize["topsAfter"] == ["15px", "45px", "65px"], (
        "a resize must re-place the rows: " + repr(resize)
    )
    assert resize["topsAfter"] != resize["topsBefore"], resize
    assert resize["draggedWidth"] == "297px", (
        "the drag must apply the clamped width: " + repr(resize["draggedWidth"])
    )
    assert resize["rafFired"] is True, (
        "the drag must re-measure the rows through requestAnimationFrame, so "
        "wrapped row heights are measured after the reflow"
    )
    assert resize["topsDragged"] == ["30px", "60px", "90px"], (
        "the drag's rAF recompute must re-place the rows: " + repr(resize)
    )
    assert resize["widthAfterUp"] == "297px", (
        "pointerup must end the drag: " + repr(resize)
    )

    height = results["heightResize"]
    assert height["draggedHeight"] == "600px", (
        "dragging the grip must set the box height to the pointer offset: "
        + repr(height)
    )
    assert height["heightAfterUp"] == "600px", (
        "pointerup must end the height drag: " + repr(height)
    )
    assert height["storedMid"] == "600", (
        "pointerup must persist the height for the next mount: " + repr(height)
    )
    assert height["minHeight"] == "320px", (
        "dragging far above the top must clamp at the minimum height: "
        + repr(height)
    )
    assert results["heightRestore"] == "320px", (
        "a fresh mount must restore the persisted box height"
    )

    toggle = results["toggle"]
    assert toggle["before"] == "Hide" and toggle["after"] == "Show", (
        f"the show/hide toggle must flip its label: {toggle}"
    )
    assert toggle["stored"] == "off", "the column toggle must persist to localStorage"
    assert toggle["hiddenBox"] is True, (
        "the box must carry calc-hidden while the column is hidden: " + repr(toggle)
    )
    assert toggle["reloadHidden"] is True and toggle["reloadText"] == "Show", (
        "a rebuilt controller must restore the hidden column: " + repr(toggle)
    )


def test_the_panel_hidden_attribute_survives_the_css():
    """The panel is hidden with the `hidden` attribute; `.body-box .live-calc`
    is an author rule and the UA `[hidden]` rule would otherwise lose,
    leaking the rows track into the empty state."""
    css = _css()
    assert ".body-box .live-calc[hidden] { display: none; }" in css, (
        "livecalc.css must re-assert [hidden] after its .body-box .live-calc rule"
    )


def test_the_css_cannot_clip_a_row():
    """Every resize-clipping bug this column ever had is a nowrap somewhere:
    the headline, the rows, and the diagnostics must all WRAP, the column
    must scroll vertically, and no text may sit on a forced single line."""
    css = _css()
    rule = _rule(css, ".body-box-head")
    assert "min-height: 30px" in rule and "height: auto" in rule, rule
    rule = _rule(css, ".live-calc-headline")
    assert "width: calc(var(--livecalc-width) + 6px)" in rule, rule
    assert "flex-wrap: wrap" in rule, rule
    rule = _rule(css, ".body-box-calc")
    assert "overflow-y: auto" in rule, rule
    assert "overflow-x: hidden" in rule, rule
    rule = _rule(css, ".body-box .live-calc-row")
    assert "flex-wrap: wrap" in rule, rule
    assert "nowrap" not in rule, rule
    assert "box-sizing: border-box" in rule, rule
    rule = _rule(css, ".body-box .live-calc-name, .body-box .live-calc-computed")
    assert "min-width: 0" in rule and "overflow-wrap: anywhere" in rule, rule
    rule = _rule(css, ".body-box .live-calc-eq")
    assert "flex: none" in rule, rule
    rule = _rule(css, ".body-box .live-calc-row .diag")
    assert "flex: 1 1 100%" in rule, rule
    assert "white-space: normal" in rule, rule
    assert "overflow-wrap: anywhere" in rule, rule
    hidden = _rule(css, ".body-box.calc-hidden .live-calc-headline")
    assert "width: auto" in hidden, hidden
    for gone in (".live-calc-stale", ".live-calc-new", ".calc-chip-new",
                 ".live-calc-delta", ".live-calc-fill"):
        assert gone not in css, f"{gone} belongs to the inline-calc era and must be gone"
    assert "#eef4fb" in css and "#1c2630" in css, (
        "the ok row keeps the crisp live calc look (dark text on a light band)"
    )


def _css():
    with open(os.path.join(STATIC, "livecalc.css"), encoding="utf-8") as fh:
        return fh.read()


def _rule(css, selector):
    at = css.find(selector + " {")
    assert at != -1, f"livecalc.css lost the rule for {selector!r}"
    end = css.index("}", at)
    return css[at:end + 1]


def test_the_module_is_calc_fences_only():
    """The inline `:=` layer is gone from the module: no text mutation, no
    session fallback, no autofill, and the pre-gate is an exported fence test."""
    with open(os.path.join(STATIC, "live-calc.js"), encoding="utf-8") as fh:
        js = fh.read()
    assert "export function hasCalcSyntax" in js
    for gone in ("execCommand", "sessionStorage", "autofill", "result_start",
                 "fillSpan", "pushCalcMarks", "paintCalcHot", "auto-fill"):
        assert gone not in js, f"the inline-calc era name {gone!r} must be gone from live-calc.js"
    assert "const PREVIEW_SPAN_LIMIT = 200" in js, (
        "the truncation footer must keep mirroring build.PREVIEW_SPAN_LIMIT"
    )
    assert js.count("panel.appendChild(") == 1, (
        "only the rows track may be appended to the results panel"
    )
    assert "panel.appendChild(rowsBox)" in js
    assert "area.value = " not in js, (
        "the panel must never write the textarea -- it is read-only to it now"
    )
    assert "innerHTML" not in js
    assert "requestAnimationFrame" in js, (
        "the drag must re-measure rows after the browser reflows"
    )
    assert "observe(box)" in js and "observe(column)" in js, (
        "the ResizeObserver must watch both the box and the calc column"
    )
