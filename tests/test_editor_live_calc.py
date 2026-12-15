"""The live calc layer (```calc fences only) in the browser editor, driven
under node.

Same posture as ``test_editor_link_undo.py`` / ``test_editor_draft_mirror.py``:
no browser, the REAL served modules under node -- the real ``editor.js``
wiring (which builds the real ``live-calc.js`` controller and binds it to the
body textarea through ``bodyControl``) over ``api.js``, ``drafts.js`` and
stubs for DOM/localStorage/fetch/timers. The fetch stub resolves each
``/calc`` call on demand, so a response lands exactly when the scenario
needs it (mid-typing, with a foreign revision); the fake timer queue pins
the 400 ms debounce without real waiting.

Scenarios:

- ``hasCalcSyntax``: a ```calc / ~~~calc fence (up to 3 leading spaces) is
  the ONLY pre-gate trigger; inline ``:=``, mid-line fences, four-space
  indents and ```` ```calculus ```` all cost no request.
- client pre-gate: a body without a fence costs no request (open flush
  included) and leaves the panel hidden; the inline ``:=`` syntax is inert.
- the open flush fires for a fenced body and carries `{text, fields}`.
- debounce: a keystroke schedules one request 400 ms later; a second
  keystroke resets it.
- blur flushes the pending schedule; a field edit (``fieldsChanged``)
  re-fires the same debounced request carrying the drafted bag.
- supersede/abort: typing after a request fires discards the response
  silently and the next trigger ABORTS the in-flight request.
- snapshot guard: a response for text the textarea no longer holds is
  discarded; the next request's response renders.
- revision guard: a payload whose ``revision`` is not the form's own is
  discarded silently, fires ``refdes:stale-calc`` exactly once per dropped
  revision (anti-storm) and renders nothing.
- no request while a save round-trip is in flight.
- destroy: the pending timer dies, the in-flight request is aborted, the
  textarea listeners go.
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

# One node spawn for all scenarios; generous for a cold process start on a
# shared runner (see the timeout note in test_vscode_extension.py for why
# 10 s is not one).
NODE_TIMEOUT_S = 120

# The inline `:=` syntax the panel no longer knows: a body of only this must
# cost no request, ever (the pre-gate regression fixture).
NO_CALC = "Rail `Vbad := 2 V * 2 = 5 V`"
NO_CALC2 = "Rail `Vbad := 2 V * 2 = 4.4 V`"
CALC_BODY = "Rail.\n\n```calc\nV_out = 3.3 V\nP_out = V_out * 1.2 A | W\n```\nDone."
CALC_BODY2 = CALC_BODY + "\nmore"
CALC_BODY3 = CALC_BODY + "\nmore more"

HARNESS = r"""
const STATIC = __STATIC__;
const url = (name) => `file://${STATIC}/${name}`;

// ---------- storage stubs (formatbar.js shares the session fallback flag)
const localStore = new Map();
globalThis.localStorage = {
  getItem: (k) => (localStore.has(k) ? localStore.get(k) : null),
  setItem: (k, v) => localStore.set(k, String(v)),
  removeItem: (k) => localStore.delete(k),
};
const sessionStore = new Map();
globalThis.sessionStorage = {
  getItem: (k) => (sessionStore.has(k) ? sessionStore.get(k) : null),
  setItem: (k, v) => sessionStore.set(k, String(v)),
  removeItem: (k) => sessionStore.delete(k),
};

// ---------- fake DOM (no layout: the placement tests live in
// test_editor_live_calc_column.py; this file drives the request guards)
class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.attrs = {};
    this.listeners = {};
    this._text = '';
    this.value = '';
    this.dataset = {};
    this.style = {
      _props: {},
      setProperty(name, value) { this._props[name] = String(value); },
      getPropertyValue(name) { return this._props[name] || ''; },
    };
    this.disabled = false;
    this.hidden = false;
    this.checked = false;
    this.type = '';
    this.scrollTop = 0;
  }
  set className(v) { this._cls = v; }
  get className() { return this._cls || ''; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this.children.length
      ? this.children.map((c) => c.textContent).join('')
      : this._text;
  }
  appendChild(child) { child._parent = this; this.children.push(child); return child; }
  remove() {
    const parent = this._parent;
    if (parent) parent.children = parent.children.filter((c) => c !== this);
  }
  setAttribute(name, value) { this.attrs[name] = value; }
  getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; }
  get firstChild() { return this.children[0] || null; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  dispatch(type) { for (const fn of this.listeners[type] || []) fn({}); }
  click() { this.dispatch('click'); }
  setSelectionRange(s, e) { this.selectionStart = s; this.selectionEnd = e; }
  focus() { globalThis.document.activeElement = this; }
  select() {}
}

function findAll(node, cls) {
  const out = [];
  if (node && (node.className || '').split(/\s+/).includes(cls)) out.push(node);
  if (!node) return out;
  for (const child of node.children) out.push(...findAll(child, cls));
  return out;
}

function find(node, cls) { return findAll(node, cls)[0] || null; }

const __byId = {};
globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  createElementNS: (ns, tag) => new FakeNode(tag),
  createTextNode: (text) => ({ nodeType: 3, textContent: String(text), _parent: null }),
  getElementById: (id) => (__byId[id] || (__byId[id] = new FakeNode('div'))),
  querySelector: (sel) => (sel.includes('refdes-token') ? { content: 'tok' } : null),
  activeElement: null,
  body: new FakeNode('body'),
  addEventListener: () => {},
  removeEventListener: () => {},
};

// The stale-revision guard dispatches refdes:stale-calc on the window: the
// harness records every dispatch so the anti-storm belt is observable.
const windowEvents = [];
globalThis.CustomEvent = class CustomEvent {
  constructor(type, opts = {}) { this.type = type; Object.assign(this, opts); }
};
globalThis.window = {
  addEventListener: () => {},
  removeEventListener: () => {},
  dispatchEvent: (event) => { windowEvents.push({ type: event.type, detail: event.detail }); return true; },
};

// ---------- fake timers (the debounce is pinned, never real-waited)
let now = 0;
let timerSeq = 0;
const timers = new Map();
globalThis.setTimeout = (fn, ms) => {
  const id = ++timerSeq;
  timers.set(id, { at: now + ms, fn });
  return id;
};
globalThis.clearTimeout = (id) => { timers.delete(id); };

const flushMicro = async () => { for (let i = 0; i < 40; i++) await Promise.resolve(); };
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

// ---------- fetch: /calc resolves on demand; everything else answers at once
const calcCalls = [];
globalThis.fetch = async (path, init) => {
  if (path.includes('/calc')) {
    const call = { path, body: JSON.parse(init.body), signal: init && init.signal, settle: null };
    call.promise = new Promise((resolve, reject) => { call.settle = { resolve, reject }; });
    if (call.signal) call.signal.addEventListener('abort', () => call.settle.reject(new Error('AbortError')));
    calcCalls.push(call);
    return call.promise;
  }
  return { ok: true, status: 200, statusText: 'OK', json: async () => ({}) };
};

const settleCalc = async (call, payload) => {
  call.settle.resolve({ ok: true, status: 200, statusText: 'OK', json: async () => payload });
  await flushMicro();
};

const { createEditor } = await import(url('editor.js'));
const liveCalcMod = await import(url('live-calc.js'));
const { createLiveCalc, hasCalcSyntax } = liveCalcMod;
const drafts = await import(url('drafts.js'));

function editItem(handle) {
  return {
    id: handle,
    revision: 'rev-0',
    edit: { editable: true, file_revision: 'rev-0', fields: {}, body: { editable: true }, links: {} },
  };
}

// opening the editor runs bodyControl -> live-calc attach -> the open flush
function openEditor(handle, body) {
  const editor = createEditor(editItem(handle), handle, () => {}, () => {});
  const area = editor.bodyControl(body, null);
  const calls = () => calcCalls.filter((c) => c.path.includes(encodeURIComponent(handle)));
  const panel = editor.liveCalcPanel;
  const calcCtl = panel._refdesLiveCalc;
  return {
    editor, area, panel, calls, head: calcCtl.head,
    rowCount: () => findAll(panel, 'live-calc-row').length,
    summary: () => find(calcCtl.head, 'live-calc-summary').textContent,
    footer: () => find(calcCtl.notes, 'live-calc-note'),
    type: (text) => { area.value = text; area.dispatch('input'); },
    focus: () => { globalThis.document.activeElement = area; area.dispatch('focus'); },
    blur: () => { globalThis.document.activeElement = null; area.dispatch('blur'); },
  };
}

// A bare textarea for the direct-controller scenarios (no editor.js): the
// revision/storm/save/destroy guards are the controller's own contract.
function openController(handle, body) {
  const area = new FakeNode('textarea');
  area.value = body;
  const state = { saving: false, revision: 'rev-0' };
  const ctrl = createLiveCalc(handle, {
    getRevision: () => state.revision,
    isSaving: () => state.saving,
    getFields: () => ({}),
    revisionFromDraft: () => false,
  });
  ctrl.attach(area);
  return {
    ctrl, area, state,
    calls: () => calcCalls.filter((c) => c.path.includes(encodeURIComponent(handle))),
    type: (text) => { area.value = text; area.dispatch('input'); },
  };
}

const row = (line, name, computed, status = 'ok', message = '') =>
  ({ line, name, expr: 'x', unit: '', status, computed, message });
const payload = (rows, revision = 'rev-0', extra = {}) => ({ revision, rows, ...extra });

const results = {};
const NO_CALC = __NO_CALC__;
const NO_CALC2 = __NO_CALC2__;
const CALC_BODY = __CALC_BODY__;
const CALC_BODY2 = __CALC_BODY2__;
const CALC_BODY3 = __CALC_BODY3__;

// -- hasCalcSyntax: the fence (```calc / ~~~calc, <= 3 leading spaces) is the
//    ONLY trigger. Inline :=, a mid-line fence, a 4-space indent, a
//    longer word after `calc`, and uppercase CALC are all inert.
{
  results.syntax = {
    fence: hasCalcSyntax('```calc\nV = 1 V\n```'),
    tilde: hasCalcSyntax('~~~calc\nV = 1 V\n~~~'),
    indented3: hasCalcSyntax('   ```calc\nx\n```'),
    indented4: hasCalcSyntax('    ```calc\nx\n```'),
    inline: hasCalcSyntax(NO_CALC),
    midline: hasCalcSyntax('text ```calc inside'),
    wordish: hasCalcSyntax('```calculus\nx\n```'),
    secondLine: hasCalcSyntax('intro line\n```calc\nx\n```'),
    upper: hasCalcSyntax('```CALC\nx\n```'),
    spaced: hasCalcSyntax('```calc\nV = 3.3 V\n```\ntail'),
  };
}

// -- client pre-gate: the inline := body costs no request, ever (open flush,
//    typing and advancing all included), and the panel stays hidden
{
  const h = 'DEC-PREGATE';
  const ed = openEditor(h, NO_CALC);
  const afterOpen = ed.calls().length;
  await advance(450);
  ed.type(NO_CALC2);
  await advance(450);
  results.preGate = {
    afterOpen,
    afterType: ed.calls().length,
    panelHidden: ed.panel.hidden === true,
  };
  drafts.clearDraft(h);
}

// -- open flush: a fenced body fires one request carrying {text, fields},
//    and the response renders live calc rows (name = computed / error + diag)
{
  const h = 'DEC-OPENFLUSH';
  const ed = openEditor(h, CALC_BODY);
  const calls = ed.calls();
  await settleCalc(calls[0], payload(
    [row(3, 'V_out', '3.3 V'), row(4, 'bad', '', 'error', 'cannot add V and A')],
    'rev-0', { truncated: true },
  ));
  const rows = findAll(ed.panel, 'live-calc-row');
  const okRow = rows[0];
  const errRow = rows[1];
  results.openFlush = {
    fired: calls.length,
    sentText: calls[0].body.text,
    hasFields: calls[0].body.fields !== undefined,
    rowCount: rows.length,
    okClasses: okRow.className,
    okText: okRow.children.map((c) => c.textContent),
    okTexts: okRow.children.map((c) => c.className),
    errClasses: errRow.className,
    errText: errRow.children.map((c) => c.textContent),
    errTexts: errRow.children.map((c) => c.className),
    errTitle: errRow.title,
    summary: ed.summary(),
    panelHidden: ed.panel.hidden,
    emptyHidden: ed.editor.liveCalcPanel._refdesLiveCalc.empty.hidden,
    footerText: ed.footer().textContent,
    footerHidden: ed.footer().hidden,
  };
  drafts.clearDraft(h);
}

// -- debounce: one keystroke schedules one request 400 ms later; a second
//    keystroke RESETS the timer; the fired request carries the newest text
{
  const h = 'DEC-DEBOUNCE';
  const ed = openEditor(h, CALC_BODY);
  await settleCalc(ed.calls()[0], payload([]));
  ed.type(CALC_BODY2);
  await advance(200);
  const at200 = ed.calls().length;
  ed.type(CALC_BODY3);
  await advance(200);
  const at400 = ed.calls().length;
  await advance(200);
  const calls = ed.calls();
  results.debounce = {
    at200, at400,
    at600: calls.length,
    lastText: calls[calls.length - 1].body.text,
  };
  drafts.clearDraft(h);
}

// -- blur flushes the pending schedule immediately
{
  const h = 'DEC-BLURFLUSH';
  const ed = openEditor(h, CALC_BODY);
  await settleCalc(ed.calls()[0], payload([]));
  ed.type(CALC_BODY2);
  ed.blur();
  results.blurFlush = { fired: ed.calls().length, text: ed.calls()[1].body.text };
  drafts.clearDraft(h);
}

// -- a field edit (fieldsChanged) schedules the same debounced request
//    carrying the drafted field bag
{
  const h = 'DEC-FIELDS';
  const ed = openEditor(h, CALC_BODY);
  await settleCalc(ed.calls()[0], payload([]));
  drafts.setDraftField(h, 'note', 'x');
  ed.panel._refdesLiveCalc.fieldsChanged();
  await advance(400);
  const calls = ed.calls();
  results.fields = { fired: calls.length, fields: calls[calls.length - 1].body.fields };
  drafts.clearDraft(h);
}

// -- supersede: the next request ABORTS the in-flight one, and the
//    superseded response (settled late) renders nothing
{
  const h = 'DEC-SUPERSEDE';
  const ed = openEditor(h, CALC_BODY);
  await settleCalc(ed.calls()[0], payload([]));
  ed.type(CALC_BODY2);
  await advance(400);
  const callB = ed.calls()[1];
  ed.type(CALC_BODY3);
  await advance(400);
  const callC = ed.calls()[2];
  const aborted = callB.signal.aborted === true;
  const rowsB = ed.rowCount();
  await settleCalc(callC, payload([row(3, 'V_out', '3.3 V')]));
  results.supersede = {
    aborted,
    rowsB,
    rowCount: ed.rowCount(),
  };
  drafts.clearDraft(h);
}

// -- snapshot guard: a response for text the textarea no longer holds is
//    discarded; the next request's response renders
{
  const h = 'DEC-SNAPSHOT';
  const ed = openEditor(h, CALC_BODY);
  await settleCalc(ed.calls()[0], payload([]));
  ed.type(CALC_BODY2);
  await advance(400);
  const callC = ed.calls()[1];
  ed.type(CALC_BODY3); // typing beat the request
  await settleCalc(callC, payload([row(3, 'stale_response', '9 V')]));
  const discarded = ed.rowCount();
  await advance(400);
  const callD = ed.calls()[2];
  await settleCalc(callD, payload([row(3, 'V_out', '3.3 V')]));
  results.snapshot = { discarded, rendered: ed.rowCount() };
  drafts.clearDraft(h);
}

// -- revision guard: a foreign revision renders nothing and fires
//    refdes:stale-calc ONCE per dropped revision (anti-storm belt); a
//    genuinely new dropped revision fires again
{
  const h = 'DEC-REVISION';
  const c = openController(h, CALC_BODY);
  const base = windowEvents.length;
  await settleCalc(c.calls()[0], payload([row(3, 'V_out', '3.3 V')], 'rev-9'));
  const afterFirst = { rows: findAll(c.ctrl.node, 'live-calc-row').length,
    events: windowEvents.slice(base).filter((e) => e.type === 'refdes:stale-calc') };
  c.type(CALC_BODY2);
  await advance(400);
  await settleCalc(c.calls()[1], payload([row(3, 'V_out', '3.3 V')], 'rev-9'));
  const afterSecond = windowEvents.slice(base).filter((e) => e.type === 'refdes:stale-calc');
  c.type(CALC_BODY3);
  await advance(400);
  await settleCalc(c.calls()[2], payload([row(3, 'V_out', '3.3 V')], 'rev-8'));
  const afterThird = windowEvents.slice(base).filter((e) => e.type === 'refdes:stale-calc');
  results.revision = {
    droppedRows: afterFirst.rows,
    firstEvent: afterFirst.events.length === 1 ? afterFirst.events[0].detail : null,
    stormCount: afterSecond.length,
    newRevisionCount: afterThird.length,
    newDetail: afterThird.length ? afterThird[afterThird.length - 1].detail : null,
  };
  c.ctrl.destroy();
}

// -- the save window: no request fires while a save round-trip is in flight
{
  const h = 'DEC-SAVEGATE';
  const c = openController(h, CALC_BODY);
  await settleCalc(c.calls()[0], payload([]));
  c.state.saving = true;
  c.ctrl.fieldsChanged();
  await advance(400);
  const whileSaving = c.calls().length;
  c.state.saving = false;
  c.ctrl.fieldsChanged();
  await advance(400);
  results.saveGate = { whileSaving, afterSave: c.calls().length };
  c.ctrl.destroy();
}

// -- destroy: the pending timer dies, the in-flight request is aborted
{
  const h = 'DEC-DESTROY';
  const c = openController(h, CALC_BODY);
  const openCall = c.calls()[0]; // in flight: never settled
  c.type(CALC_BODY2); // schedules a new request
  c.ctrl.destroy();
  await advance(400);
  results.destroy = {
    noNewCall: c.calls().length === 1,
    openAborted: openCall.signal.aborted === true,
  };
}

console.log(JSON.stringify(results));
"""


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served editor modules")
def test_live_calc_fences_guards_and_rendering(tmp_path):
    script = HARNESS
    for name, value in {
        "__STATIC__": STATIC.replace(os.sep, "/"),
        "__NO_CALC__": NO_CALC,
        "__NO_CALC2__": NO_CALC2,
        "__CALC_BODY__": CALC_BODY,
        "__CALC_BODY2__": CALC_BODY2,
        "__CALC_BODY3__": CALC_BODY3,
    }.items():
        script = script.replace(name, json.dumps(value))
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

    syntax = results["syntax"]
    assert syntax["fence"] and syntax["tilde"] and syntax["indented3"], (
        "a ```calc / ~~~calc fence (up to 3 leading spaces) must open the panel: " + repr(syntax)
    )
    assert not (syntax["indented4"] or syntax["inline"] or syntax["midline"]
                or syntax["wordish"] or syntax["upper"]), (
        "the inline := syntax, a mid-line fence, a 4-space indent, a longer "
        "word after calc, and uppercase CALC must all stay inert: " + repr(syntax)
    )
    assert syntax["secondLine"] and syntax["spaced"], syntax

    pre = results["preGate"]
    assert pre["afterOpen"] == 0 and pre["afterType"] == 0, (
        "a body without a calc fence must cost no request (open flush and "
        f"typing included) -- inline := is gone: {pre}"
    )
    assert pre["panelHidden"] is True, pre

    of = results["openFlush"]
    assert of["fired"] == 1, of
    assert of["sentText"] == CALC_BODY, of
    assert of["hasFields"] is True, "the request must carry the draft's field bag"
    assert of["rowCount"] == 2, of
    assert of["okClasses"] == "live-calc-row live-calc-ok", of
    assert of["okTexts"] == ["live-calc-name", "live-calc-eq", "live-calc-computed"], of
    assert of["okText"] == ["V_out", "=", "3.3 V"], (
        "a live calc ok row reads name = computed: " + repr(of["okText"])
    )
    assert of["errClasses"] == "live-calc-row live-calc-error", of
    assert of["errTexts"] == ["calc-chip calc-chip-error", "live-calc-name", "diag diag-error"], of
    assert of["errText"] == ["error", "bad", "cannot add V and A"], of
    assert of["errTitle"] == "cannot add V and A", of
    assert of["summary"] == "2 results · 1 error", of
    assert of["panelHidden"] is False and of["emptyHidden"] is True, of
    assert of["footerHidden"] is False and of["footerText"] == "showing the first 200 spans", of

    deb = results["debounce"]
    assert deb["at200"] == 1 and deb["at400"] == 1 and deb["at600"] == 2, (
        "one request per 400 ms of quiet, and a keystroke RESETS the timer: " + repr(deb)
    )
    assert deb["lastText"] == CALC_BODY3, deb

    blur = results["blurFlush"]
    assert blur["fired"] == 2 and blur["text"] == CALC_BODY2, (
        "blur must flush the pending schedule at once: " + repr(blur)
    )

    fields = results["fields"]
    assert fields["fired"] == 2, fields
    assert fields["fields"] == {"note": "x"}, (
        "fieldsChanged() must re-fire the request carrying the drafted bag: " + repr(fields)
    )

    sup = results["supersede"]
    assert sup["aborted"] is True, "the superseding request must abort the in-flight one"
    assert sup["rowsB"] == 0, sup
    assert sup["rowCount"] == 1, (
        "the superseded response renders nothing; the current one renders: " + repr(sup)
    )

    snap = results["snapshot"]
    assert snap["discarded"] == 0, "a response for stale text must be discarded silently"
    assert snap["rendered"] == 1, snap

    rev = results["revision"]
    assert rev["droppedRows"] == 0, rev
    assert rev["firstEvent"] == "rev-9", (
        "a dropped stale revision must ask the shell to re-sync (refdes:stale-calc): "
        + repr(rev)
    )
    assert rev["stormCount"] == 1, (
        "the same dropped revision must not fire the re-sync twice (anti-storm): " + repr(rev)
    )
    assert rev["newRevisionCount"] == 2 and rev["newDetail"] == "rev-8", rev

    gate = results["saveGate"]
    assert gate["whileSaving"] == 1 and gate["afterSave"] == 2, (
        "no calc request while a save round-trip is in flight: " + repr(gate)
    )

    des = results["destroy"]
    assert des["noNewCall"] is True, "destroy must kill the pending timer: " + repr(des)
    assert des["openAborted"] is True, "destroy must abort the in-flight request: " + repr(des)
