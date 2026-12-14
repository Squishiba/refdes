"""The left column's scope row, attention line and filters (W2b, D2/D4).

This replaces tests/test_editor_browse_tree.py. The #502 workspace -> board ->
type tree is gone; its one job -- group the project by those three dimensions
-- is now a row of native <select>s fed by the SAME second `/api/items`
request (``treeQuery`` drops the grouping filters and asks for limit=1), with
the same cache and stale guard in app.js.

Assertions that moved here from the old tree file:
- the tree's structure/highlight/open-on-path tests -> option lists, counts,
  hidden single-value levels and the "set" style below;
- each tree click's exact filter object -> the exact filter object each
  <select> change and the "clear" link produce;
- treeQuery (second request) and the pending/failure block path -> kept here
  unchanged, renamed to scope;
- the sidebar headings assertion -> the Filters disclosure's headings.

The module is driven under node with the small DOM stub the other served-module
tests use (tests/test_editor_left_column.py, test_editor_font_setting.py). The
last block boots the real app.js over a fetch stub to pin the request rules:
exactly two `/api/items` calls per load, one on a grouping (scope) change, and
two again when a non-grouping filter changes.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from urllib.parse import parse_qs, urlsplit

import pytest

STATIC = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "refdes", "serve", "static"
)

NODE = shutil.which("node")
NODE_TIMEOUT_S = 120

HARNESS = r"""
const STATIC = __STATIC__;
const url = (name) => `file://${STATIC}/${name}`;

class FakeNode {
  constructor(tag) {
    this.tagName = String(tag || '').toUpperCase();
    this.children = [];
    this.attrs = {};
    this.dataset = {};
    this.listeners = {};
    this.parentNode = null;
    this._text = '';
    this.value = '';
    this.type = '';
    this.hidden = false;
    this.disabled = false;
  }

  set className(value) { this._cls = String(value); }
  get className() { return this._cls || ''; }
  _classes() { return (this.className || '').split(/\s+/).filter(Boolean); }
  get classList() {
    const self = this;
    return {
      add(...names) {
        const set = new Set(self._classes());
        for (const name of names) set.add(name);
        self._cls = [...set].join(' ');
      },
      remove(...names) {
        const drop = new Set(names);
        self._cls = self._classes().filter((n) => !drop.has(n)).join(' ');
      },
      contains(name) { return self._classes().includes(name); },
      toggle(name, force) {
        const on = force === undefined ? !self._classes().includes(name) : Boolean(force);
        if (on) self.classList.add(name);
        else self.classList.remove(name);
        return on;
      },
    };
  }

  set textContent(value) { this._text = String(value); this.children = []; }
  get textContent() {
    return this.children.length
      ? this.children.map((child) => child.textContent).join('')
      : this._text;
  }

  appendChild(child) {
    child.parentNode = this;
    this.children.push(child);
    return child;
  }
  replaceChild(newChild, oldChild) {
    const at = this.children.indexOf(oldChild);
    if (at >= 0) this.children[at] = newChild;
    newChild.parentNode = this;
    oldChild.parentNode = null;
    return oldChild;
  }

  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) { this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn); }
  dispatch(type, event = {}) {
    const detail = Object.assign({ type, target: this }, event);
    this.lastEvent = detail;
    for (const fn of this.listeners[type] || []) fn(detail);
  }
  click() { this.dispatch('click'); }
  querySelectorAll() { return []; }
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
function hasClass(node, cls) { return Boolean(node) && (node.className || '').split(/\s+/).includes(cls); }

function storageStub(initial) {
  const map = new Map(Object.entries(initial || {}));
  return {
    getItem(key) { return map.has(key) ? map.get(key) : null; },
    setItem(key, value) { map.set(key, String(value)); },
    removeItem(key) { map.delete(key); },
    clear() { map.clear(); },
    keys() { return [...map.keys()]; },
  };
}

globalThis.document = { createElement: (tag) => new FakeNode(tag) };
globalThis.window = { addEventListener: () => {} };
globalThis.localStorage = storageStub();
globalThis.location = { origin: 'http://127.0.0.1:8815', pathname: '/edit/' };

const filters = await import(url('filters.js'));

const WITH_WORKSPACES = [
  { workspace: 'alpha', board: 'board-a', type: 'requirement', prefix: 'REQ', count: 2 },
  { workspace: 'alpha', board: 'board-b', type: 'decision', prefix: 'DEC', count: 1 },
  { workspace: 'beta', board: null, type: 'note', prefix: 'NOTE', count: 1 },
  { workspace: 'beta', board: null, type: 'bare', prefix: null, count: 1 },
];
const NO_WORKSPACES = [
  { workspace: null, board: 'board-a', type: 'requirement', prefix: 'REQ', count: 2 },
  { workspace: null, board: 'board-b', type: 'decision', prefix: 'DEC', count: 1 },
  { workspace: null, board: null, type: 'note', prefix: 'NOTE', count: 1 },
];
const SINGLE_BOARD = [
  { workspace: null, board: 'board-a', type: 'requirement', prefix: 'REQ', count: 2 },
  { workspace: null, board: 'board-a', type: 'note', prefix: null, count: 3 },
];
const NULL_BOARDS_ONLY = [
  { workspace: null, board: null, type: 'requirement', prefix: 'REQ', count: 2 },
  { workspace: null, board: null, type: 'note', prefix: null, count: 1 },
];

const PAYLOAD = {
  facets: {
    stage: { open: 1 }, check: { fail: 2 }, blocked: { no: 2 },
    tag: { power: 1 }, file: { 'items/all.yaml': 2 },
  },
};

function optionInfo(select) {
  return select.children
    .filter((child) => child.tagName === 'OPTION')
    .map((option) => ({
      text: option.textContent,
      value: option.value,
      disabled: Boolean(option.disabled),
    }));
}
function scopeInfo(container) {
  const selects = findAll(container, 'scope-select');
  return selects.map((select) => ({
    level: select.dataset.level,
    value: select.value,
    set: hasClass(select, 'set'),
    options: optionInfo(select),
  }));
}
function renderScope(groups, active) {
  const calls = [];
  const root = new FakeNode('div');
  filters.renderScope(root, groups, active, (next) => calls.push(next));
  return { root, calls, selects: scopeInfo(root) };
}
function findByLevel(root, level) {
  return findAll(root, 'scope-select').find((select) => select.dataset.level === level);
}
function changeAndNext(groups, active, level, value) {
  const { root, calls } = renderScope(groups, active);
  const select = findByLevel(root, level);
  if (!select) throw new Error(`no ${level} select`);
  select.value = value;
  select.dispatch('change');
  return calls;
}
function chipTexts(root) {
  return findAll(root, 'attention-chip').map((chip) => ({ text: chip.textContent, active: hasClass(chip, 'active') }));
}
function renderSidebar(groups, active, payload) {
  const calls = [];
  const box = new FakeNode('div');
  const block = filters.renderSidebar(box, payload || PAYLOAD, groups, active || {}, (next) => calls.push(next));
  return { box, block, calls };
}
function headings(root) {
  return findAll(root, 'facet').map((block) => {
    const h = block.children.find((child) => child.tagName === 'H3');
    return h ? h.textContent : null;
  });
}

const results = {};

// ---- option lists, counts, hidden levels, nulls, prefixes -----------------
{
  const { root, selects } = renderScope(WITH_WORKSPACES, {});
  results.withWorkspaces = { selects, levels: filters.scopeLevels(WITH_WORKSPACES) };
}
{
  const { root, selects } = renderScope(NO_WORKSPACES, {});
  results.noWorkspaces = { selects, levels: filters.scopeLevels(NO_WORKSPACES) };
}
{
  const { selects } = renderScope(SINGLE_BOARD, {});
  results.singleBoard = { selects, levels: filters.scopeLevels(SINGLE_BOARD) };
}
{
  const { selects } = renderScope(NULL_BOARDS_ONLY, {});
  results.nullBoards = { selects, levels: filters.scopeLevels(NULL_BOARDS_ONLY) };
}
{
  // Counts follow the levels above: board options under a chosen workspace and
  // type options under the chosen workspace/board.
  results.narrowed = {
    workspace: renderScope(WITH_WORKSPACES, { workspace: 'alpha' }).selects,
    board: renderScope(WITH_WORKSPACES, { workspace: 'alpha', board: 'board-a' }).selects,
    boardOnly: renderScope(WITH_WORKSPACES, { board: 'board-a' }).selects,
  };
}
{
  const { selects } = renderScope(WITH_WORKSPACES, {
    workspace: 'alpha', board: 'board-a', type: 'requirement',
  });
  results.selected = selects;
}
{
  // A pending request and a failed request render a note and no selects; the
  // rest of the sidebar still renders.
  const pending = renderScope(undefined, {});
  const failed = renderScope(null, {});
  results.pending = {
    note: (find(pending.root, 'scope-note') || {}).textContent || null,
    selects: pending.selects.length,
  };
  results.failure = {
    note: (find(failed.root, 'scope-note') || {}).textContent || null,
    selects: failed.selects.length,
  };
}

// ---- selecting, clearing and changing a level ----------------------------
results.clicks = {
  workspaceSets: changeAndNext(WITH_WORKSPACES, {}, 'workspace', 'alpha'),
  workspaceClearsLowerGone: changeAndNext(WITH_WORKSPACES,
    { workspace: 'beta', type: 'note' }, 'workspace', 'alpha'),
  workspaceClearsBoardAndType: changeAndNext(WITH_WORKSPACES,
    { workspace: 'alpha', board: 'board-b', type: 'decision' }, 'workspace', 'beta'),
  boardSets: changeAndNext(WITH_WORKSPACES, {}, 'board', 'board-b'),
  boardClearsGoneType: changeAndNext(WITH_WORKSPACES,
    { board: 'board-a', type: 'requirement' }, 'board', 'board-b'),
  boardKeepsTypeThatStillExists: changeAndNext(WITH_WORKSPACES,
    { board: 'board-a', type: 'requirement' }, 'board', ''),
  typeSets: changeAndNext(WITH_WORKSPACES, { workspace: 'alpha' }, 'type', 'decision'),
  typeClears: changeAndNext(WITH_WORKSPACES,
    { workspace: 'alpha', type: 'decision' }, 'type', ''),
  scopeFilterRemovedAfterChange: changeAndNext(NO_WORKSPACES,
    { board: 'board-a', type: 'requirement' }, 'board', 'board-b'),
};

{
  const { root, calls } = renderScope(WITH_WORKSPACES, {
    workspace: 'alpha', board: 'board-a', type: 'requirement', stage: 'open',
  });
  const clear = find(root, 'scope-clear');
  clear.click();
  results.clear = calls;
}
{
  const { root } = renderScope(WITH_WORKSPACES, {});
  results.noClearWhenUnset = find(root, 'scope-clear') === null;
  results.clearPresentWhenSet = find(renderScope(WITH_WORKSPACES, { board: 'board-a' }).root, 'scope-clear') !== null;
}

// ---- attention line -------------------------------------------------------
{
  const box = new FakeNode('div');
  const calls = [];
  const panel = new FakeNode('div');
  filters.renderAttention(box, PAYLOAD, {}, (next) => calls.push(next), panel, storageStub());
  results.attention = { chips: chipTexts(box), calls };
  for (const chip of findAll(box, 'attention-chip')) chip.click();
  results.attention.afterClicks = calls;
}
{
  const box = new FakeNode('div');
  filters.renderAttention(box, PAYLOAD, { check: 'fail' }, () => {}, new FakeNode('div'), storageStub());
  results.attentionActive = chipTexts(box);
}
{
  const box = new FakeNode('div');
  filters.renderAttention(box, { facets: { stage: { open: 0 }, check: { fail: 0 } } },
    {}, () => {}, new FakeNode('div'), storageStub());
  results.attentionZero = {
    chips: chipTexts(box),
    empty: (find(box, 'attention-empty') || {}).textContent || null,
  };
}
{
  // Counts come from the list payload's facets, not from the groups fixture.
  const box = new FakeNode('div');
  filters.renderAttention(box, { facets: { stage: { open: 7 }, check: { fail: 4 } } },
    {}, () => {}, new FakeNode('div'), storageStub());
  results.attentionFacets = chipTexts(box);
}

// ---- Filters disclosure persistence --------------------------------------
{
  const store = storageStub();
  const first = new FakeNode('div');
  const panel = new FakeNode('div');
  filters.renderAttention(first, PAYLOAD, {}, () => {}, panel, store);
  const toggle = find(first, 'filters-toggle');
  results.disclosure = {
    closed: {
      hidden: panel.hidden,
      text: toggle.textContent,
      expanded: toggle.getAttribute('aria-expanded'),
    },
  };
  toggle.click();
  results.disclosure.opened = {
    hidden: panel.hidden,
    text: toggle.textContent,
    expanded: toggle.getAttribute('aria-expanded'),
    stored: store.getItem('refdes.editor.filtersopen'),
  };
  const again = new FakeNode('div');
  const panel2 = new FakeNode('div');
  filters.renderAttention(again, PAYLOAD, {}, () => {}, panel2, store);
  results.disclosure.reopened = {
    hidden: panel2.hidden,
    text: find(again, 'filters-toggle').textContent,
  };
  find(again, 'filters-toggle').click();
  results.disclosure.closedAgain = {
    hidden: panel2.hidden,
    stored: store.getItem('refdes.editor.filtersopen'),
  };
}

// ---- the sidebar's parts --------------------------------------------------
{
  const { box, block } = renderSidebar(WITH_WORKSPACES, {});
  results.sidebar = {
    hasSearch: find(box, 'search-filter') !== null,
    searchPlaceholder: (find(box, 'search-filter') || {}).getAttribute
      ? find(box, 'search-filter').getAttribute('placeholder') : null,
    scopeSelects: findAll(box, 'scope-select').length,
    scopeReturned: Boolean(block && hasClass(block, 'scope-block')),
    headings: headings(box),
    textInputs: findAll(box, 'text-filter').length,
    hasBrowse: findAll(box, 'browse-node').length,
  };
  const broken = renderSidebar(null, {});
  results.sidebarFailure = {
    note: (find(broken.box, 'scope-note') || {}).textContent || null,
    hasBrowse: findAll(broken.box, 'browse-node').length,
    headings: headings(broken.box),
  };
  const loading = renderSidebar(undefined, {});
  results.sidebarLoading = {
    note: (find(loading.box, 'scope-note') || {}).textContent || null,
    scopeSelects: findAll(loading.box, 'scope-select').length,
    headings: headings(loading.box),
  };
}
{
  // updateScope replaces only the scope block; the other blocks and the list
  // are never delayed by the second request.
  const { box, block } = renderSidebar(undefined, {});
  const before = box.children.slice();
  const at = before.indexOf(block);
  const updated = filters.updateScope(block, WITH_WORKSPACES, {}, () => {});
  const after = box.children.slice();
  results.updateScope = {
    replaced: updated !== block,
    sameLength: before.length === after.length,
    othersUntouched: before.every((node, i) => (i === at ? after[i] === updated : after[i] === node)),
    selects: findAll(updated, 'scope-select').length,
    heading: hasClass(updated, 'scope-block'),
  };
  const failed = filters.updateScope(updated, null, {}, () => {});
  results.updateScope.failedNote = (find(failed, 'scope-note') || {}).textContent || null;
  const orphan = new FakeNode('div');
  orphan.className = 'scope-block';
  results.updateScope.orphanReturned = filters.updateScope(orphan, WITH_WORKSPACES, {}, () => {}) === orphan;
}

// ---- active non-scope filter chips ---------------------------------------
{
  const active = {
    workspace: 'alpha', board: 'board-a', type: 'requirement',
    stage: 'open', tag: 'power', q: 'rail',
  };
  const { box, calls } = renderSidebar(WITH_WORKSPACES, active);
  results.activeChips = {
    texts: findAll(box, 'active-chip-label').map((node) => node.textContent),
    count: findAll(box, 'active-chip').length,
  };
  const tagChip = findAll(box, 'active-chip').find((chip) => find(chip, 'active-chip-label').textContent.startsWith('tag:'));
  find(tagChip, 'active-chip-remove').click();
  results.activeChips.afterRemove = calls;
}

// ---- the Entry number filter ---------------------------------------------
{
  results.numberParams = {
    parsedWithType: filters.parseFilters('#/items?type=log&number=42'),
    parsedRange: filters.parseFilters('#/items?number=10-20'),
    parsedEmpty: filters.parseFilters('#/items?type=log&number='),
    queryWithType: filters.filterQuery({ type: 'log', number: '42' }),
    queryRange: filters.filterQuery({ number: '10-20' }),
  };
}
{
  const { box, calls } = renderSidebar(WITH_WORKSPACES, { type: 'log', q: 'rail' });
  const input = findAll(box, 'text-filter').find((node) => node.getAttribute('aria-label') === 'Entry number');
  results.numberFilter = { present: input !== undefined, initial: input ? input.value : null };
  input.value = '42';
  input.dispatch('change');
  input.value = '  10-20  ';
  input.dispatch('change');
  results.numberFilter.calls = calls;
}
{
  const { box, calls } = renderSidebar(WITH_WORKSPACES, { type: 'log', number: '42' });
  const input = findAll(box, 'text-filter').find((node) => node.getAttribute('aria-label') === 'Entry number');
  results.numberFilter.current = input.value;
  input.value = '';
  input.dispatch('change');
  results.numberFilter.afterClear = calls;
}
{
  const { box, calls } = renderSidebar(WITH_WORKSPACES, { type: 'log', number: '42' });
  const numberChip = findAll(box, 'active-chip').find((chip) => (
    find(chip, 'active-chip-label').textContent.startsWith('number:')
  ));
  results.numberChip = {
    panels: findAll(box, 'active-filters').length,
    labels: findAll(box, 'active-chip-label').map((node) => node.textContent),
    present: numberChip !== undefined,
    removeLabel: numberChip ? find(numberChip, 'active-chip-remove').getAttribute('aria-label') : null,
  };
  if (numberChip) find(numberChip, 'active-chip-remove').click();
  results.numberChip.afterRemove = calls;
}

// ---- the second request is unchanged -------------------------------------
results.treeQuery = {
  empty: filters.treeQuery({}),
  full: filters.treeQuery({
    q: 'rail', type: 'requirement', board: 'board-a', workspace: 'alpha',
    tag: 'power', file: 'items/all.yaml', stage: 'open', check: 'pass',
    blocked: 'no', links_to: 'REQ-001', linked_from: 'k1', missing_verb: 'satisfies',
  }),
  number: filters.treeQuery({
    number: '10-20', type: 'log', board: 'board-a', workspace: 'alpha', q: 'rail',
  }),
};

// ---- the real app.js: exactly two /api/items per load, cache on scope ----
{
  class AppNode extends FakeNode {}
  const byId = {};
  const idNode = (id) => (byId[id] || (byId[id] = new AppNode('div')));
  globalThis.document = {
    createElement: (tag) => new AppNode(tag),
    getElementById: idNode,
    querySelector: (sel) => (sel.includes('refdes-token') ? { content: 'tok' } : null),
  };
  const winListeners = {};
  globalThis.window = {
    addEventListener(type, fn) { (winListeners[type] ||= []).push(fn); },
    dispatchEvent() {},
  };
  globalThis.CustomEvent = class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } };
  globalThis.setInterval = () => 0;
  globalThis.location = { hash: '#/items', origin: 'http://127.0.0.1:8815', pathname: '/edit/' };
  globalThis.localStorage = storageStub();
  const fire = (type) => { for (const fn of winListeners[type] || []) fn({ type }); };

  const itemsPaths = [];
  const listPayload = {
    filters: {}, total: 0, limit: 500, items: [],
    facets: { stage: { open: 1 }, check: { fail: 0 } },
    facet_totals: {}, groups: WITH_WORKSPACES,
  };
  const ok = (payload) => ({ ok: true, status: 200, statusText: 'OK', json: async () => payload });
  globalThis.fetch = async (path) => {
    const target = String(path);
    if (target.startsWith('/api/revision')) return ok({ serial: 1, revision: 'rev-1', git: null });
    if (target.startsWith('/api/items')) {
      itemsPaths.push(target);
      return ok(listPayload);
    }
    return ok({});
  };

  const flush = async () => { for (let i = 0; i < 600; i++) await Promise.resolve(); };
  await import(url('app.js'));
  await flush();
  const boot = itemsPaths.slice();

  globalThis.location.hash = '#/items?workspace=alpha';
  fire('hashchange');
  await flush();
  const scope = itemsPaths.slice(boot.length);

  globalThis.location.hash = '#/items?workspace=alpha&q=rail';
  fire('hashchange');
  await flush();
  const search = itemsPaths.slice(boot.length + scope.length);

  results.requests = { boot, scope, search };
}

console.log(JSON.stringify(results));
"""


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    if NODE is None:
        pytest.skip("no node on PATH to run the served editor modules")
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    harness = tmp_path_factory.mktemp("scope-harness") / "harness.mjs"
    harness.write_text(script, encoding="utf-8", newline="")
    proc = subprocess.run(
        [NODE, str(harness)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, (
        f"node harness failed:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _select(selects, level):
    return next(select for select in selects if select["level"] == level)


def test_scope_levels_hide_a_single_value_workspace_or_board(results):
    assert results["withWorkspaces"]["levels"] == ["workspace", "board", "type"]
    assert results["noWorkspaces"]["levels"] == ["board", "type"]
    assert results["singleBoard"]["levels"] == ["type"]
    assert results["nullBoards"]["levels"] == ["type"]


def test_scope_option_lists_and_counts_with_workspaces(results):
    selects = results["withWorkspaces"]["selects"]
    workspace = _select(selects, "workspace")
    assert workspace["options"] == [
        {"text": "any workspace", "value": "", "disabled": False},
        {"text": "alpha (3)", "value": "alpha", "disabled": False},
        {"text": "beta (2)", "value": "beta", "disabled": False},
    ]
    board = _select(selects, "board")
    assert board["options"] == [
        {"text": "any board", "value": "", "disabled": False},
        {"text": "(no board) (2)", "value": "__null__", "disabled": True},
        {"text": "board-a (2)", "value": "board-a", "disabled": False},
        {"text": "board-b (1)", "value": "board-b", "disabled": False},
    ]
    type_select = _select(selects, "type")
    assert type_select["options"] == [
        {"text": "any type", "value": "", "disabled": False},
        {"text": "bare (1)", "value": "bare", "disabled": False},
        {"text": "DEC decision (1)", "value": "decision", "disabled": False},
        {"text": "NOTE note (1)", "value": "note", "disabled": False},
        {"text": "REQ requirement (2)", "value": "requirement", "disabled": False},
    ]


def test_scope_without_workspaces_starts_at_board(results):
    selects = results["noWorkspaces"]["selects"]
    assert [select["level"] for select in selects] == ["board", "type"]
    assert _select(selects, "board")["options"] == [
        {"text": "any board", "value": "", "disabled": False},
        {"text": "(no board) (1)", "value": "__null__", "disabled": True},
        {"text": "board-a (2)", "value": "board-a", "disabled": False},
        {"text": "board-b (1)", "value": "board-b", "disabled": False},
    ]
    assert _select(selects, "type")["options"] == [
        {"text": "any type", "value": "", "disabled": False},
        {"text": "DEC decision (1)", "value": "decision", "disabled": False},
        {"text": "NOTE note (1)", "value": "note", "disabled": False},
        {"text": "REQ requirement (2)", "value": "requirement", "disabled": False},
    ]


def test_scope_shows_only_type_when_the_project_has_one_board(results):
    selects = results["singleBoard"]["selects"]
    assert [select["level"] for select in selects] == ["type"]
    assert _select(selects, "type")["options"] == [
        {"text": "any type", "value": "", "disabled": False},
        {"text": "note (3)", "value": "note", "disabled": False},
        {"text": "REQ requirement (2)", "value": "requirement", "disabled": False},
    ]


def test_scope_with_only_null_boards_has_no_board_options(results):
    selects = results["nullBoards"]["selects"]
    assert [select["level"] for select in selects] == ["type"]


def test_counts_follow_the_levels_above(results):
    narrowed = results["narrowed"]
    board_under_alpha = _select(narrowed["workspace"], "board")
    assert board_under_alpha["options"] == [
        {"text": "any board", "value": "", "disabled": False},
        {"text": "board-a (2)", "value": "board-a", "disabled": False},
        {"text": "board-b (1)", "value": "board-b", "disabled": False},
    ]
    types_under_alpha = _select(narrowed["workspace"], "type")
    assert [option["text"] for option in types_under_alpha["options"]] == [
        "any type", "DEC decision (1)", "REQ requirement (2)",
    ]
    types_under_board = _select(narrowed["board"], "type")
    assert [option["text"] for option in types_under_board["options"]] == [
        "any type", "REQ requirement (2)",
    ]
    types_by_board_only = _select(narrowed["boardOnly"], "type")
    assert [option["text"] for option in types_by_board_only["options"]] == [
        "any type", "REQ requirement (2)",
    ]


def test_selected_values_get_the_set_style(results):
    selected = results["selected"]
    assert [(s["level"], s["value"], s["set"]) for s in selected] == [
        ("workspace", "alpha", True),
        ("board", "board-a", True),
        ("type", "requirement", True),
    ]


def test_pending_and_failed_scope_requests_render_a_note_and_no_selects(results):
    assert results["pending"] == {"note": "Loading scope\u2026", "selects": 0}
    assert results["failure"] == {"note": "Scope unavailable", "selects": 0}


def test_changing_a_level_produces_the_exact_filter_object(results):
    clicks = results["clicks"]
    assert clicks["workspaceSets"] == [{"workspace": "alpha"}]
    assert clicks["workspaceClearsLowerGone"] == [{"workspace": "alpha"}]
    assert clicks["workspaceClearsBoardAndType"] == [{"workspace": "beta"}]
    assert clicks["boardSets"] == [{"board": "board-b"}]
    assert clicks["boardClearsGoneType"] == [{"board": "board-b"}]
    assert clicks["boardKeepsTypeThatStillExists"] == [{"type": "requirement"}]
    assert clicks["typeSets"] == [{"workspace": "alpha", "type": "decision"}]
    assert clicks["typeClears"] == [{"workspace": "alpha"}]
    assert clicks["scopeFilterRemovedAfterChange"] == [{"board": "board-b"}]


def test_the_clear_link_resets_all_three_scope_levels_and_keeps_filters(results):
    assert results["clear"] == [{"stage": "open"}]
    assert results["noClearWhenUnset"] is True
    assert results["clearPresentWhenSet"] is True


def test_attention_chips_use_the_payload_facets_and_toggle_their_filter(results):
    attention = results["attention"]
    assert attention["chips"] == [
        {"text": "\u25cf 2 failing", "active": False},
        {"text": "\u25cf 1 open", "active": False},
    ]
    assert attention["afterClicks"] == [{"check": "fail"}, {"stage": "open"}]
    assert results["attentionActive"] == [
        {"text": "\u25cf 2 failing", "active": True},
        {"text": "\u25cf 1 open", "active": False},
    ]
    assert results["attentionFacets"] == [
        {"text": "\u25cf 4 failing", "active": False},
        {"text": "\u25cf 7 open", "active": False},
    ]


def test_attention_shows_a_muted_note_when_nothing_is_failing_or_open(results):
    got = results["attentionZero"]
    assert got["chips"] == []
    assert got["empty"] == "nothing failing or open here"


def test_the_filters_disclosure_remembers_open_or_closed(results):
    disclosure = results["disclosure"]
    assert disclosure["closed"] == {
        "hidden": True,
        "text": "\u25b8 Filters",
        "expanded": "false",
    }
    assert disclosure["opened"] == {
        "hidden": False,
        "text": "\u25be Filters",
        "expanded": "true",
        "stored": "1",
    }
    assert disclosure["reopened"] == {"hidden": False, "text": "\u25be Filters"}
    assert disclosure["closedAgain"] == {"hidden": True, "stored": "0"}


def test_the_sidebar_has_a_search_box_scope_and_every_old_facet_in_the_disclosure(results):
    got = results["sidebar"]
    assert got["hasSearch"] is True
    assert got["searchPlaceholder"] == "id, title, or tags"
    assert got["scopeSelects"] == 3
    assert got["scopeReturned"] is True
    assert got["headings"] == [
        "Coverage stage", "Check state", "Blocked", "Tag", "Source file",
        "Links to", "Linked from", "Missing link verb", "Entry number",
    ]
    assert got["textInputs"] == 5
    assert got["hasBrowse"] == 0


def test_a_failed_scope_request_keeps_the_other_facets(results):
    got = results["sidebarFailure"]
    assert got["note"] == "Scope unavailable"
    assert got["hasBrowse"] == 0
    assert "Coverage stage" in got["headings"]


def test_the_pending_scope_request_renders_a_note_without_selects(results):
    got = results["sidebarLoading"]
    assert got["note"] == "Loading scope\u2026"
    assert got["scopeSelects"] == 0
    assert "Source file" in got["headings"]


def test_update_scope_replaces_only_the_scope_block(results):
    got = results["updateScope"]
    assert got["replaced"] is True
    assert got["sameLength"] is True
    assert got["othersUntouched"] is True
    assert got["selects"] == 3
    assert got["heading"] is True
    assert got["failedNote"] == "Scope unavailable"
    assert got["orphanReturned"] is True


def test_active_non_scope_filters_are_removable_chips(results):
    got = results["activeChips"]
    assert got["count"] == 3
    assert got["texts"] == ["q: rail", "tag: power", "stage: open"]
    assert got["afterRemove"] == [
        {"workspace": "alpha", "board": "board-a", "type": "requirement", "stage": "open", "q": "rail"},
    ]


def test_second_request_drops_grouping_filters_keeps_the_rest_and_limits_to_one(results):
    query = results["treeQuery"]
    assert query["empty"] == "?limit=1"
    parsed = parse_qs(urlsplit("http://x/" + query["full"]).query)
    assert parsed == {
        "q": ["rail"],
        "tag": ["power"],
        "file": ["items/all.yaml"],
        "stage": ["open"],
        "check": ["pass"],
        "blocked": ["no"],
        "links_to": ["REQ-001"],
        "linked_from": ["k1"],
        "missing_verb": ["satisfies"],
        "limit": ["1"],
    }
    # `number` is not a grouping filter: the scope counts follow it.
    number = parse_qs(urlsplit("http://x/" + query["number"]).query)
    assert number == {"number": ["10-20"], "q": ["rail"], "limit": ["1"]}


def test_the_number_filter_survives_the_hash_round_trip(results):
    got = results["numberParams"]
    assert got["parsedWithType"] == {"type": "log", "number": "42"}
    assert got["parsedRange"] == {"number": "10-20"}
    assert got["parsedEmpty"] == {"type": "log"}
    assert parse_qs(urlsplit("http://x/" + got["queryWithType"]).query) == {
        "type": ["log"], "number": ["42"],
    }
    assert parse_qs(urlsplit("http://x/" + got["queryRange"]).query) == {"number": ["10-20"]}


def test_the_entry_number_input_shows_and_edits_the_number_filter(results):
    got = results["numberFilter"]
    assert got["present"] is True
    assert got["initial"] == ""
    assert got["calls"] == [
        {"type": "log", "q": "rail", "number": "42"},
        {"type": "log", "q": "rail", "number": "10-20"},
    ]
    assert got["current"] == "42"
    assert got["afterClear"] == [{"type": "log"}]


def test_the_number_filter_is_a_removable_active_chip(results):
    got = results["numberChip"]
    assert got["panels"] == 1
    assert got["labels"] == ["number: 42"]
    assert got["present"] is True
    assert got["removeLabel"] == "Remove number filter"
    assert got["afterRemove"] == [{"type": "log"}]


def test_a_load_makes_exactly_two_item_requests_and_scope_uses_the_cache(results):
    requests = results["requests"]
    assert len(requests["boot"]) == 2
    assert sum("limit=1" in path for path in requests["boot"]) == 1
    assert requests["scope"] == ["/api/items?workspace=alpha"]
    # A free-text change is not a grouping filter: the groups are refetched.
    assert len(requests["search"]) == 2
    assert any("q=rail" in path and "limit=1" in path for path in requests["search"])


def test_scope_css_is_the_slice_stylesheet_linked_after_style_css():
    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    assert "/edit/static/scope.css" in html
    assert html.index("/edit/static/style.css") < html.index("/edit/static/scope.css")
    with open(os.path.join(STATIC, "scope.css"), encoding="utf-8") as fh:
        css = fh.read()
    assert ".scope select.set" in css
    with open(os.path.join(STATIC, "style.css"), encoding="utf-8") as fh:
        style = fh.read()
    assert ".browse-" not in style, "the retired Browse tree CSS is still in style.css"
