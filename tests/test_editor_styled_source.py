"""Styled source behind the body textarea (design D11, slices W7a and W7b).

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
const { tokenize, mountHighlight, setKnownIds } = highlight;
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
  // Overlapping/unsorted ranges must merge, not repeat a slice (the byte
  // invariant: every character exactly once).
  const over = 'x `abc` y';
  const ov = tokenize(over, { text: over, ranges: [{ start: 4, end: 6 }, { start: 3, end: 5 }] });
  const ovBands = ov.filter((t) => t.cls.split(' ').includes('hl-calc'));
  results.bandOverlap = {
    text: join(ovBands),
    matches: join(ovBands) === 'abc',
    roundTrip: join(ov) === over,
  };
  // A calc inside a heading keeps the heading's classes on the same span.
  const headed = '# a `V := 1 V` b';
  const hstart = headed.indexOf('V :=');
  const hend = hstart + 'V := 1 V'.length;
  const hcalc = tokenize(headed, { text: headed, ranges: [{ start: hstart, end: hend }] })
    .filter((t) => t.cls.split(' ').includes('hl-calc'));
  results.bandHeading = hcalc.map((t) => t.cls);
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

// -- a width change rebuilds (the copy's padding/wrap depend on it)
{
  const area = areaWith('wrap me');
  mountHighlight(area);
  const first = marker(area);
  area.clientWidth = 260;
  area.offsetWidth = 260;
  area._refdesHighlight.render(false);
  results.widthRebuild = marker(area) !== first;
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

// -- W7b: refs, links, Navi markers, fences, dividers, list/quote markers
{
  const text = '## Title\n'
    + '- a list *item*\n'
    + '1. numbered\n'
    + '> quoted **strong**\n'
    + '---\n'
    + 'See [[REQ-1]] and [[GONE-9]] and [[CMP-1@k1]] and [[fig:curve]].\n'
    + 'A [link](https://example.test/x) here.\n'
    + '<!--navi: remember the cap--> and `<!--navi: not live-->` code.\n'
    + '```js\n'
    + 'const x = [[NOPE-1]]; **not bold**\n'
    + '```\n'
    + '~~~\n'
    + 'must not be *italic*\n'
    + '~~~\n';
  const known = new Set(['REQ-1', 'CMP-1', 'k1']);
  const list = tokenize(text, null, known);
  results.w7bRoundTrip = join(list) === text;
  results.w7b = list.map((t) => ({ text: t.text, cls: t.cls }));
  results.w7bClasses = classes(list);
  // Before the id set loads, nothing is unknown.
  results.w7bUnloaded = tokenize('[[X-1]]').some((t) => t.cls.split(' ').includes('hl-ref-bad'));
}

// -- W7b: a loaded id set redraws, and a new id clears the warning
{
  const area = areaWith('[[REQ-1]] [[GONE-1]]');
  mountHighlight(area);
  const before = marker(area);
  const hadBad = () => innerOf(area).children
    .some((n) => (n.className || '').split(/\s+/).includes('hl-ref-bad'));
  results.idSetBefore = hadBad();
  setKnownIds(['REQ-1']);
  results.idSetRedraw = marker(area) !== before;
  const byText = (want) => innerOf(area).children.find((n) => n.textContent === want);
  results.idSet = {
    knownRef: byText('REQ-1') ? byText('REQ-1').className : null,
    unknownRef: byText('GONE-1') ? byText('GONE-1').className : null,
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
    assert results["bandOverlap"]["matches"] is True, (
        "overlapping or unsorted calc ranges must merge, not repeat a slice: "
        + repr(results["bandOverlap"])
    )
    assert results["bandOverlap"]["roundTrip"] is True, results["bandOverlap"]
    assert results["bandHeading"] and all(
        "hl-head" in cls.split() and "hl-calc" in cls.split()
        for cls in results["bandHeading"]
    ), (
        "a calc band inside a heading must keep the heading's classes: "
        + repr(results["bandHeading"])
    )

    mount = results["mount"]
    assert mount["wrapped"] is True and mount["text"] == "one **two**", mount
    assert mount["copyAria"] == "true", (
        "the highlighted copy is decorative and must be aria-hidden: " + repr(mount)
    )
    assert results["cacheSame"] is True, "the same text and width must not rebuild the copy"
    assert results["widthRebuild"] is True, "a width change must rebuild the copy"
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

    # W7b: every remaining D11 token class, over one fixture, byte-identical.
    assert results["w7bRoundTrip"] is True, "the W7b fixture must round-trip"
    for cls in (
        "hl-ref", "hl-ref-bad", "hl-link", "hl-navi", "hl-fence",
        "hl-codeblk", "hl-hr", "hl-li", "hl-qmk", "hl-quote",
    ):
        assert cls in results["w7bClasses"], f"missing W7b token class {cls}: {results['w7bClasses']}"

    def tok(text):
        return [t for t in results["w7b"] if t["text"] == text]

    req = tok("REQ-1")
    assert req and "hl-ref" in req[0]["cls"].split() and "hl-ref-bad" not in req[0]["cls"].split(), (
        "a known [[REF]] is blue, not red: " + repr(req)
    )
    gone = tok("GONE-9")
    assert gone and "hl-ref-bad" in gone[0]["cls"].split(), (
        "an unknown [[REF]] carries the red wavy class: " + repr(gone)
    )
    composite = tok("CMP-1@k1")
    assert composite and "hl-ref-bad" not in composite[0]["cls"].split(), (
        "a composite DISPLAY-ID@key target resolves by its key half: " + repr(composite)
    )
    fig = tok("fig:curve")
    assert fig and "hl-ref-bad" not in fig[0]["cls"].split(), (
        "a namespace reference (fig:) is not an item id and is never red: " + repr(fig)
    )
    link = tok("link")
    assert link and "hl-link" in link[0]["cls"].split(), "(text) is a link: " + repr(link)
    navi = tok("<!--navi: remember the cap-->")
    assert navi and "hl-navi" in navi[0]["cls"].split(), (
        "a Navi marker sits in an amber band: " + repr(navi)
    )
    code_navi = tok("<!--navi: not live-->")
    assert code_navi and code_navi[0]["cls"] == "hl-code", (
        "a Navi marker inside a code span stays code: " + repr(code_navi)
    )
    assert tok("---") and "hl-hr" in tok("---")[0]["cls"].split(), "--- is a divider"
    assert tok("- ") and "hl-li" in tok("- ")[0]["cls"].split(), "a list marker is blue"
    assert tok("1. ") and "hl-li" in tok("1. ")[0]["cls"].split(), "a numbered marker is blue"
    assert tok("> ") and "hl-qmk" in tok("> ")[0]["cls"].split(), "a quote marker is blue"
    strong = tok("strong")
    assert strong and "hl-bold" in strong[0]["cls"].split() and "hl-quote" in strong[0]["cls"].split(), (
        "quote text carries the quote class and keeps inline styling: " + repr(strong)
    )
    fenced = tok("const x = [[NOPE-1]]; **not bold**")
    assert fenced and fenced[0]["cls"] == "hl-codeblk", (
        "fenced code is one band with no inline styling inside: " + repr(fenced)
    )
    tilde = tok("must not be *italic*")
    assert tilde and tilde[0]["cls"] == "hl-codeblk", (
        "~~~ fences work like ``` fences: " + repr(tilde)
    )
    assert results["w7bUnloaded"] is False, (
        "until the id list has loaded, no reference is marked unknown"
    )

    # The id set is a redraw trigger, and it decides the ref colour.
    assert results["idSetBefore"] is False, "no id set yet: nothing is red"
    assert results["idSetRedraw"] is True, "a loaded id set must redraw the copy"
    id_set = results["idSet"]
    assert id_set["knownRef"] and "hl-ref-bad" not in id_set["knownRef"].split(), id_set
    assert id_set["unknownRef"] and "hl-ref-bad" in id_set["unknownRef"].split(), id_set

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
    # BOTH body mounts must place the layer wrapper: the D10 calc-column
    # branch (source.appendChild) and the plain fallback (body.appendChild).
    # A single substring check left the default branch unpinned.
    assert item.count("bodyArea._refdesLayer || bodyArea") == 2
    assert "source.appendChild(bodyArea._refdesLayer || bodyArea);" in item
    assert "body.appendChild(bodyArea._refdesLayer || bodyArea);" in item
    assert "el('pre', 'body-text'" in item

    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    assert 'href="/edit/static/style.css"' in html
    assert html.index('href="/edit/static/highlight.css"') > html.index('href="/edit/static/style.css"')
    assert 'href="/edit/static/refs.css"' in html
    assert html.index('href="/edit/static/refs.css"') > html.index('href="/edit/static/style.css"')
    assert html.index('href="/edit/static/refs.css"') > html.index('href="/edit/static/highlight.css"'), (
        "refs.css paints the W7b classes and must load after highlight.css"
    )

    with open(os.path.join(STATIC, "live-calc.js"), encoding="utf-8") as fh:
        calc = fh.read()
    assert "function spanDocOffsets(" in calc
    assert "_refdesHighlight" in calc
    assert "setCalcMarks(" in calc
    assert calc.count("pushCalcMarks()") >= 4, (
        "the definition plus bands pushed on a response, on a fill, and a Case-B splice"
    )
