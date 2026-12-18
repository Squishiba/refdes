"""The 1-bit pixel icons on the editor's buttons (design D13, slice W1).

Same posture as ``test_editor_links_above_body.py`` / ``test_editor_format_bar.py``:
no browser, the REAL served modules under node with a small DOM stub. The
module under test is ``icons.js`` -- the design's canonical 12x12 grids drawn
as 24 px ``<svg>`` with one 2x2 ``<rect>`` per lit cell -- plus the three
callers the slice changes: ``formatbar.js`` (icon instead of text on the
buttons that have a matching icon), ``editor.js``'s Save/Discard and
``navis-panel.js``'s toggle (icon + the text they already show).

Red before the change: ``icons.js`` did not exist and the buttons carried no
``svg.ico``; green after: every grid is 12x12 of ``.``/``#``/``o`` and equal to
the design's canonical set, the centring moves an off-centre mark to the
middle, an icon's rect count and fills match its grid, each button carries the
icon named in the mapping table (asserted by comparing its rect signature with
``icon(<expected>)``), and every icon-bearing button still has its accessible
name (aria-label and/or visible text) and, where it is icon-only, a title
tooltip.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = os.path.join(REPO_ROOT, "src", "refdes", "serve", "static")
DESIGN_ICONS = os.path.join(
    REPO_ROOT, "docs", "design", "editor-compact-layout", "icons.js"
)

NODE = shutil.which("node")
NODE_TIMEOUT_S = 120

HARNESS = r"""
const STATIC = __STATIC__;
const DESIGN_ICONS = __DESIGN__;
const url = (name) => `file://${STATIC}/${name}`;

let createElementNSCalls = 0;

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

  set className(value) { this._cls = String(value); this.attrs['class'] = String(value); }
  get className() { return this._cls || this.attrs['class'] || ''; }

  set textContent(value) { this._text = String(value); this.children = []; }
  get textContent() {
    return this.children.length
      ? this.children.map((child) => child.textContent).join('')
      : this._text;
  }

  get firstChild() { return this.children[0] || null; }

  appendChild(child) {
    child.parentNode = this;
    this.children.push(child);
    return child;
  }
  insertBefore(child, ref) {
    const at = this.children.indexOf(ref);
    child.parentNode = this;
    if (at < 0) this.children.push(child);
    else this.children.splice(at, 0, child);
    return child;
  }
  remove() {
    if (this.parentNode) this.parentNode.children = this.parentNode.children.filter((c) => c !== this);
  }
  setAttribute(name, value) {
    this.attrs[name] = String(value);
    if (name === 'class') this._cls = String(value);
  }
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
    while (cursor) { if (cursor === this) return true; cursor = cursor.parentNode; }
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
function iconChild(node) {
  return ((node && node.children) || []).find(
    (child) => child.tagName === 'SVG' && child.getAttribute('class') === 'ico'
  ) || null;
}
function iconCount(node) {
  return ((node && node.children) || []).filter(
    (child) => child.tagName === 'SVG' && child.getAttribute('class') === 'ico'
  ).length;
}
// A stable fingerprint of an icon's pixels (DOM order is row-major for both
// the real icons and a freshly built icon(name)).
function signature(svg) {
  if (!svg) return null;
  return JSON.stringify(svg.children.map(
    (r) => [r.getAttribute('x'), r.getAttribute('y'), r.getAttribute('fill')]
  ));
}

globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createElementNS: (ns, tag) => { createElementNSCalls += 1; return new FakeNode(tag); },
  createTextNode: (text) => ({ nodeType: 3, textContent: String(text), children: [] }),
  querySelector: (selector) => (selector.includes('refdes-token') ? { content: 'tok' } : null),
  activeElement: null,
  body: new FakeNode('body'),
};
globalThis.Event = class Event {
  constructor(type, init = {}) { this.type = type; Object.assign(this, init); }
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
    id: handle, handle, title: 'Placement', type: 'DEC', board: 'main',
    source_file: 'decisions.md', source_line: 1,
    fields: { title: 'Placement' }, inherited_fields: [], body: 'test body',
    links: { outgoing: {}, incoming: {} }, coverage: null, checks: [], diagnostics: [],
    page: 'items/dec-001', revision: 'rev-0',
    edit: {
      editable, file_revision: 'rev-0', fields: {}, body: { editable }, links,
    },
  };
}
const ITEMS = {
  'DEC-001': item('DEC-001', {
    satisfies: { editable: true, targets: [], target_types: ['requirement'] },
  }, true),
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

const { ICONS, center, icon } = await import(url('icons.js'));
const { renderItem } = await import(url('item.js'));
const { mountNavisPanel } = await import(url('navis-panel.js'));
const fs = await import('node:fs');
const vm = await import('node:vm');

const tick = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const results = {};

// ---- the grids: shape and alphabet, all frozen
{
  const names = Object.keys(ICONS);
  const bad = [];
  for (const name of names) {
    const grid = ICONS[name];
    if (!Array.isArray(grid) || grid.length !== 12) { bad.push([name, 'rows']); continue; }
    for (const row of grid) {
      if (typeof row !== 'string' || row.length !== 12) { bad.push([name, 'width', row]); break; }
      if ([...row].some((c) => c !== '.' && c !== '#' && c !== 'o')) { bad.push([name, 'alphabet', row]); break; }
    }
  }
  results.grids = {
    count: names.length,
    names,
    bad,
    frozenObject: Object.isFrozen(ICONS),
    frozenGrids: names.every((n) => Object.isFrozen(ICONS[n])),
  };
}

// ---- the grids are the design's canonical set, verbatim. The design file is
// window.ICONS = {...}; evaluate it in a throwaway context and compare rows.
{
  const source = fs.readFileSync(DESIGN_ICONS, 'utf8');
  const sandbox = { window: {} };
  vm.runInNewContext(source, sandbox);
  const design = sandbox.window.ICONS || {};
  const diff = [];
  const all = new Set([...Object.keys(ICONS), ...Object.keys(design)]);
  for (const name of all) {
    const mine = ICONS[name];
    const theirs = design[name];
    if (!mine || !theirs) { diff.push([name, !mine ? 'missing here' : 'missing there']); continue; }
    if (mine.length !== theirs.length || mine.some((row, i) => row !== theirs[i])) {
      diff.push([name, 'rows differ']);
    }
  }
  results.design = { keys: Object.keys(design).sort(), diff };
}

// ---- centring: a deliberately off-centre mark lands in the middle
{
  const blank = () => Array.from({ length: 12 }, () => '.'.repeat(12));
  const single = blank(); single[0] = '#' + '.'.repeat(11);
  const singleOut = center(single);
  const block = blank();
  block[0] = '##' + '.'.repeat(10);
  block[1] = '##' + '.'.repeat(10);
  const blockOut = center(block);
  const lit = [];
  blockOut.forEach((row, y) => [...row].forEach((c, x) => { if (c !== '.') lit.push([x, y]); }));
  results.center = {
    single: [singleOut[5][5], singleOut[0][0]],
    blockLit: lit,
  };
}

// ---- icon(): attributes, one rect per lit cell, fills
{
  // Measure the createElementNS calls caused by ONE icon build, not a global
  // total: the delta must equal the svg plus one rect per lit cell.
  const before = createElementNSCalls;
  const bold = icon('bold');
  const nsDelta = createElementNSCalls - before;
  const lit = ICONS.bold.join('').split('').filter((c) => c !== '.').length;
  const oName = Object.keys(ICONS).find((n) => ICONS[n].join('').includes('o'));
  const withAccent = icon(oName);
  const fills = (svg) => svg.children.map((r) => r.getAttribute('fill'));
  const rectSet = (svg) => svg.children
    .map((r) => `${r.getAttribute('x')},${r.getAttribute('y')},${r.getAttribute('fill')}`)
    .sort();
  // The expected rect set straight from the centred grid: cell (c, r) draws a
  // 2x2 rect at (2c, 2r); '#' is ink, 'o' is the accent.
  const gridRects = (name) => {
    const out = [];
    center(ICONS[name]).forEach((row, r) => [...row].forEach((cell, c) => {
      if (cell === '.') return;
      const fill = cell === '#' ? 'currentColor' : 'var(--accent)';
      out.push(`${2 * c},${2 * r},${fill}`);
    }));
    return out.sort();
  };
  results.icon = {
    nsDelta,
    bold: {
      tag: bold.tagName,
      cls: bold.getAttribute('class'),
      viewBox: bold.getAttribute('viewBox'),
      width: bold.getAttribute('width'),
      height: bold.getAttribute('height'),
      crisp: bold.getAttribute('shape-rendering'),
      hidden: bold.getAttribute('aria-hidden'),
      rects: bold.children.length,
      lit,
      geometryOk: bold.children.every((r) => r.tagName === 'RECT'
        && r.getAttribute('width') === '2' && r.getAttribute('height') === '2'
        && Number(r.getAttribute('x')) % 2 === 0 && Number(r.getAttribute('y')) % 2 === 0
        && Number(r.getAttribute('x')) >= 0 && Number(r.getAttribute('x')) < 24
        && Number(r.getAttribute('y')) >= 0 && Number(r.getAttribute('y')) < 24),
      fills: [...new Set(fills(bold))],
      positionsMatch: JSON.stringify(rectSet(bold)) === JSON.stringify(gridRects('bold')),
    },
    accent: oName,
    accentFills: [...new Set(fills(withAccent))],
    accentPositionsMatch: JSON.stringify(rectSet(withAccent)) === JSON.stringify(gridRects(oName)),
    unknown: icon('definitely-not-an-icon'),
  };
}

// ---- the format bar: icons on matching buttons, text otherwise
{
  // The mapping table from the PR/design: op -> icon name.
  const EXPECTED = {
    bold: 'bold', italic: 'italic', strike: 'strike', code: 'code',
    fence: 'codeblock', heading: 'heading', list: 'bullets', numbered: 'numbered',
    quote: 'quote', link: 'link', table: 'table', hr: 'hr',
    calc: 'calc', image: 'image', source: 'source',
  };
  results.expected = EXPECTED;
  const container = new FakeNode('div');
  await renderItem(container, 'DEC-001');
  await tick(30);
  const bar = find(container, 'format-bar');
  const buttons = findAll(bar, 'fmt-btn');
  const byOp = {};
  for (const b of buttons) {
    const op = (b.className.split(/\s+/).find((c) => c.startsWith('fmt-') && c !== 'fmt-btn') || '')
      .replace('fmt-', '');
    const svg = iconChild(b);
    byOp[op] = {
      hasIcon: Boolean(svg),
      iconCount: iconCount(b),
      expected: EXPECTED[op] || null,
      identity: EXPECTED[op] ? signature(svg) === signature(icon(EXPECTED[op])) : null,
      aria: b.getAttribute('aria-label') || '',
      title: b.getAttribute('title') || '',
      text: b.textContent,
    };
  }
  results.bar = byOp;
  const info = (node, iconName) => (node ? {
    hasIcon: Boolean(iconChild(node)),
    iconCount: iconCount(node),
    identity: signature(iconChild(node)) === signature(icon(iconName)),
    title: node.getAttribute('title') || '',
    aria: node.getAttribute('aria-label') || '',
    text: node.textContent,
    name: (node.getAttribute('aria-label') || node.textContent || '').trim(),
  } : null);
  results.save = info(find(container, 'save'), 'save');
  results.discard = info(find(container, 'discard'), 'discard');
}

// ---- the Navis toggle keeps its label, gains the plane
{
  const root = new FakeNode('div');
  mountNavisPanel(root, async () => ({ counts: { active: 0 }, navis: [] }));
  await tick(10);
  const toggle = find(root, 'navis-toggle');
  results.navis = {
    hasIcon: Boolean(iconChild(toggle)),
    iconCount: iconCount(toggle),
    identity: signature(iconChild(toggle)) === signature(icon('navis')),
    title: toggle.getAttribute('title') || '',
    aria: toggle.getAttribute('aria-label') || '',
    text: toggle.textContent,
    name: (toggle.getAttribute('aria-label') || toggle.textContent || '').trim(),
  };
}

console.log(JSON.stringify(results));
"""


def _run_harness():
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    script = script.replace("__DESIGN__", json.dumps(DESIGN_ICONS.replace(os.sep, "/")))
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


EXPECTED_ICON_NAMES = [
    "add", "bold", "bullets", "calc", "checks", "code", "codeblock", "collapse",
    "copy", "coverage", "discard", "expand", "filter", "heading", "help", "hr",
    "image", "import", "italic", "link", "links", "navis", "note", "number",
    "numbered", "preview", "quote", "review", "save", "search", "source",
    "strike", "table", "tour", "validate",
]

EXPECTED_MAP = {
    "bold": "bold", "italic": "italic", "strike": "strike", "code": "code",
    "fence": "codeblock", "heading": "heading", "list": "bullets",
    "numbered": "numbered", "quote": "quote", "link": "link", "table": "table",
    "hr": "hr", "calc": "calc", "image": "image", "source": "source",
}


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_the_pixel_icon_module_builds_crisp_centred_icons():
    r = _run_harness()

    grids = r["grids"]
    assert grids["bad"] == [], f"a grid is not 12x12 of . # o: {grids['bad']}"
    assert sorted(grids["names"]) == EXPECTED_ICON_NAMES, (
        f"the icon set changed: {sorted(grids['names'])}"
    )
    assert grids["frozenObject"] is True, "ICONS must be a frozen object"
    assert grids["frozenGrids"] is True, "each grid array must be frozen"

    design = r["design"]
    assert design["keys"] == EXPECTED_ICON_NAMES, design["keys"]
    assert design["diff"] == [], (
        f"the grids have drifted from the design's canonical icons.js: {design['diff']}"
    )

    c = r["center"]
    assert c["single"] == ["#", "."], c["single"]
    assert c["blockLit"] == [[5, 5], [6, 5], [5, 6], [6, 6]], c["blockLit"]

    ic = r["icon"]
    assert ic["nsDelta"] > 0, "icons must be built with document.createElementNS"
    b = ic["bold"]
    assert b["tag"] == "SVG" and b["cls"] == "ico"
    assert b["viewBox"] == "0 0 24 24"
    assert b["width"] == "24" and b["height"] == "24"
    assert b["crisp"] == "crispEdges" and b["hidden"] == "true"
    assert b["rects"] == b["lit"], "one 2x2 rect per lit pixel"
    assert ic["nsDelta"] == b["rects"] + 1, (
        "one createElementNS for the svg plus one per rect: " + str(ic["nsDelta"])
    )
    assert b["geometryOk"] is True, "every rect is 2x2 at an even 0..22 offset"
    assert b["fills"] == ["currentColor"], b["fills"]
    assert b["positionsMatch"] is True, (
        "a plain icon's rects do not sit at 2*c,2*r for the centre() grid cells"
    )
    assert ic["accent"] is not None, "expected at least one grid with an accent pixel"
    assert set(ic["accentFills"]) == {"currentColor", "var(--accent)"}, ic["accentFills"]
    assert ic["accentPositionsMatch"] is True, (
        "an accent icon's rects/fills do not match 2*c,2*r from centre()"
    )
    assert ic["unknown"] is None, "an unknown icon name must return null"


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_the_editor_buttons_carry_their_icon_and_keep_their_name():
    r = _run_harness()

    assert r["expected"] == EXPECTED_MAP, "the harness mapping table drifted"
    bar = r["bar"]
    for op, name in EXPECTED_MAP.items():
        assert op in bar, f"format bar lost its {op!r} button"
        assert bar[op]["hasIcon"], f"{op!r} button has no svg.ico"
        assert bar[op]["iconCount"] == 1, f"{op!r} button has {bar[op]['iconCount']} svg.ico"
        assert bar[op]["expected"] == name, bar[op]
        assert bar[op]["identity"] is True, (
            f"{op!r} button does not draw the {name!r} icon: {bar[op]!r}"
        )
        assert bar[op]["aria"], f"{op!r} button lost its accessible name"
        assert bar[op]["title"], f"{op!r} button lost its title tooltip"
        assert bar[op]["text"] == "", f"{op!r} button should show the icon, not text: {bar[op]!r}"

    text_ops = ["reference", "figure", "value", "navi"]
    for op in text_ops:
        assert op in bar, f"format bar lost its {op!r} button"
        assert not bar[op]["hasIcon"], f"{op!r} has no matching icon and must keep its text"
        assert bar[op]["iconCount"] == 0, f"{op!r} must not carry an svg.ico"
        assert bar[op]["text"], f"{op!r} button lost its visible text"
        assert bar[op]["aria"], f"{op!r} button lost its accessible name"

    save = r["save"]
    assert save is not None and save["hasIcon"], "Save has no icon"
    assert save["iconCount"] == 1, save
    assert save["identity"] is True, "Save does not draw the save icon"
    assert "Save" in save["text"] and save["name"], save
    assert save["title"], "Save lost its title tooltip"
    discard = r["discard"]
    assert discard is not None and discard["hasIcon"], "Discard has no icon"
    assert discard["iconCount"] == 1, discard
    assert discard["identity"] is True, "Discard does not draw the discard icon"
    assert "Discard" in discard["text"] and discard["name"], discard
    assert discard["title"], "Discard lost its title tooltip"

    navis = r["navis"]
    assert navis["hasIcon"] is True, "the Navis toggle has no icon"
    assert navis["iconCount"] == 1, navis
    assert navis["identity"] is True, "the Navis toggle does not draw the navis icon"
    assert navis["text"] == "Navis (0)", navis["text"]
    assert navis["name"], navis
    assert navis["title"], "the Navis toggle lost its title tooltip"

