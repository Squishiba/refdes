"""The live calc results column beside the body (design D10, slice W6).

Same posture as ``test_editor_live_calc.py``: no browser, the REAL served
modules under node with a small DOM stub. Two layers are covered:

- the placement/mapping helpers ``live-calc.js`` exports: the four row kinds
  the real three-status server rows map onto, the one-line summary, the D10
  width clamp, and the stacked row tops (a wrapped span ends on its last
  visual line; two spans on one line stack);
- the controller mounted the way ``item.js`` mounts it: the empty-state hint
  and summary, the show/hide toggle's localStorage persistence, and the
  default column width the body box gets.

Row *pixel* positions are measured in a real browser (the wrap mirror needs
layout); this harness pins the algorithm they ride on.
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

const TEXT = 'A wrapped calc `V_long := 3.3 V * 1.2 A | W = 3.96 W`'
  + '\ntwo `V1 := 2 V * 2 = 4 V` and `V2 := 3 V * 2 = 6 V`';

// ---------- storage stubs
const sessionStore = new Map();
globalThis.sessionStorage = {
  getItem: (k) => (sessionStore.has(k) ? sessionStore.get(k) : null),
  setItem: (k, v) => sessionStore.set(k, String(v)),
  removeItem: (k) => sessionStore.delete(k),
};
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
  getBoundingClientRect() { return this.rect; }
  getClientRects() {
    // The test presets a wrapped/last-rect table by the mirror marker's row.
    const table = globalThis.__rowRects || {};
    const key = this.dataset.calcRow;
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

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createElementNS: (ns, tag) => new FakeNode(tag),
  createTextNode: (text) => ({ nodeType: 3, textContent: String(text), _parent: null }),
  querySelector: (sel) => (sel.includes('refdes-token') ? { content: 'tok' } : null),
  activeElement: null,
  body: new FakeNode('body'),
  addEventListener: () => {},
  removeEventListener: () => {},
};
globalThis.window = { addEventListener: () => {}, removeEventListener: () => {}, dispatchEvent: () => false };
globalThis.__cs = {
  font: '13px monospace', fontFamily: 'monospace', fontSize: '13px',
  lineHeight: '20px', letterSpacing: 'normal', tabSize: '4',
  paddingTop: '8px', paddingRight: '8px', paddingBottom: '8px', paddingLeft: '8px',
};
globalThis.getComputedStyle = () => globalThis.__cs;

const flushMicro = async () => { for (let i = 0; i < 40; i += 1) await Promise.resolve(); };

// A style mutation on the textarea is how fontsetting.js applies a font
// change (it writes --refdes-editor-* inline): the controller observes it so
// the rows re-place. The fake records the observer so the test can fire it.
const observers = [];
globalThis.MutationObserver = class {
  constructor(cb) { this.cb = cb; this.disconnected = false; observers.push(this); }
  observe(node, opts) { this.node = node; this.opts = opts; }
  disconnect() { this.disconnected = true; }
  fire() { this.cb([]); }
};

// ---------- fetch: /calc resolves with the fixture rows on demand
let nextPayload = { revision: 'rev-0', spans: [] };
globalThis.fetch = async (path, init) => {
  if (path.includes('/calc')) {
    return { ok: true, status: 200, statusText: 'OK', json: async () => nextPayload };
  }
  return { ok: true, status: 200, statusText: 'OK', json: async () => ({}) };
};

const mod = await import(url('live-calc.js'));
const { createLiveCalc, statusKind, summaryText, defaultColumnWidth,
  clampColumnWidth, stackRowTops, spanEndTop } = mod;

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
    stale: statusKind({ status: 'stale' }),
    error: statusKind({ status: 'error', message: 'inline calc V: unknown name x' }),
    notStored: statusKind({ status: 'error', message: "inline calc V: stored result missing; write '= <quantity>'" }),
  };
  results.summary = {
    none: summaryText([]),
    one: summaryText([{ status: 'ok' }]),
    plural: summaryText([{ status: 'ok' }, { status: 'stale' }, { status: 'ok' }, { status: 'stale' }]),
    errors: summaryText([{ status: 'ok' }, { status: 'error', message: 'bad' }, { status: 'error', message: 'bad' }]),
    notStored: summaryText([{ status: 'error', message: 'stored result missing; write ...' }]),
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
    // a wrapped calc ends on its last line (20); two calcs on the next line
    // share that line's top (40) and stack by row height.
    stacked: stackRowTops([20, 40, 40], [20, 20, 20]),
    overlap: stackRowTops([0, 0], [20, 24]),
  };
}

// -- empty state + summary, then the rows mount beside the body
{
  const area = areaWith('No calc marker here.');
  const ctrl = controller();
  const { box } = mount(ctrl, area);
  ctrl.attach(area); // open flush: pre-gate fires no request, clears to empty
  await flushMicro();
  const hint = find(ctrl.empty, 'live-calc-hint');
  const title = find(ctrl.head, 'live-calc-strip-title');
  results.empty = {
    emptyShown: ctrl.empty.hidden === false,
    panelHidden: ctrl.node.hidden === true,
    summary: find(ctrl.head, 'live-calc-summary').textContent,
    defaultWidth: box.style.getPropertyValue('--livecalc-width'),
    hintCode: Boolean(hint && hint.children.some((c) => c.tagName === 'CODE')),
    stripIcon: Boolean(title && title.children.some((c) => c.tagName === 'SVG')),
  };
  ctrl.destroy();
}

// -- a wrapped calc line plus two calcs on one line: real controller row
//    placement (the mirror's last-rect tops feed the stack)
{
  const area = areaWith(TEXT);
  const ctrl = controller();
  const { box } = mount(ctrl, area);
  ctrl.attach(area);
  const l0 = TEXT.split('\n')[0];
  const l1 = TEXT.split('\n')[1];
  const mark = (lineIndex, lineText, needle) => {
    const at = lineText.indexOf(needle);
    return { line: lineIndex, start: at, end: at + needle.length };
  };
  const spanLong = { ...mark(0, l0, '`V_long := 3.3 V * 1.2 A | W = 3.96 W`'), name: 'V_long', status: 'ok', computed: '3.96 W', message: '' };
  const span1 = { ...mark(1, l1, '`V1 := 2 V * 2 = 4 V`'), name: 'V1', status: 'stale', computed: '4 V', message: 'inline calc V1: stored result says 5 V' };
  span1.result_start = l1.indexOf('4 V');
  span1.result_end = span1.result_start + 3;
  const span2 = { ...mark(1, l1, '`V2 := 3 V * 2 = 6 V`'), name: 'V2', status: 'stale', computed: '6 V', message: 'inline calc V2: stored result says 7 V' };
  span2.result_start = l1.indexOf('6 V');
  span2.result_end = span2.result_start + 3;
  // The mirror returns the VISUAL rects: row 0 wraps onto a second line, rows
  // 1 and 2 share the next line.
  globalThis.__rowRects = {
    0: [{ top: 0 }, { top: 20 }],
    1: [{ top: 40 }],
    2: [{ top: 40 }],
  };
  nextPayload = { revision: 'rev-0', spans: [spanLong, span1, span2] };
  area.dispatch('focus'); // the focus flush is the trigger
  await flushMicro();
  const rowEls = findAll(ctrl.node, 'live-calc-row');
  results.rows = {
    count: rowEls.length,
    tops: rowEls.map((r) => r.style.top),
    heights: rowEls.map((r) => r.offsetHeight),
    kinds: rowEls.map((r) => r.className),
    summary: find(ctrl.head, 'live-calc-summary').textContent,
    emptyHidden: ctrl.empty.hidden === true,
    fills: findAll(ctrl.node, 'live-calc-fill').length,
    staleDelta: findAll(ctrl.node, 'live-calc-delta').length,
    defaultWidth: box.style.getPropertyValue('--livecalc-width'),
  };
  // A font change rewraps the text: the style mutation must re-place the rows.
  const observer = observers.find((o) => o.node === area && !o.disconnected);
  globalThis.__cs = Object.assign({}, globalThis.__cs, { font: '20px monospace', fontSize: '20px', lineHeight: '30px' });
  globalThis.__rowRects = { 0: [{ top: 0 }, { top: 20 }], 1: [{ top: 80 }], 2: [{ top: 100 }] };
  if (observer) observer.fire();
  results.fontChange = {
    observed: Boolean(observer),
    attributes: observer ? observer.opts.attributes === true : false,
    tops: findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top),
    fonts: findAll(ctrl.node, 'live-calc-row').map((r) => r.style.font),
  };
  const rowsTrack = find(ctrl.node, 'live-calc-rows');
  const topsBefore = findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top);
  area.value += ' x';
  area.dispatch('input'); // schedule + recompute: freeze, do not hide
  const frozenTops = findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top);
  const visibleWhileStale = rowsTrack.style.visibility || 'visible';
  area.scrollTop = 40;
  area.dispatch('scroll'); // scroll sync must run while frozen
  const scrollTransform = rowsTrack.style.transform;
  // The response lands on the next flush and re-places the frozen rows.
  globalThis.__rowRects = { 0: [{ top: 60 }], 1: [{ top: 120 }], 2: [{ top: 140 }] };
  area.dispatch('focus');
  await flushMicro();
  const topsAfter = findAll(ctrl.node, 'live-calc-row').map((r) => r.style.top);
  results.stalePlacement = { topsBefore, frozenTops, visibleWhileStale, scrollTransform, topsAfter };
  globalThis.__rowRects = null;
  ctrl.destroy();
}

// -- the show/hide toggle persists the author's choice in localStorage
{
  const area = areaWith('nothing');
  const ctrl = controller();
  mount(ctrl, area);
  ctrl.attach(area);
  await flushMicro();
  const button = find(ctrl.head, 'live-calc-show');
  const before = button.textContent;
  button.click();
  const after = button.textContent;
  const stored = globalThis.localStorage.getItem('refdes.live-calc.column');
  const box1 = document.body; // not used; the box is the mount's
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
    assert sk == {"ok": "ok", "stale": "stale", "error": "error", "notStored": "new"}, (
        "the four D10 row kinds must map from the real server statuses: a "
        "'stored result missing' error is the blue not-stored row, every other "
        f"error stays red ({sk})"
    )

    summary = results["summary"]
    assert summary["none"] == "none yet", summary
    assert summary["one"] == "1 result", summary
    assert summary["plural"] == "4 results · 2 stale", (
        "the strip summary must read like D10's '4 results · 1 stale': " + repr(summary["plural"])
    )
    assert summary["errors"] == "3 results · 2 errors", summary
    assert summary["notStored"] == "1 result", (
        "a not-stored-yet row is a to-do, not an error: it must not inflate the "
        "error count (" + repr(summary["notStored"]) + ")"
    )

    widths = results["widths"]
    assert widths["small"] == 230 and widths["mid"] == 336 and widths["large"] == 340, (
        f"default width must be clamp(230, 42%, 340): {widths}"
    )
    assert widths["clampLow"] == 200 and widths["clampHigh"] == 480 and widths["clampMid"] == 300, (
        f"the divider must clamp between 200px and 60% of the box: {widths}"
    )

    tops = results["tops"]
    assert tops["wrapped"] == 20 and tops["single"] == 7 and tops["empty"] == 0, (
        "a wrapped span must be placed on its LAST visual line: " + repr(tops)
    )
    assert tops["stacked"] == [20, 40, 60], (
        "two calcs on one visual line must stack by row height, not overlap: "
        + repr(tops["stacked"])
    )
    assert tops["overlap"] == [0, 20], tops

    empty = results["empty"]
    assert empty["emptyShown"] is True and empty["panelHidden"] is True, (
        "an item with no calcs must show the empty-state hint while the rows "
        f"panel stays hidden: {empty}"
    )
    assert empty["summary"] == "none yet", empty
    assert empty["defaultWidth"] == "336px", (
        f"the body box must get the D10 default width: {empty}"
    )
    assert empty["hintCode"] is True, "the empty hint's example must be a <code> element"
    assert empty["stripIcon"] is True, "the strip title must carry the calculator icon (D10)"

    rows = results["rows"]
    assert rows["count"] == 3, rows
    assert rows["tops"] == ["20px", "40px", "60px"], (
        "rows must sit level with the visual line their span ends on, and stack "
        f"when they would overlap: {rows['tops']}"
    )
    # D10: overlapping rows stack DOWN, so the second same-line row starts at
    # least the first row's own rendered height below it.
    assert int(rows["tops"][2][:-2]) >= int(rows["tops"][1][:-2]) + rows["heights"][1], (
        f"same-line rows overlap instead of stacking by the row height: {rows}"
    )
    fc = results["fontChange"]
    assert fc["observed"] is True and fc["attributes"] is True, (
        f"a font change (an inline style mutation on the textarea) must re-place "
        f"the rows: no style observer was wired ({fc})"
    )
    assert fc["tops"] != rows["tops"], (
        "the style observer fired but the rows kept their old positions: " + repr(fc)
    )
    assert fc["fonts"] and all(f == "20px monospace" for f in fc["fonts"]), (
        "rows must follow the body font after a font change: " + repr(fc["fonts"])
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
    assert stale["topsAfter"] != stale["frozenTops"], (
        "the response must re-place the frozen rows: " + repr(stale)
    )
    assert rows["summary"] == "3 results · 2 stale", rows
    assert rows["emptyHidden"] is True, "the empty hint stayed up while rows rendered"
    assert rows["fills"] == 2, "both stale rows with a result pair must arm Fill"
    assert rows["staleDelta"] == 2, "amber rows must say '≠ stored'"
    assert any("live-calc-ok" in c for c in rows["kinds"]), rows["kinds"]
    assert any("live-calc-stale" in c for c in rows["kinds"]), rows["kinds"]

    toggle = results["toggle"]
    assert toggle["before"] == "Hide" and toggle["after"] == "Show", (
        f"the show/hide toggle must flip its label: {toggle}"
    )
    assert toggle["stored"] == "off", "the column toggle must persist to localStorage"
    assert toggle["reloadHidden"] is True and toggle["reloadText"] == "Show", (
        "a rebuilt controller must restore the hidden column: " + repr(toggle)
    )


def test_the_column_respects_the_hidden_attribute():
    """The panel is hidden with the `hidden` attribute; `display:flex` in
    livecalc.css is an author rule and would otherwise beat the UA `[hidden]`
    rule, leaking the rows track and autofill footer into the empty state."""
    with open(os.path.join(STATIC, "livecalc.css"), encoding="utf-8") as fh:
        css = fh.read()
    assert ".body-box .live-calc[hidden]" in css and "display: none" in css, (
        "livecalc.css must re-assert [hidden] after its .body-box .live-calc "
        "display:flex rule"
    )


def test_the_rows_track_owns_the_whole_column():
    """The results track must span the textarea's full height: nothing
    flex:none may share its column. The autofill control lives in the strip
    and the notes under the body box, not appended to the panel."""
    with open(os.path.join(STATIC, "live-calc.js"), encoding="utf-8") as fh:
        js = fh.read()
    assert js.count("panel.appendChild(") == 1, (
        "only the rows track may be appended to the results panel"
    )
    assert "panel.appendChild(rowsBox)" in js
    for stray in ("panel.appendChild(header)", "panel.appendChild(footer)",
                  "panel.appendChild(undoWarn)", "panel.appendChild(sessionOff)"):
        assert stray not in js, f"a fixed footer still shares the column: {stray}"
    with open(os.path.join(STATIC, "item.js"), encoding="utf-8") as fh:
        item = fh.read()
    assert "body.appendChild(liveCalc.notes)" in item, (
        "the notes must be mounted under the body box, not inside the column"
    )
