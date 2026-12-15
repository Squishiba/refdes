"""Per-task `note` answers on a continuation: the operation, the route's
forwarding, and the pane's inline note (draft -> save).

The continuation already carries a verdict (tick a row open/done/dropped);
this slice adds the ANSWER a reviewer writes beside the verdict. A tick's
second element is the state string of W5b.1, or -- the shape the pane sends
when a note rides along -- a mapping naming `state` and/or `note`: api.py
forwards each 2-element pair's second element VERBATIM (api.py
`_continue_item`), so the mapping form needs no route change at all. The
operation's rules (tests/test_serve_continue.py, unchanged):

* untouched rows ride into the continuation verbatim, every field they
  carry -- id, text, state, severity, location, note (the fold's live
  aliases are copied, never mutated);
* a `note` must be plain text; one that trims to empty REMOVES the row's
  note, and a note with a state lands beside the new state in one Save;
* a note-only tick (no state) answers the review point while the row
  stays open -- the state transition rules gate state changes, not notes.

The pane half: the draft store grows a notes map mirroring the ticks map
(a note-free draft mirrors EXACTLY {revision, ticks}: the byte pins in
tests/test_tick_drafts.py stay green), the save model composes the mapping
tick form only when a note rides (the plain [id, state] pair is unchanged),
and the seam posts what the model built. The DOM row UI itself (a Note
toggle opening a one-line input, prefilled from data-refdes-task-note) is
source-pinned here and browser-verified, the same posture as tests/
test_task_pane_tick_ui.py's section (c).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest
from conftest import write_project_config
from serve_support import Client
from test_serve_static import strip_js_comments

from refdes import keys, parse
from refdes.schema import load_project
from refdes.serve import edit as edit_mod
from refdes.serve.edit import Refused
from refdes.serve.server import EditorApp

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = os.path.join(REPO_ROOT, "src", "refdes", "serve", "static")
NODE = shutil.which("node")
NODE_TIMEOUT_S = 120

SCHEMA = """\
site:
  title: "Taskpane notes test"
date_format: DD/MM/YYYY
id:
  width: 3
link_types:
  follows: { inverse: followed_by, label: Follows, trace: false }
types:
  log:
    prefix: LOG
    append_only: true
    fields:
      date: { type: date }
      summary: { type: text, required: true }
      tasks: { type: tasks, on_change: timeline }
    links:
      follows: [log]
"""

# The tip's list spells every optional row field the operation must carry
# forward untouched (severity, location, note) on rows a tick never names.
LOG = """\
defaults:
  type: log
  prefix: LOG-SYS

items:
  - id: LOG-SYS-001
    summary: Rail work opens.
    date: 30/08/2026
  - id: LOG-SYS-002
    summary: Rail work continues.
    date: 01/09/2026
    follows: [LOG-SYS-001]
    tasks:
      - {id: T-rail, text: Settle the rail budget., state: open}
      - {id: T-bom, text: Freeze the BOM., state: done, severity: high, location: datasheet.md, note: Reviewed at the design review.}
      - {id: T-probe, text: Probe the SWD pins., state: open, note: Waiting on the vendor.}
"""


def _write(root, name, text):
    with open(os.path.join(str(root), name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


@pytest.fixture
def project_root(tmp_path):
    write_project_config(tmp_path, SCHEMA)
    os.mkdir(os.path.join(str(tmp_path), "items"))
    _write(tmp_path, "items/log.yaml", LOG)
    project = load_project(config_path=str(tmp_path / "refdes-project.yaml"))
    parse.load_items(project)
    keys.mint_missing(project, write=True)
    return tmp_path


def _revision(root, rel="items/log.yaml"):
    import hashlib

    with open(os.path.join(str(root), rel), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _continue(root, ticks, *, ref="LOG-SYS-002"):
    return edit_mod.continue_thread(
        str(root),
        edit_mod.ContinueRequest(
            who="local-author",
            ref=ref,
            ticks=tuple(ticks),
            expected_revision=_revision(root),
        ),
    )


def _tip_rows(root):
    """The folded list at the thread's new tip, after a continuation."""
    from refdes import chains

    project = load_project(config_path=str(root / "refdes-project.yaml"))
    parse.load_items(project, require_ids=False)
    tip = max(project.items.values(), key=lambda item: item.id or "")
    folds = chains.fold_tasks(project, tip)
    assert len(folds) == 1, "the continuation did not settle the thread"
    return {row["id"]: row for row in folds[0].rows}


def _read(root, rel="items/log.yaml"):
    with open(os.path.join(str(root), rel), "rb") as fh:
        return fh.read()


# ----------------------------------------------------------------- operation


def test_untouched_rows_keep_severity_location_and_note(project_root):
    """The carry-forward is the WHOLE row: a continuation that names T-rail
    re-declares T-bom with its severity/location/note and T-probe with its
    note, verbatim (the fold owns the list; the copy keeps every field)."""
    result = _continue(project_root, [["T-rail", "done"]])
    assert not isinstance(result, Refused), result.reason
    rows = _tip_rows(project_root)
    assert rows["T-bom"]["severity"] == "high"
    assert rows["T-bom"]["location"] == "datasheet.md"
    assert rows["T-bom"]["note"] == "Reviewed at the design review."
    assert rows["T-probe"]["note"] == "Waiting on the vendor."
    assert rows["T-rail"]["state"] == "done"


def test_a_tick_sets_the_note_beside_the_state(project_root):
    """One Save lands the verdict and the answer: the mapping tick form
    writes state and note on the same row."""
    result = _continue(
        project_root, [["T-rail", {"state": "done", "note": "Frozen at 12 V."}]]
    )
    assert not isinstance(result, Refused), result.reason
    rows = _tip_rows(project_root)
    assert rows["T-rail"] == {
        "id": "T-rail",
        "text": "Settle the rail budget.",
        "state": "done",
        "note": "Frozen at 12 V.",
    }
    # the tip's own bytes carry the note text
    assert "Frozen at 12 V." in _read(project_root).decode("utf-8")


def test_a_note_only_tick_keeps_the_row_open(project_root):
    """A tick naming no state answers the review point in place: the row
    keeps its state, and the note lands."""
    result = _continue(project_root, [["T-probe", {"note": "Vendor replies Friday."}]])
    assert not isinstance(result, Refused), result.reason
    rows = _tip_rows(project_root)
    assert rows["T-probe"]["state"] == "open"
    assert rows["T-probe"]["note"] == "Vendor replies Friday."


def test_a_blank_note_clears_the_rows_note(project_root):
    """A note that trims to empty is the author's REMOVE: the row's note
    leaves the carried-forward list (the row itself never leaves)."""
    result = _continue(
        project_root, [["T-probe", {"state": "done", "note": "   "}],
                       ["T-bom", {"note": ""}]]
    )
    assert not isinstance(result, Refused), result.reason
    rows = _tip_rows(project_root)
    assert "note" not in rows["T-probe"]
    assert rows["T-probe"]["state"] == "done"
    assert "note" not in rows["T-bom"]
    assert rows["T-bom"]["severity"] == "high"  # the rest of the row stands


def test_a_non_string_note_is_refused_and_nothing_is_written(project_root):
    """A mapping tick's note must be plain text: 7 is refused with the
    operation's own words, and the tip's bytes stand untouched."""
    before = _read(project_root)
    result = _continue(project_root, [["T-rail", {"state": "done", "note": 7}]])
    assert isinstance(result, Refused)
    assert "note" in result.reason and "string" in result.reason
    assert _read(project_root) == before


def test_a_state_outside_the_vocabulary_with_a_note_is_refused(project_root):
    before = _read(project_root)
    result = _continue(
        project_root, [["T-rail", {"state": "closed", "note": "done, basically"}]]
    )
    assert isinstance(result, Refused)
    assert "vocabulary" in result.reason
    assert _read(project_root) == before


def test_a_double_tick_with_notes_is_still_one_row_once(project_root):
    result = _continue(
        project_root,
        [["T-rail", {"note": "first"}], ["T-rail", {"state": "done", "note": "second"}]],
    )
    assert isinstance(result, Refused)
    assert "ticked twice" in result.reason


def test_a_tick_naming_neither_state_nor_note_is_refused(project_root):
    result = _continue(project_root, [["T-rail", {}]])
    assert isinstance(result, Refused)
    assert "neither a state nor a note" in result.reason


def test_the_plain_pair_form_still_applies_the_state(project_root):
    """The W5b.1 string spec is untouched: [id, state] ticks behave exactly
    as tests/test_serve_continue.py pins (the un-tick of a done row lands).
    """
    result = _continue(project_root, [["T-bom", "open"]])
    assert not isinstance(result, Refused), result.reason
    assert _tip_rows(project_root)["T-bom"]["state"] == "open"


# --------------------------------------------------------------------- route


def test_the_route_forwards_the_mapping_tick_form(project_root):
    """api.py's pair gate sees two 2-element lists and forwards each
    second element verbatim: the mapping form reaches the operation with
    ZERO route changes, and the note lands in the thread's file."""
    app = EditorApp(str(project_root / "refdes-project.yaml"), poll_interval=60)
    app.start()
    try:
        client = Client(app)
        status, body = client.api_post(
            "/api/item/LOG-SYS-002/continue",
            {
                "ticks": [
                    ["T-rail", {"state": "done", "note": "Frozen at 12 V."}],
                    ["T-probe", {"note": "Probe rig booked."}],
                ],
                "expected_revision": _revision(project_root),
            },
        )
        assert status == 200, body
        text = _read(project_root).decode("utf-8")
        assert "Frozen at 12 V." in text
        assert "Probe rig booked." in text
    finally:
        app.stop()


def test_the_route_refuses_a_non_string_note_with_422(project_root):
    app = EditorApp(str(project_root / "refdes-project.yaml"), poll_interval=60)
    app.start()
    try:
        client = Client(app)
        status, body = client.api_post(
            "/api/item/LOG-SYS-002/continue",
            {
                "ticks": [["T-rail", {"state": "done", "note": 7}]],
                "expected_revision": _revision(project_root),
            },
        )
        assert status == 422
        assert body["kind"] == "refused"
        assert "note" in body["reason"]
    finally:
        app.stop()


# ---------------------------------------------------------------- pane JS --
# the draft store, the save model, and the seam's round trip, over node with
# the fake DOM the save-seam harnesses use (tests/test_task_pane_save_ui.py).

DRAFTS_HARNESS = """
import { pathToFileURL } from 'node:url';
const [tickPath, scenario, seedJson] = process.argv.slice(2);
const input = JSON.parse(seedJson);
const TIP = 'LOG-001@k-9';
const { createTickDrafts } = await import(pathToFileURL(tickPath).href);

function fakeStorage(entries) {
  const store = new Map(Object.entries(entries || {}));
  return {
    api: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: (k) => store.delete(k),
    },
    store,
  };
}

const out = { scenario };
const { api, store } = fakeStorage(input.storage);
const d = createTickDrafts(api);
const enc = (s) => s.split('').map((c) => encodeURIComponent(c)).join('');
const KEY = 'refdes.tickdraft.v1.' + encodeURIComponent(TIP);

if (scenario === 'notesBasics') {
  d.setNote(TIP, 'T-1', '  answered: yes, 36 V holds  ', '');
  out.notes = d.pendingNotes(TIP);
  out.count = d.pendingCount(TIP);
  out.counts = d.counts();
  out.mirror = JSON.parse(store.get(KEY));
  d.setTick(TIP, 'T-1', 'done', 'open');
  out.mixed = { count: d.pendingCount(TIP), ticks: d.pendingTicks(TIP), notes: d.pendingNotes(TIP) };
  d.setNote(TIP, 'T-1', 'answered: yes, 36 V holds', '');
  out.unchanged = d.setNote(TIP, 'T-1', 'answered: yes, 36 V holds', '');
  out.revertReturn = d.setNote(TIP, 'T-1', '', '');
  out.afterRevert = { count: d.pendingCount(TIP), notes: d.pendingNotes(TIP) };
}

if (scenario === 'noteClearsFileNote') {
  const added = d.setNote(TIP, 'T-9', '', 'Waiting on the vendor.');
  out.added = added;
  out.notes = d.pendingNotes(TIP);
}

if (scenario === 'reloadRoundTrip') {
  d.setNote(TIP, 'T-1', 'note text', '');
  d.setTick(TIP, 'T-2', 'done', 'open');
  d.setRevision(TIP, 'rev-7');
  const d2 = createTickDrafts(api);
  out.reloaded = {
    notes: d2.pendingNotes(TIP),
    ticks: d2.pendingTicks(TIP),
    revision: d2.revision(TIP),
    count: d2.pendingCount(TIP),
  };
}

if (scenario === 'discardNotes') {
  d.setNote(TIP, 'T-1', 'note text', '');
  d.setRevision(TIP, 'rev-7');
  d.discard(TIP);
  out.after = {
    notes: d.pendingNotes(TIP),
    count: d.pendingCount(TIP),
    revision: d.revision(TIP),
    counts: d.counts(),
    storage: Object.fromEntries(store),
  };
}

if (scenario === 'noteOnlyDraftPersists') {
  d.setNote(TIP, 'T-3', 'just an answer', '');
  d.setRevision(TIP, 'rev-3');
  out.mirror = JSON.parse(store.get(KEY));
  const d2 = createTickDrafts(api);
  out.reloaded = { notes: d2.pendingNotes(TIP), revision: d2.revision(TIP) };
}

if (scenario === 'noNotesMirrorShape') {
  d.setTick(TIP, 'T-1', 'done', 'open');
  out.mirror = store.get(KEY);
}

if (scenario === 'protoNote') {
  out.added = d.setNote(TIP, '__proto__', 'a note on the hostile id', '');
  out.notes = d.pendingNotes(TIP);
  out.count = d.pendingCount(TIP);
  const d2 = createTickDrafts(api);
  out.reloaded = d2.pendingNotes(TIP);
}

if (scenario === 'nonStringNoteRefused') {
  out.returns = [
    d.setNote(TIP, 'T-1', 7, ''),
    d.setNote(TIP, 'T-1', null, ''),
    d.setNote(TIP, 7, 'text', ''),
    d.clearNote(TIP, 7),
  ];
  out.count = d.pendingCount(TIP);
}

process.stdout.write(JSON.stringify(out));
"""

SAVE_HARNESS = """
import { pathToFileURL } from 'node:url';
const [savePath, scenario, seedJson] = process.argv.slice(2);
const input = JSON.parse(seedJson);
const { buildSaveRequest, conflictChoices } = await import(pathToFileURL(savePath).href);
const out = { scenario, result: buildSaveRequest(input) };
if (scenario === 'choices') out.choices = conflictChoices(input);
process.stdout.write(JSON.stringify(out));
"""

SEAM_HARNESS = """
const STATIC = __STATIC__;
const url = (name) => `file://${STATIC}/${name}`;

class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.attrs = {};
    this.parentNode = null;
    this.listeners = {};
    this._text = '';
    this.type = '';
    this.className = '';
    this.hidden = false;
    this.disabled = false;
    this.readOnly = false;
    this.value = '';
    this.checked = false;
  }
  get parentElement() { return this.parentNode; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this.children.length
      ? this.children.map((c) => c.textContent).join('')
      : this._text;
  }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) { return this.attrs[name] === undefined ? null : this.attrs[name]; }
  appendChild(child) { child.parentNode = this; this.children.push(child); return child; }
  insertBefore(child, ref) {
    child.parentNode = this;
    const at = ref ? this.children.indexOf(ref) : this.children.length;
    this.children.splice(at < 0 ? this.children.length : at, 0, child);
    return child;
  }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  remove() {
    if (this.parentNode) this.parentNode.children = this.parentNode.children.filter((c) => c !== this);
  }
  fire(type) { for (const fn of this.listeners[type] || []) fn({ preventDefault() {} }); }
  querySelectorAll(sel) {
    const out = [];
    const want = (node) => {
      if (sel.startsWith('.') && node.className.split(/\\s+/).includes(sel.slice(1))) out.push(node);
      if (sel.startsWith('[') && node.getAttribute(sel.slice(1, -1)) !== null) out.push(node);
    };
    const walk = (node) => { want(node); for (const c of node.children) walk(c); };
    walk(this);
    return out;
  }
  click() { for (const fn of this.listeners.click || []) fn({ preventDefault() {} }); }
}

const store = new Map();
globalThis.sessionStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: (k) => store.delete(k),
};
globalThis.document = {
  createElement: (tag) => new FakeNode(tag),
  querySelector: (sel) => (sel.includes('refdes-token') ? { content: 'tok-1' } : null),
  querySelectorAll: () => [],
};
globalThis.window = { addEventListener: () => {} };
let reloads = 0;
globalThis.location = { href: 'http://127.0.0.1:8123/preview/log-002.html', reload() { reloads += 1; } };
Object.defineProperty(globalThis, 'navigator', {
  value: { clipboard: { writeText: async () => {} } },
  configurable: true,
  writable: true,
});

const posts = [];
let queue = [];
globalThis.fetch = async (path, init) => {
  const method = (init && init.method) || 'GET';
  if (method === 'POST') {
    posts.push(JSON.parse(init.body));
    const next = queue.shift();
    if (!next) throw new Error('harness: no scripted POST answer left');
    return { ok: next.status === 200, status: next.status, json: async () => next.json, text: async () => '' };
  }
  return { ok: true, status: 200, text: async () => PAGE };
};
const PAGE = (
  '<div class="refdes-taskpane-panel" data-refdes-tip-key="KEY-A" data-refdes-revision="REV-9">' +
  '<input data-refdes-task="T-alpha" data-refdes-task-state="open" data-refdes-tick-states="done,dropped">' +
  '</div>'
);
globalThis.DOMParser = class {
  parseFromString(text) {
    return {
      querySelectorAll: (sel) => {
        if (sel !== '.refdes-taskpane-panel') return [];
        const panel = new FakeNode('div');
        panel.className = 'refdes-taskpane-panel';
        for (const a of PAGE.matchAll(/([\\w-]+)="([^"]*)"/g)) panel.setAttribute(a[1], a[2]);
        panel.querySelectorAll = () => {
          const box = new FakeNode('input');
          box.setAttribute('data-refdes-task', 'T-alpha');
          box.setAttribute('data-refdes-task-state', 'open');
          box.setAttribute('data-refdes-tick-states', 'done,dropped');
          return [box];
        };
        return [panel];
      },
    };
  }
};

const { createTickDrafts } = await import(url('tick-drafts.js'));
const { initSave } = await import(url('taskpane-save.js'));

const TIP = 'KEY-A';
const REV = 'REV-0';

function freshPanel() {
  const drafts = createTickDrafts(globalThis.sessionStorage);
  const panelEl = new FakeNode('div');
  panelEl.className = 'refdes-taskpane-panel';
  panelEl.setAttribute('data-refdes-tip-key', TIP);
  panelEl.setAttribute('data-refdes-revision', REV);
  const entry = { tipKey: TIP, revision: REV, canDraft: true, panelEl, status: panelEl.appendChild(new FakeNode('p')), discard: panelEl.appendChild(new FakeNode('button')) };
  initSave({ drafts, panels: [entry], refreshPanel: () => {} });
  const save = panelEl.querySelectorAll('.refdes-taskpane-save').filter((n) => n.tagName === 'BUTTON')[0];
  return { drafts, panelEl, entry, save };
}

const settle = () => new Promise((r) => setTimeout(r, 80));
const results = {};

async function scenario(name, run) {
  store.clear();
  posts.length = 0;
  reloads = 0;
  queue = [];
  try {
    results[name] = JSON.parse(JSON.stringify(await run()));
  } catch (err) {
    results[name] = { harnessError: String((err && err.stack) || err) };
  }
}

// a note drafted with a tick: the POST carries the mapping pair
await scenario('saveWithNote', async () => {
  const { drafts, save } = freshPanel();
  drafts.setTick(TIP, 'T-alpha', 'done', 'open');
  drafts.setNote(TIP, 'T-alpha', 'resolved by rev C', 'file note');
  drafts.setRevision(TIP, REV);
  queue = [{ status: 200, json: { kind: 'applied', ok: true, message: 'applied', revision: 'REV-1', id: 'LOG-003', handle: 'bz99', path: 'items/log.yaml' } }];
  save.click();
  await settle();
  return { post: posts[0] || null, reloads, pending: drafts.pendingCount(TIP) };
});

// a note drafted alone: the save opens, and the POST is note-only
await scenario('noteOnlySave', async () => {
  const { drafts, panelEl, save } = freshPanel();
  drafts.setNote(TIP, 'T-alpha', 'answer: the 36 V case holds', '');
  drafts.setRevision(TIP, REV);
  panelEl.fire('change'); // the pane's input listener refreshes the pane, and the seam's draw with it
  const hidden = save.hidden;
  queue = [{ status: 200, json: { kind: 'applied', ok: true, message: 'applied', revision: 'REV-1', id: 'LOG-003', handle: 'bz99', path: 'items/log.yaml' } }];
  save.click();
  await settle();
  return { hidden, post: posts[0] || null, reloads };
});

// conflict Keep mine: the drafted note rides the current tip with its row
await scenario('keepMineNote', async () => {
  const { drafts, panelEl } = freshPanel();
  drafts.setTick(TIP, 'T-alpha', 'done', 'open');
  drafts.setNote(TIP, 'T-alpha', 'keep my answer', 'file note');
  drafts.setRevision(TIP, REV);
  panelEl.fire('change');
  const save = panelEl.querySelectorAll('.refdes-taskpane-save').filter((n) => n.tagName === 'BUTTON')[0];
  queue = [{ status: 409, json: { kind: 'conflict', message: 'the file moved', expected_revision: REV, current_revision: 'REV-9', current_text: 'raw', diff: '' } }];
  save.click();
  await settle();
  const conflict = panelEl.querySelectorAll('.refdes-taskpane-conflict')[0];
  const walk = (node) => {
    for (const c of node.children) {
      if (c.tagName === 'BUTTON' && c.textContent === 'Keep mine') return c;
      const found = walk(c);
      if (found) return found;
    }
    return null;
  };
  const mine = walk(conflict);
  mine.click();
  await settle();
  return {
    revision: drafts.revision(TIP),
    ticks: drafts.pendingTicks(TIP),
    notes: drafts.pendingNotes(TIP),
    reloads,
  };
});

console.log(JSON.stringify(results));
"""


def _node(tmp_path, script, args):
    harness = tmp_path / "harness.mjs"
    harness.write_text(script, encoding="utf-8", newline="")
    proc = subprocess.run(
        [NODE, str(harness), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, f"node harness failed:\n{proc.stderr}"
    return json.loads(proc.stdout)


def _run_drafts(tmp_path, scenario, storage=None):
    if NODE is None:
        pytest.skip("no node on PATH to run the tick draft module")
    return _node(
        tmp_path,
        DRAFTS_HARNESS,
        [os.path.join(STATIC, "tick-drafts.js").replace(os.sep, "/"), scenario, json.dumps({"storage": storage or {}})],
    )


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the tick draft module")
def test_drafted_notes_count_persist_and_revert(tmp_path):
    r = _run_drafts(tmp_path, "notesBasics")
    assert r["notes"] == [["T-1", "answered: yes, 36 V holds"]]  # trimmed on entry
    assert r["count"] == 1
    assert r["counts"] == {"LOG-001@k-9": 1}
    assert r["mirror"] == {
        "revision": None,
        "ticks": {},
        "notes": {"T-1": "answered: yes, 36 V holds"},
    }
    assert r["mixed"]["count"] == 2
    assert r["mixed"]["ticks"] == [["T-1", "done"]]
    assert r["mixed"]["notes"] == [["T-1", "answered: yes, 36 V holds"]]
    assert r["unchanged"] is False  # the same text is no change
    assert r["revertReturn"] is True  # back at the original: the entry leaves
    assert r["afterRevert"]["count"] == 1  # the tick stands
    assert r["afterRevert"]["notes"] == []


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the tick draft module")
def test_an_empty_note_on_a_row_with_a_file_note_is_the_pending_clear(tmp_path):
    r = _run_drafts(tmp_path, "noteClearsFileNote")
    assert r["added"] is True
    assert r["notes"] == [["T-9", ""]]  # the clear is itself the pending change


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the tick draft module")
def test_a_drafted_note_survives_a_reload(tmp_path):
    r = _run_drafts(tmp_path, "reloadRoundTrip")
    assert r["reloaded"] == {
        "notes": [["T-1", "note text"]],
        "ticks": [["T-2", "done"]],
        "revision": "rev-7",
        "count": 2,
    }


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the tick draft module")
def test_discard_releases_notes_the_stamp_and_the_mirror(tmp_path):
    r = _run_drafts(tmp_path, "discardNotes")
    assert r["after"] == {
        "notes": [],
        "count": 0,
        "revision": None,
        "counts": {},
        "storage": {},
    }


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the tick draft module")
def test_a_note_only_draft_persists_and_carries_the_stamp(tmp_path):
    r = _run_drafts(tmp_path, "noteOnlyDraftPersists")
    assert r["mirror"] == {"revision": "rev-3", "ticks": {}, "notes": {"T-3": "just an answer"}}
    assert r["reloaded"] == {"notes": [["T-3", "just an answer"]], "revision": "rev-3"}


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the tick draft module")
def test_a_note_free_draft_mirrors_exactly_revision_and_ticks(tmp_path):
    """The byte pin tests/test_tick_drafts.py asserts on the mirror: a draft
    that never touches a note must not grow a notes key."""
    r = _run_drafts(tmp_path, "noNotesMirrorShape")
    assert json.loads(r["mirror"]) == {"revision": None, "ticks": {"T-1": "done"}}


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the tick draft module")
def test_the_hostile_id_is_anordinary_note_key(tmp_path):
    r = _run_drafts(tmp_path, "protoNote")
    assert r["added"] is True
    assert r["notes"] == [["__proto__", "a note on the hostile id"]]
    assert r["count"] == 1
    assert r["reloaded"] == [["__proto__", "a note on the hostile id"]]


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the tick draft module")
def test_non_string_notes_and_ids_are_refused_by_the_store(tmp_path):
    r = _run_drafts(tmp_path, "nonStringNoteRefused")
    assert r["returns"] == [False, False, False, False]
    assert r["count"] == 0


SAVE_CASES = {
    "tick-and-note": {
        "ref": "LOG-1",
        "revision": "r1",
        "pendingTicks": [["T-a", "done"], ["T-b", {"state": "open", "note": "answered"}]],
        "notes": {"T-c": "note-only answer", "T-a": "note from the map"},
    },
    "plain-pair": {
        "ref": "LOG-1",
        "revision": "r1",
        "pendingTicks": [["T-a", "done"]],
    },
    "note-only": {
        "ref": "LOG-1",
        "revision": "r1",
        "pendingTicks": [],
        "notes": {"T-a": "just an answer"},
    },
    "nothing": {"ref": "LOG-1", "revision": "r1", "pendingTicks": [], "notes": {}},
    "state-null-note": {
        "ref": "LOG-1",
        "revision": "r1",
        "pendingTicks": [["T-a", {"state": None, "note": "open stays"}]],
    },
    "note-number": {
        "ref": "LOG-1",
        "revision": "r1",
        "pendingTicks": [["T-a", {"state": "done", "note": 7}]],
    },
    "notes-map-number": {
        "ref": "LOG-1",
        "revision": "r1",
        "pendingTicks": [["T-a", "done"]],
        "notes": {"T-a": 7},
    },
    "spec-empty": {
        "ref": "LOG-1",
        "revision": "r1",
        "pendingTicks": [["T-a", {}]],
    },
    "spec-bad-state": {
        "ref": "LOG-1",
        "revision": "r1",
        "pendingTicks": [["T-a", {"state": "closed", "note": "n"}]],
    },
}


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the save module")
def test_the_model_composes_the_note_bearing_pairs(tmp_path):
    cases = {}
    for name, case in SAVE_CASES.items():
        r = _node(
            tmp_path,
            SAVE_HARNESS,
            [os.path.join(STATIC, "tick-save.js").replace(os.sep, "/"), "build", json.dumps(case)],
        )
        cases[name] = r["result"]
    built = cases["tick-and-note"]
    assert built["ok"] is True
    assert set(built["body"]) == {"ticks", "expected_revision"}
    assert built["body"]["ticks"] == [
        ["T-a", {"state": "done", "note": "note from the map"}],
        ["T-b", {"state": "open", "note": "answered"}],
        ["T-c", {"note": "note-only answer"}],
    ]
    assert cases["plain-pair"]["body"]["ticks"] == [["T-a", "done"]]
    assert cases["note-only"]["ok"] is True
    assert cases["note-only"]["body"]["ticks"] == [["T-a", {"note": "just an answer"}]]
    assert cases["nothing"]["ok"] is False
    assert "nothing to save" in cases["nothing"]["reason"]
    assert cases["state-null-note"]["body"]["ticks"] == [["T-a", {"note": "open stays"}]]
    for junk in ("note-number", "notes-map-number", "spec-empty", "spec-bad-state"):
        assert cases[junk]["ok"] is False, junk
        assert "path" not in cases[junk]


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the save module")
def test_keep_mine_carries_the_note_of_a_row_that_still_exists(tmp_path):
    case = {
        "revision": "rev-1",
        "pendingTicks": [["T-a", "done"], ["T-gone", {"state": "done", "note": "n"}]],
        "current": {
            "revision": "rev-2",
            "rows": [{"taskId": "T-a", "state": "open", "text": "First."}],
        },
        "notes": {"T-a": "my answer", "T-gone": "an answer to a vanished row"},
    }
    r = _node(
        tmp_path,
        SAVE_HARNESS,
        [os.path.join(STATIC, "tick-save.js").replace(os.sep, "/"), "choices", json.dumps(case)],
    )
    choices = r["choices"]
    assert choices["keepMine"]["notes"] == {"T-a": "my answer"}
    assert choices["keepMine"]["ticks"] == [["T-a", "done"]]
    assert choices["keepMine"]["dropped"] == ["T-gone"]
    assert "T-a (note): my answer" in choices["copyOut"]["text"]
    assert "T-gone (note)" in choices["copyOut"]["text"]


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served save seam")
def test_the_seam_posts_notes_and_keep_mine_restamps_them(tmp_path):
    harness = tmp_path / "seam.mjs"
    harness.write_text(
        SEAM_HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/"))),
        encoding="utf-8",
        newline="",
    )
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", harness.read_text(encoding="utf-8")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-4000:]
    results = json.loads(proc.stdout.strip().splitlines()[-1])
    for name in ("saveWithNote", "noteOnlySave", "keepMineNote"):
        assert "harnessError" not in results[name], results[name].get("harnessError")

    saved = results["saveWithNote"]
    assert saved["post"]["ticks"] == [["T-alpha", {"state": "done", "note": "resolved by rev C"}]]
    assert saved["post"]["expected_revision"] == "REV-0"
    assert saved["reloads"] == 1
    assert saved["pending"] == 0

    note_only = results["noteOnlySave"]
    assert note_only["hidden"] is False  # a drafted note opens the Save
    assert note_only["post"]["ticks"] == [["T-alpha", {"note": "answer: the 36 V case holds"}]]
    assert note_only["reloads"] == 1

    mine = results["keepMineNote"]
    assert mine["revision"] == "REV-9"
    assert mine["ticks"] == [["T-alpha", "done"]]
    assert mine["notes"] == [["T-alpha", "keep my answer"]]
    assert mine["reloads"] == 1


# ----------------------------------------------------------- the pane glue --
# source pins over taskpane-ticks.js (the DOM row UI itself is browser-
# verified, tests/test_task_pane_tick_ui.py's posture).

def _glue_code():
    with open(os.path.join(STATIC, "taskpane-ticks.js"), encoding="utf-8") as fh:
        return strip_js_comments(fh.read())


def test_the_glue_grows_the_inline_note_ui_from_the_stores_pure_surface():
    code = _glue_code()
    for name in ("setNote", "pendingNotes", "data-refdes-task-note"):
        assert name in code, f"the glue never uses {name!r}"
    assert "refdes-taskpane-note" in code
    assert "'Note'" in code and "'Edit note'" in code


def test_the_glues_discard_resets_the_note_inputs():
    code = _glue_code()
    assert "ui.input.value = ui.original" in code, (
        "Discard must return the note inputs to what the file rendered"
    )
