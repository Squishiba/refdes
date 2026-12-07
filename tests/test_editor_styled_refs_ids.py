"""The styled source's id set (design D11, slice W7b).

`highlight.js` marks a `[[REF]]` red when the id is not in the project. The
ids come from a second `/api/items?limit=5000` request. This harness pins the
fetch lifecycle the W7b review asked for, in a fresh copy of the module per
case so each starts with no ids loaded:

- before the response lands, nothing is marked unknown;
- a full response makes known ids blue and unknown ids red;
- a truncated response (items fewer than the server's `total`) marks nothing
  unknown;
- a rebuild refetches, keeping the old set until the new one lands;
- a stale response that resolves after a newer request is ignored;
- a malformed or failed response is retried on the next mount, not latched;
- a failed *forced* refetch on rebuild is retried on the next mount even
  though the old set is still loaded (review of #516);
- `REF_RE` accepts only what the server's `EXPLICIT_REF_RE` accepts, plus the
  composite `ID@key` extension (review of #516).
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

// ---------- the smallest DOM the layer touches
class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.parentNode = null;
    this.className = '';
    this._text = '';
    this.style = { setProperty() {}, getPropertyValue() { return ''; } };
    this.dataset = {};
    this.attrs = {};
    this.listeners = {};
    this.value = '';
    this.clientWidth = 400;
    this.offsetWidth = 400;
    this.scrollTop = 0;
    this.scrollLeft = 0;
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
    for (const fn of (this.listeners[type] || []).slice()) fn(Object.assign({ type, target: this }, event));
  }
  getBoundingClientRect() { return { top: 0, left: 0, right: 400, bottom: 300, width: 400, height: 300 }; }
  focus() {}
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

// ---------- a window stub whose listeners actually fire
function makeWindow() {
  const listeners = {};
  return {
    addEventListener(type, fn) { (listeners[type] ||= []).push(fn); },
    removeEventListener(type, fn) { listeners[type] = (listeners[type] || []).filter((f) => f !== fn); },
    dispatchEvent(event) { for (const fn of (listeners[event.type] || []).slice()) fn(event); return true; },
  };
}

// ---------- /api/items responses, queued per case
let itemsQueue = [];
let itemCalls = 0;
const ok = (payload) => Promise.resolve({
  ok: true, status: 200, statusText: 'OK', json: async () => payload,
});
globalThis.fetch = async (path) => {
  if (String(path).includes('/api/items')) {
    itemCalls += 1;
    if (!itemsQueue.length) return ok({});
    const next = itemsQueue.shift();
    if (next === 'THROW') throw new Error('network down');
    if (typeof next === 'function') return next();
    return ok(next);
  }
  return ok({});
};
const flush = async () => { for (let i = 0; i < 80; i += 1) await Promise.resolve(); };

// Every case gets a fresh module instance (query-string cache bust), so its
// module-level id state starts empty.
async function fresh() {
  const win = makeWindow();
  globalThis.window = win;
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
function refSpans(inner) {
  const out = [];
  const walk = (n) => {
    for (const child of n.children || []) {
      const cls = (child.className || '').split(/\s+/);
      if (cls.includes('hl-ref') || cls.includes('hl-ref-bad')) {
        out.push({ text: child.textContent, bad: cls.includes('hl-ref-bad') });
      }
      walk(child);
    }
  };
  walk(inner);
  return out;
}
const badTexts = (inner) => refSpans(inner).filter((r) => r.bad).map((r) => r.text);

const results = {};

// -- not yet loaded: the fetch is pending, so nothing is red
await (async () => {
  const { mod } = await fresh();
  const area = areaWith('[[A-1]] [[B-1]]');
  mod.mountHighlight(area);
  results.notLoadedBefore = badTexts(innerOf(area));
  await flush(); // the empty default response is malformed: still nothing known
  results.notLoadedAfter = badTexts(innerOf(area));
})();

// -- success: known blue, unknown red
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [{ id: 'NEW-1', handle: 'h1', key: 'k1' }], total: 1 }];
  const area = areaWith('[[NEW-1]] [[NOPE-1]] [[k1]] [[h1]]');
  mod.mountHighlight(area);
  await flush();
  results.success = badTexts(innerOf(area));
  // Several input events redraw the copy but must not re-query the id list.
  const callsBefore = itemCalls;
  for (let k = 0; k < 5; k += 1) {
    area.value += ' more';
    area.dispatch('input');
  }
  await flush();
  results.inputFetches = itemCalls - callsBefore;
})();

// -- each half of a composite on its own: display known/key unknown and the
//    other way round (the full set in `success` holds both halves)
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [{ id: 'DISP-1' }, { key: 'KEY-ONLY' }], total: 2 }];
  const area = areaWith('[[DISP-1@no-key]] [[NO-DISP@KEY-ONLY]] [[NOPE-1@NO-KEY]]');
  mod.mountHighlight(area);
  await flush();
  results.compositeHalves = badTexts(innerOf(area));
})();

// -- server reference syntax variants: #field and |label stay resolvable
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [{ id: 'NEW-1' }], total: 1 }];
  const area = areaWith('[[NEW-1#title]] [[NEW-1|label]] [[NOPE-1#x]]');
  mod.mountHighlight(area);
  await flush();
  results.variants = badTexts(innerOf(area));
})();

// -- truncated: cannot prove what is missing, so nothing is red
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{ items: [{ id: 'NEW-1' }], total: 2 }];
  const area = areaWith('[[NEW-1]] [[NOPE-1]]');
  mod.mountHighlight(area);
  await flush();
  results.truncated = badTexts(innerOf(area));
})();

// -- rebuild: the old set is kept while the refetch is in flight, then the
//    new item turns blue (red-first against the code that never refetched)
await (async () => {
  const { mod, win } = await fresh();
  itemsQueue = [{ items: [{ id: 'NEW-1' }], total: 1 }];
  const area = areaWith('[[NEW-1]] [[NEW-2]]');
  mod.mountHighlight(area);
  await flush();
  results.rebuildBefore = badTexts(innerOf(area)); // NEW-2 red, from the old set
  itemsQueue = [{ items: [{ id: 'NEW-1' }, { id: 'NEW-2' }], total: 2 }];
  win.dispatchEvent({ type: 'refdes:rebuilt' });
  results.rebuildDuring = badTexts(innerOf(area)); // old set kept: still red, no flash
  await flush();
  results.rebuildAfter = badTexts(innerOf(area)); // NEW-2 now blue
})();

// -- a rebuild with no body mounted: the set is stale, so the next mount
//    refetches instead of reusing ids from before the rebuild
await (async () => {
  const { mod, win } = await fresh();
  itemsQueue = [{ items: [{ id: 'NEW-1' }], total: 1 }];
  const first = areaWith('[[NEW-1]]');
  mod.mountHighlight(first);
  await flush();
  first._refdesHighlight.detach();           // no body mounted now
  itemsQueue = [{ items: [{ id: 'NEW-1' }, { id: 'NEW-2' }], total: 2 }];
  win.dispatchEvent({ type: 'refdes:rebuilt' });
  await flush();
  const second = areaWith('[[NEW-1]] [[NEW-2]]');
  mod.mountHighlight(second);
  results.noLayerMountBefore = badTexts(innerOf(second)); // old set until it lands
  await flush();
  results.noLayerMountAfter = badTexts(innerOf(second));
})();

// -- out of order: an older response resolving last must not win
await (async () => {
  const { mod, win } = await fresh();
  itemsQueue = [{ items: [{ id: 'NEW-1' }], total: 1 }];
  const area = areaWith('[[NEW-1]] [[NEW-2]] [[NEW-3]]');
  mod.mountHighlight(area);
  await flush();
  const defer = () => {
    let resolve;
    const promise = new Promise((r) => { resolve = r; });
    return { promise, resolve };
  };
  const first = defer();
  const second = defer();
  itemsQueue = [() => first.promise, () => second.promise];
  win.dispatchEvent({ type: 'refdes:rebuilt' });   // starts request A
  await flush();
  win.dispatchEvent({ type: 'refdes:rebuilt' });   // starts request B, supersedes A
  await flush();
  second.resolve(ok({ items: [{ id: 'NEW-1' }, { id: 'NEW-2' }], total: 2 }));
  await flush();
  results.outOfOrderAfterNew = badTexts(innerOf(area));
  first.resolve(ok({ items: [{ id: 'NEW-1' }, { id: 'NEW-3' }], total: 2 }));
  await flush();
  results.outOfOrderAfterOld = badTexts(innerOf(area));
})();

// -- a malformed response is retried on the next mount, not latched
await (async () => {
  const { mod } = await fresh();
  itemsQueue = [{}];
  const first = areaWith('[[NEW-1]] [[NOPE-1]]');
  mod.mountHighlight(first);
  await flush();
  results.malformedFirst = badTexts(innerOf(first));
  itemsQueue = [{ items: [{ id: 'NEW-1' }], total: 1 }];
  const second = areaWith('[[NEW-1]] [[NOPE-1]]');
  mod.mountHighlight(second);
  await flush();
  results.malformedRetry = badTexts(innerOf(second));
})();

// -- a network failure is retried on the next mount, not latched
await (async () => {
  const { mod } = await fresh();
  itemsQueue = ['THROW'];
  const first = areaWith('[[NEW-1]] [[NOPE-1]]');
  mod.mountHighlight(first);
  await flush();
  results.failedFirst = badTexts(innerOf(first));
  itemsQueue = [{ items: [{ id: 'NEW-1' }], total: 1 }];
  const second = areaWith('[[NEW-1]] [[NOPE-1]]');
  mod.mountHighlight(second);
  await flush();
  results.failedRetry = badTexts(innerOf(second));
})();

// -- server grammar: a shape the server rejects must not paint as a reference.
//    The one deliberate extension is a composite ID@key (docs/design/keys.md).
await (async () => {
  const { mod } = await fresh();
  const refsOf = (line) => mod.tokenize(line)
    .filter((t) => t.cls.split(' ').includes('hl-ref'))
    .map((t) => t.text);
  results.refGrammar = {
    bracketLabel: refsOf('[[A-1|a]b]]'),        // ']' in a label: server rejects
    leadingAt: refsOf('[[@K]]'),                // no display half
    trailingAt: refsOf('[[A-1@]]'),             // no key half
    doubleAt: refsOf('[[A@@K]]'),
    composite: refsOf('[[A-1@k1]]'),            // the kept extension
    plain: refsOf('[[A-1]]'),
  };
})();

// -- a failed forced refetch on rebuild is retried on the next mount even
//    though the old set is still loaded (red-first against the short-circuit)
await (async () => {
  const { mod, win } = await fresh();
  itemsQueue = [{ items: [{ id: 'NEW-1' }], total: 1 }];
  const first = areaWith('[[NEW-1]]');
  mod.mountHighlight(first);
  await flush();
  itemsQueue = ['THROW'];
  win.dispatchEvent({ type: 'refdes:rebuilt' });   // forced refetch fails
  await flush();
  first._refdesHighlight.detach();
  itemsQueue = [{ items: [{ id: 'NEW-1' }, { id: 'NEW-2' }], total: 2 }];
  const second = areaWith('[[NEW-1]] [[NEW-2]]');
  mod.mountHighlight(second);
  results.forcedRetryBefore = badTexts(innerOf(second)); // old set: NEW-2 red
  await flush();
  results.forcedRetryAfter = badTexts(innerOf(second));  // retried: NEW-2 blue
})();

results.itemCalls = itemCalls;
console.log(JSON.stringify(results));
"""


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_the_id_set_fetch_lifecycle(tmp_path):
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

    assert results["notLoadedBefore"] == [], (
        "until the id list loads, no reference is marked unknown"
    )
    assert results["notLoadedAfter"] == [], (
        "an empty/malformed response must not turn every reference red"
    )

    assert results["success"] == ["NOPE-1"], (
        "a full response makes only the absent id red (id, key and handle all "
        "count as known): " + repr(results["success"])
    )
    assert results["inputFetches"] == 0, (
        "typing must redraw the copy but never re-query the id list: "
        + repr(results["inputFetches"])
    )
    assert results["compositeHalves"] == ["NOPE-1@NO-KEY"], (
        "a composite resolves by its display half or its key half alone: "
        + repr(results["compositeHalves"])
    )
    assert results["variants"] == ["NOPE-1#x"], (
        "a #field or |label reference resolves by its id: "
        + repr(results["variants"])
    )
    assert results["truncated"] == [], (
        "a truncated page cannot prove an id is absent, so nothing is red: "
        + repr(results["truncated"])
    )

    assert results["rebuildBefore"] == ["NEW-2"], results["rebuildBefore"]
    assert results["rebuildDuring"] == ["NEW-2"], (
        "the old set stays while the refetch is in flight (no all-unknown flash)"
    )
    assert results["rebuildAfter"] == [], (
        "a rebuild must turn the newly created item's reference blue: "
        + repr(results["rebuildAfter"])
    )

    assert results["noLayerMountBefore"] == ["NEW-2"], results["noLayerMountBefore"]
    assert results["noLayerMountAfter"] == [], (
        "a rebuild while no body is mounted must mark the set stale, so the "
        "next mount refetches instead of painting the new id red: "
        + repr(results["noLayerMountAfter"])
    )

    assert results["outOfOrderAfterNew"] == ["NEW-3"], results["outOfOrderAfterNew"]
    assert results["outOfOrderAfterOld"] == ["NEW-3"], (
        "a stale response resolving last must be ignored: "
        + repr(results["outOfOrderAfterOld"])
    )

    assert results["malformedFirst"] == [], results["malformedFirst"]
    assert results["malformedRetry"] == ["NOPE-1"], (
        "a malformed response must be retried, not latched: "
        + repr(results["malformedRetry"])
    )
    assert results["failedFirst"] == [], results["failedFirst"]
    assert results["failedRetry"] == ["NOPE-1"], (
        "a failed request must be retried, not latched: " + repr(results["failedRetry"])
    )

    grammar = results["refGrammar"]
    assert grammar["bracketLabel"] == [], (
        "a label containing ']' is not a reference the server accepts: "
        + repr(grammar["bracketLabel"])
    )
    assert grammar["leadingAt"] == [] and grammar["trailingAt"] == [] and grammar["doubleAt"] == [], (
        "only a composite DISPLAY-ID@key is a reference; a bare/broken @ is not: "
        + repr(grammar)
    )
    assert grammar["composite"] == ["A-1@k1"], (
        "the composite @ extension is kept: " + repr(grammar["composite"])
    )
    assert grammar["plain"] == ["A-1"], grammar["plain"]

    assert results["forcedRetryBefore"] == ["NEW-2"], results["forcedRetryBefore"]
    assert results["forcedRetryAfter"] == [], (
        "a failed forced refetch must be retried on the next mount even when "
        "the old set is still loaded: " + repr(results["forcedRetryAfter"])
    )

    assert results["itemCalls"] >= 8, (
        "each mount/rebuild must actually hit /api/items: " + repr(results["itemCalls"])
    )
