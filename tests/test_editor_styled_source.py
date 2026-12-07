"""Styled source behind the body textarea (design D11, slice W7a).

Same posture as the other served-editor harnesses: the REAL modules under
node with a small DOM stub, no browser. Three layers are covered:

- the pure tokeniser (``tokenize``): every input character is emitted once
  (joining the spans gives the text back), bold/italic/strike, inline code,
  headings, nesting and unterminated markers, and the calc bands drawn
  exactly where the /calc response's document offsets fall;
- the mount around the textarea: the layer wraps it, the copy's text tracks
  the value, a redraw is skipped for the same text and width and rebuilt on
  every way the value changes (typing, a format-bar splice, a Fill, a
  discard re-render);
- the live-calc hook: a response's spans arrive as document offsets in the
  copy, and none are drawn once the text has moved past the snapshot.

Pixel coincidence (the glyphs, the wraps and the W6 row levels) is measured
in a real browser; this harness pins the text and the wiring.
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

// ---------- storage stubs (drafts.js / live-calc.js / fontsetting.js)
const store = new Map();
const storage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: (k) => store.delete(k),
};
globalThis.sessionStorage = storage;
globalThis.localStorage = storage;

// ---------- fake DOM (only what the layer and the tokeniser touch)
class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.parentNode = null;
    this.className = '';
    this._text = '';
    this.style = {
      _props: {},
      setProperty(name, value) { this._props[name] = String(value); },
      getPropertyValue(name) { return this._props[name] || ''; },
    };
    this.dataset = {};
    this.attrs = {};
    this.listeners = {};
    this.value = '';
    this.scrollTop = 0;
    this.scrollLeft = 0;
    this.clientWidth = 0;
    this.offsetWidth = 0;
    this.offsetHeight = 20;
    this.rect = { top: 0, left: 0, right: 400, bottom: 300, width: 400, height: 300 };
  }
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
  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  dispatch(type, event = {}) {
    const detail = Object.assign({ type, target: this, preventDefault() {} }, event);
    for (const fn of (this.listeners[type] || []).slice()) fn(detail);
  }
  getBoundingClientRect() { return this.rect; }
  getClientRects() { return [this.rect]; }
  focus() {}
  setSelectionRange(s, e) { this.selectionStart = s; this.selectionEnd = e; }
}

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createElementNS: (ns, tag) => new FakeNode(tag),
  createTextNode: (text) => ({ nodeType: 3, textContent: String(text), _parent: null, parentNode: null }),
  querySelector: (sel) => (String(sel).includes('refdes-token') ? { content: 'tok' } : null),
  activeElement: null,
  body: new FakeNode('body'),
  addEventListener: () => {},
  removeEventListener: () => {},
  execCommand: () => false,
};
globalThis.window = {
  addEventListener: () => {}, removeEventListener: () => {}, dispatchEvent: () => false,
};
globalThis.getComputedStyle = (node) => Object.assign({
  fontFamily: 'monospace', fontSize: '12px', fontWeight: '400', fontStyle: 'normal',
  lineHeight: '18px', letterSpacing: 'normal', tabSize: '4',
  paddingTop: '8px', paddingRight: '8px', paddingBottom: '8px', paddingLeft: '8px',
  borderTopWidth: '0px', borderRightWidth: '0px', borderBottomWidth: '0px', borderLeftWidth: '0px',
}, node && node.__cs ? node.__cs : {});
globalThis.MutationObserver = class {
  constructor(cb) { this.cb = cb; }
  observe() { globalThis.__styleObserver = this; }
  disconnect() { this.gone = true; }
};
globalThis.ResizeObserver = class {
  constructor(cb) { this.cb = cb; }
  observe() { globalThis.__resizeObserver = this; }
  disconnect() { this.gone = true; }
};
globalThis.CustomEvent = class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } };

// live-calc.js's one response route
let nextPayload = { revision: 'rev-0', spans: [] };
globalThis.fetch = async (path) => ({
  ok: true, status: 200, statusText: 'OK',
  json: async () => (String(path).includes('/calc') ? nextPayload : {}),
});
const flush = async () => { for (let i = 0; i < 60; i += 1) await Promise.resolve(); };

const highlight = await import(url('highlight.js'));
const { tokenize, mountHighlight } = highlight;
const live = await import(url('live-calc.js'));
const { createLiveCalc } = live;

const join = (list) => list.map((t) => t.text).join('');
const classes = (list) => [...new Set(list.flatMap((t) => t.cls.split(/\s+/).filter(Boolean)))].sort();

function areaWith(value) {
  const area = new FakeNode('textarea');
  area.value = value;
  area.clientWidth = 400;
  area.offsetWidth = 400;
  area.style.transform = '';
  return area;
}
const innerOf = (area) => area._refdesLayer._refdesInner;
const marker = (area) => innerOf(area).firstChild;

const results = {};

// -- the tokeniser: round-trip and every W7a class
{
  const text = '# Heading **bold** text\n'
    + 'plain *italic* and ~~gone~~ and `code := 1 V`\n'
    + 'a `x ** y := z` code span and **bold `code` tail**\n'
    + 'no close **open and *hung';
  const list = tokenize(text);
  results.roundTrip = join(list) === text;
  results.classes = classes(list);
  // bold inside a heading: the heading class must reach the bold words too
  const heading = tokenize('# a **b** c');
  results.heading = heading.map((t) => ({ text: t.text, cls: t.cls }));
  // code containing the markers stays one code token (no bold, no calc parse)
  const coded = tokenize('`a ** b := c`');
  results.code = coded.map((t) => ({ text: t.text, cls: t.cls }));
  // an unterminated marker is ordinary text, never a half-open token
  results.unterminated = tokenize('**bold');
  // a heading keeps the same size -- the class is a colour/weight, not a span
  results.headingClasses = classes(tokenize('## x'));
}

// -- calc bands land exactly on the handed offsets, and nowhere when stale
{
  const text = 'before `V := 2 V * 2 | V = 4 V` after';
  const start = text.indexOf('V :=');
  const end = start + 'V := 2 V * 2 | V = 4 V'.length;
  const whole = tokenize(text, { text, ranges: [{ start, end }] });
  const bands = whole.filter((t) => t.cls.split(' ').includes('hl-calc'));
  results.bandWhole = { text: bands.map((t) => t.text).join(''), matches: join(bands) === text.slice(start, end) };
  const part = tokenize(text, { text, ranges: [{ start: start + 4, end: start + 9 }] });
  const parts = part.filter((t) => t.cls.split(' ').includes('hl-calc'));
  results.bandPart = { text: join(parts), matches: join(parts) === text.slice(start + 4, start + 9) };
  const stale = tokenize(text, { text: text + 'x', ranges: [{ start, end }] });
  results.bandStale = stale.some((t) => t.cls.split(' ').includes('hl-calc'));
  results.bandRoundTrip = join(whole) === text && join(part) === text;
}

// -- the mount: layer, cache, and a rebuild on every value change
{
  const area = areaWith('one **two**');
  const ctrl = mountHighlight(area);
  results.mount = {
    wrapped: area.parentNode && (area.parentNode.className || '').split(/\s+/).includes('hl-layer'),
    copyAria: area.parentNode && area.parentNode.children[0].getAttribute('aria-hidden'),
    text: innerOf(area).textContent,
  };
  const first = marker(area);
  ctrl.render(false); // same text and width: keep the nodes
  results.cacheSame = marker(area) === first;
  area.value = 'typing a **new** line';
  area.dispatch('input');
  results.typing = marker(area) !== first && innerOf(area).textContent === area.value;
  const afterType = marker(area);
  // formatbar Case B: splice .value, then one synthetic input event
  area.value = area.value + ' **inserted**';
  area.dispatch('input');
  results.formatbar = marker(area) !== afterType;
  const afterBar = marker(area);
  // Fill / a live-calc splice: .value moves and the hook clears the bands
  area.value = area.value.replace('inserted', 'filled');
  ctrl.setCalcMarks(null);
  results.fill = marker(area) !== afterBar;
  const afterFill = marker(area);
  // Discard: the shell re-renders with the stored text (no input event)
  area.value = 'one **two**';
  mountHighlight(area); // carried-over node re-adopts its layer
  results.discard = marker(area) !== afterFill && innerOf(area).textContent === area.value;
  results.carriedLayer = area._refdesLayer === area.parentNode;
  ctrl.detach();
}

// -- the live-calc hook: a response's offsets become bands; a moved text clears them
{
  const text = 'a `V := 2 V * 2 | V = 4 V` b';
  const area = areaWith(text);
  mountHighlight(area);
  const calc = createLiveCalc('DEC-HL', {
    getRevision: () => 'rev-0', isSaving: () => false, getFields: () => ({}),
  });
  const box = new FakeNode('div');
  box.className = 'body-box';
  const source = new FakeNode('div');
  const column = new FakeNode('div');
  calc.bindLayout({ box, source, column, area });
  calc.attach(area);
  const start = text.indexOf('V :=');
  const end = start + 'V := 2 V * 2 | V = 4 V'.length;
  nextPayload = {
    revision: 'rev-0',
    spans: [{ line: 0, start, end, name: 'V', status: 'ok', computed: '4 V', message: '' }],
  };
  area.dispatch('focus');
  await flush();
  const band = innerOf(area).children.length
    ? innerOf(area).textContent.slice(0)
    : '';
  const hasBand = innerOf(area).children
    .flatMap(function walk(n) { return [n].concat((n.children || []).flatMap(walk)); })
    .some((n) => (n.className || '').split(/\s+/).includes('hl-calc'));
  results.hookBand = {
    drawn: hasBand,
    textKept: innerOf(area).textContent === text,
    bandText: (function () {
      const found = innerOf(area).children
        .flatMap(function walk(n) { return [n].concat((n.children || []).flatMap(walk)); })
        .filter((n) => (n.className || '').split(/\s+/).includes('hl-calc'));
      return found.map((n) => n.textContent).join('');
    })(),
    expected: text.slice(start, end),
  };
  // Typing past the snapshot: no response for the new text yet, so no bands.
  area.value = text + 'x';
  area.dispatch('input');
  const stillBand = innerOf(area).children
    .flatMap(function walk(n) { return [n].concat((n.children || []).flatMap(walk)); })
    .some((n) => (n.className || '').split(/\s+/).includes('hl-calc'));
  results.hookStale = stillBand;
  calc.destroy();
}

// -- a read-only body stays a <pre>: createEditor offers no body control, so
//    mountHighlight is never reached for it
{
  const { createEditor } = await import(url('editor.js'));
  const editor = createEditor(
    {
      id: 'RO-1', revision: 'r0',
      edit: { editable: false, reason: 'read only', fields: {}, body: {} },
      fields: {}, links: { outgoing: {}, incoming: {} },
    },
    'RO-1', () => {}, () => {},
  );
  results.readOnly = {
    bodyControlIsNull: editor.bodyControl('body', null) === null,
    hasLayer: String(editor.node.textContent || '').length > 0
      && editor.node.children.some((c) => (c.className || '').split(/\s+/).includes('hl-layer')),
  };
}

console.log(JSON.stringify(results));
"""


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_styled_source_tokeniser_and_layer(tmp_path):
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
    assert proc.returncode == 0, f"node harness failed:\n{proc.stderr}"
    results = json.loads(proc.stdout.strip().splitlines()[-1])

    assert results["roundTrip"] is True, (
        "every input character must be emitted exactly once: the token text "
        "must join back to the textarea value"
    )
    for cls in ("hl-bold", "hl-italic", "hl-strike", "hl-code", "hl-head"):
        assert cls in results["classes"], f"missing W7a token class {cls}: {results['classes']}"

    heading = results["heading"]
    heading_text = "".join(t["text"] for t in heading)
    assert heading_text == "# a **b** c", heading
    bold_in_heading = [t for t in heading if "hl-bold" in t["cls"].split()]
    assert bold_in_heading and all("hl-head" in t["cls"].split() for t in bold_in_heading), (
        "bold inside a heading must carry both classes, so it stays dark blue: "
        + repr(heading)
    )

    code = results["code"]
    code_text = "".join(t["text"] for t in code)
    assert code_text == "`a ** b := c`", code
    body = [t for t in code if t["text"] == "a ** b := c"]
    assert body and body[0]["cls"] == "hl-code", (
        "inline code is consumed whole: ** and := inside it must not tokenise: "
        + repr(code)
    )

    un = results["unterminated"]
    assert un == [{"text": "**bold", "cls": ""}], (
        "an unterminated marker stays ordinary text: " + repr(un)
    )

    assert results["bandWhole"]["matches"] is True, results["bandWhole"]
    assert results["bandPart"]["matches"] is True, results["bandPart"]
    assert results["bandStale"] is False, (
        "a response for different text must draw no calc bands"
    )
    assert results["bandRoundTrip"] is True

    mount = results["mount"]
    assert mount["wrapped"] is True and mount["text"] == "one **two**", mount
    assert results["cacheSame"] is True, "the same text and width must not rebuild the copy"
    assert results["typing"] is True, "typing must rebuild the copy"
    assert results["formatbar"] is True, "a format-bar splice (one input event) must rebuild"
    assert results["fill"] is True, "a Fill must rebuild (the calc hook redraws)"
    assert results["discard"] is True, "a discard re-render must rebuild the copy"
    assert results["carriedLayer"] is True, (
        "a carried-over textarea must re-adopt its existing layer, not stack a new one"
    )

    band = results["hookBand"]
    assert band["drawn"] is True, "a /calc response's span must draw its blue band"
    assert band["textKept"] is True, "the hook must not disturb the copy text"
    assert band["bandText"] == band["expected"], (
        "the band must cover exactly the offsets live-calc.js hands over: "
        f"{band['bandText']!r} != {band['expected']!r}"
    )
    assert results["hookStale"] is False, (
        "once the text moves past the response's snapshot, no bands are drawn"
    )

    read_only = results["readOnly"]
    assert read_only["bodyControlIsNull"] is True, (
        "a read-only body has no body control, so the layer is never mounted: "
        + repr(read_only)
    )
    assert read_only["hasLayer"] is False, (
        "a read-only body must stay a <pre>, with no highlight layer: "
        + repr(read_only)
    )


def test_the_styled_source_is_wired_into_the_body_only():
    """The slice's modules must actually reach the page: highlight.js is
    imported by editor.js, mounted only inside the editable bodyControl, its
    stylesheet follows style.css, and item.js appends the layer item.js's
    textarea owns. live-calc.js hands its offsets and nothing else."""
    with open(os.path.join(STATIC, "editor.js"), encoding="utf-8") as fh:
        editor = fh.read()
    assert "from './highlight.js'" in editor
    assert "mountHighlight(area);" in editor
    # the read-only early return sits before the mount (no layer on a <pre>)
    assert editor.index("if (!edit.editable)") < editor.index("mountHighlight(area);")

    with open(os.path.join(STATIC, "item.js"), encoding="utf-8") as fh:
        item = fh.read()
    assert "bodyArea._refdesLayer || bodyArea" in item
    assert "el('pre', 'body-text'" in item

    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    assert 'href="/edit/static/style.css"' in html
    assert html.index('href="/edit/static/highlight.css"') > html.index('href="/edit/static/style.css"')

    with open(os.path.join(STATIC, "live-calc.js"), encoding="utf-8") as fh:
        calc = fh.read()
    assert "function spanDocOffsets(" in calc
    assert "_refdesHighlight" in calc
    assert "setCalcMarks(" in calc
    assert calc.count("pushCalcMarks()") >= 3, (
        "bands must be pushed on a response, on a fill, and cleared with the panel"
    )
