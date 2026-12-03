"""The sidebar's Browse tree (src/refdes/serve/static/filters.js).

Type / board / workspace used to be three flat count facets. They are now one
workspace -> board -> type tree, fed from a SECOND `/api/items` request that
drops those three grouping filters (so the tree does not collapse after a
click) and asks for `limit=1` (the groups are computed over every match, not
the page).

This is the node-harness posture the served-module tests use (see
test_editor_font_setting.py): node imports the real filters.js with a tiny DOM
stub, then asserts the tree structure, the exact filter object each click
produces, and the second-request query.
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

// A browser event carries preventDefault/stopPropagation; the Browse row relies
// on both to keep a click from also toggling <summary>. Same pattern as
// tests/test_editor_format_bar.py's FakeEvent.
class FakeEvent {
  constructor(type, init) {
    this.type = type;
    Object.assign(this, init || {});
    this.defaultPrevented = false;
    this.propagationStopped = false;
  }
  preventDefault() { this.defaultPrevented = true; }
  stopPropagation() { this.propagationStopped = true; }
}
globalThis.Event = FakeEvent;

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
    this.open = false;
  }

  set className(value) { this._cls = String(value); }
  get className() { return this._cls || ''; }
  get classList() {
    const self = this;
    return {
      add(...names) {
        const set = new Set((self.className || '').split(/\s+/).filter(Boolean));
        for (const name of names) set.add(name);
        self.className = [...set].join(' ');
      },
      remove(...names) {
        const drop = new Set(names);
        self.className = (self.className || '').split(/\s+/).filter((n) => n && !drop.has(n)).join(' ');
      },
      contains(name) { return (self.className || '').split(/\s+/).includes(name); },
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
  dispatchEvent(type, event = {}) {
    // Always bubbles; stopPropagation is only recorded as a flag. If an
    // ancestor ever gains a click listener, teach the fake to honour it.
    const detail = event instanceof FakeEvent
      ? event
      : new FakeEvent(type, Object.assign({ target: this }, event));
    this.lastEvent = detail;
    for (const fn of this.listeners[type] || []) fn(detail);
    if (this.parentNode) this.parentNode.dispatchEvent(type, detail);
  }
  click() { this.dispatchEvent('click'); }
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
function labelOf(button) {
  const span = find(button, 'facet-label');
  return span ? span.textContent : null;
}
function countOf(button) {
  const span = find(button, 'facet-count');
  return span ? span.textContent : null;
}
function isActive(button) {
  return (button.className || '').split(/\s+/).includes('active');
}

globalThis.document = { createElement: (tag) => new FakeNode(tag) };
globalThis.window = { addEventListener: () => {} };

const { treeQuery, renderBrowse, renderSidebar, updateBrowse } = await import(url('filters.js'));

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
const LARGE = Array.from({ length: 13 }, (_, i) => ({
  workspace: 'alpha', board: 'board-a', type: `t${i}`, prefix: 'T', count: 1,
}));
const LARGE_NULL = Array.from({ length: 13 }, (_, i) => ({
  workspace: null, board: null, type: `t${i}`, prefix: 'T', count: 1,
}));
const LARGE_MULTI = [
  ...Array.from({ length: 7 }, (_, i) => ({
    workspace: 'alpha', board: 'board-a', type: `a${i}`, prefix: 'T', count: 1,
  })),
  ...Array.from({ length: 6 }, (_, i) => ({
    workspace: 'beta', board: 'board-b', type: `b${i}`, prefix: 'T', count: 1,
  })),
];
const MIXED = [
  { workspace: 'alpha', board: 'board-a', type: 'requirement', prefix: 'REQ', count: 1 },
  { workspace: null, board: 'board-a', type: 'requirement', prefix: 'REQ', count: 1 },
  { workspace: null, board: null, type: 'note', prefix: 'NOTE', count: 1 },
];
const BOUNDARY12 = Array.from({ length: 12 }, (_, i) => ({
  workspace: 'alpha', board: 'board-a', type: `t${i}`, prefix: 'T', count: 1,
}));

function branches(root) {
  return findAll(root, 'browse-node').map((node) => {
    const button = find(node, 'facet-value');
    return {
      level: node.dataset.browse,
      open: Boolean(node.open),
      label: labelOf(button),
      count: countOf(button),
      active: isActive(button),
    };
  });
}
function types(root) {
  return findAll(root, 'facet-value')
    .filter((button) => button.dataset.browse === 'type')
    .map((button) => ({
      workspace: button.dataset.workspace,
      board: button.dataset.board,
      type: button.dataset.type,
      label: labelOf(button),
      count: countOf(button),
      active: isActive(button),
    }));
}
function render(groups, filters) {
  const calls = [];
  const root = new FakeNode('div');
  renderBrowse(root, groups, filters, (next) => calls.push(next));
  return { root, calls };
}
function buttonFor(root, { workspace, board, type }) {
  return findAll(root, 'facet-value').find((button) =>
    button.dataset.browse === (type !== undefined ? 'type' : board !== undefined ? 'board' : 'workspace')
    && button.dataset.workspace === (workspace == null ? '' : workspace)
    && button.dataset.board === (board == null ? '' : board)
    && (type === undefined || button.dataset.type === type));
}
function clickAndNext(groups, filters, target) {
  const { root, calls } = render(groups, filters);
  const button = buttonFor(root, target);
  if (!button) throw new Error(`no button for ${JSON.stringify(target)}`);
  button.click();
  return calls;
}

const results = {};

{
  const { root } = render(WITH_WORKSPACES, {});
  results.withWorkspaces = { branches: branches(root), types: types(root) };
}

{
  const { root } = render(NO_WORKSPACES, {});
  results.noWorkspaces = { branches: branches(root), types: types(root) };
}

{
  const { root } = render(LARGE, {});
  results.largeClosed = branches(root);
}

{
  // The open-all boundary is inclusive at 12; an empty grouping is the "none"
  // note, not an error.
  const twelve = render(BOUNDARY12, {}).root;
  const empty = render([], {}).root;
  results.boundary = {
    twelve: branches(twelve),
    thirteen: results.largeClosed,
    largeCount: LARGE.length,
    emptyNote: (find(empty, 'muted') || {}).textContent || null,
    emptyRows: findAll(empty, 'browse-node').length,
  };
}

{
  const { root } = render(LARGE, { workspace: 'alpha', board: 'board-a' });
  results.largeActive = branches(root);
}

{
  // A type reached through a null board still opens its ancestors on a
  // deep link: the "(no board)" disclosure is on the active path even though
  // there is no board filter value to compare.
  const { root } = render(LARGE_NULL, { type: 't5' });
  results.nullActivePath = { branches: branches(root), types: types(root) };
}

{
  const { root } = render(WITH_WORKSPACES, {
    workspace: 'alpha', board: 'board-a', type: 'requirement',
  });
  results.highlight = {
    branches: branches(root),
    types: types(root),
  };
}

// Partial grouping deep links: an unset ancestor filter must match, or a
// bookmarked `?board=` / `?type=` highlights nothing and opens nothing.
{
  const { root } = render(WITH_WORKSPACES, { board: 'board-a' });
  results.partialBoardSmall = { branches: branches(root), types: types(root) };
}
{
  const { root } = render(WITH_WORKSPACES, { type: 'requirement' });
  results.partialTypeSmall = { branches: branches(root), types: types(root) };
}
{
  const { root } = render(LARGE, { board: 'board-a' });
  results.partialBoardLarge = branches(root);
}
{
  const { root } = render(LARGE, { type: 't5' });
  results.partialTypeLarge = { branches: branches(root), types: types(root) };
}
{
  const { root } = render(LARGE_MULTI, { board: 'board-a' });
  results.partialBoardMulti = branches(root);
}
{
  const { root } = render(LARGE_MULTI, { type: 'b2' });
  results.partialTypeMulti = { branches: branches(root), types: types(root) };
}

// Null workspace/board rows are honest text, not filter buttons.
{
  const { root, calls } = render(MIXED, {});
  const statics = findAll(root, 'browse-static').map((node) => ({
    tag: node.tagName,
    label: labelOf(node),
    count: countOf(node),
    title: node.getAttribute('title'),
  }));
  for (const node of findAll(root, 'browse-static')) node.click();
  results.staticRows = { statics, calls };
}

results.clicks = {
  workspaceSetsAndClears: clickAndNext(WITH_WORKSPACES,
    { type: 'note', board: 'board-b' }, { workspace: 'alpha' }),
  workspaceActiveClearsAll: clickAndNext(WITH_WORKSPACES,
    { workspace: 'alpha', board: 'board-a', type: 'note' }, { workspace: 'alpha' }),
  boardSetsWorkspaceAndClearsType: clickAndNext(WITH_WORKSPACES,
    { workspace: 'alpha', type: 'note' }, { workspace: 'alpha', board: 'board-a' }),
  boardActiveClearsBoardAndType: clickAndNext(WITH_WORKSPACES,
    { workspace: 'alpha', board: 'board-a', type: 'note' }, { workspace: 'alpha', board: 'board-a' }),
  typeSetsAll: clickAndNext(WITH_WORKSPACES,
    { workspace: 'alpha' }, { workspace: 'alpha', board: 'board-a', type: 'requirement' }),
  typeActiveClearsType: clickAndNext(WITH_WORKSPACES,
    { workspace: 'alpha', board: 'board-a', type: 'requirement' },
    { workspace: 'alpha', board: 'board-a', type: 'requirement' }),
  noWorkspaceBoard: clickAndNext(NO_WORKSPACES,
    {}, { workspace: null, board: 'board-a' }),
  noWorkspaceType: clickAndNext(NO_WORKSPACES,
    {}, { workspace: null, board: 'board-a', type: 'requirement' }),
  noWorkspaceBoardActive: clickAndNext(NO_WORKSPACES,
    { board: 'board-a', type: 'note' }, { workspace: null, board: 'board-a' }),
  noWorkspaceTypeActive: clickAndNext(NO_WORKSPACES,
    { board: 'board-a', type: 'requirement' },
    { workspace: null, board: 'board-a', type: 'requirement' }),
};

// Clicking through a static null branch drops the null dimension: no null
// filter is set, and a stale workspace/board/type in the starting filters goes.
results.nullBranchClicks = {
  typeUnderNoBoard: clickAndNext(WITH_WORKSPACES, {},
    { workspace: 'beta', board: null, type: 'note' }),
  boardUnderNoWorkspace: clickAndNext(MIXED,
    { workspace: 'alpha', type: 'note' }, { workspace: null, board: 'board-a' }),
  typeUnderNoWorkspaceBoard: clickAndNext(MIXED,
    { workspace: 'alpha', board: 'board-b', type: 'note' },
    { workspace: null, board: 'board-a', type: 'requirement' }),
  typeUnderNoWorkspaceNoBoard: clickAndNext(MIXED,
    { workspace: 'alpha', board: 'board-a', type: 'requirement' },
    { workspace: null, board: null, type: 'note' }),
};

results.partialClicks = {
  // A highlighted row on a partial deep link must clear, not narrow: the
  // click's active test is the same predicate that drew it highlighted.
  boardActivePartial: clickAndNext(WITH_WORKSPACES,
    { board: 'board-a', stage: 'open' }, { workspace: 'alpha', board: 'board-a' }),
  typeActivePartial: clickAndNext(WITH_WORKSPACES,
    { type: 'requirement', stage: 'open' },
    { workspace: 'alpha', board: 'board-a', type: 'requirement' }),
};

results.treeQuery = {
  empty: treeQuery({}),
  full: treeQuery({
    q: 'rail', type: 'requirement', board: 'board-a', workspace: 'alpha',
    tag: 'power', file: 'items/all.yaml', stage: 'open', check: 'pass',
    blocked: 'no', links_to: 'REQ-001', linked_from: 'k1', missing_verb: 'satisfies',
  }),
};

{
  const payload = {
    facets: {
      stage: { open: 2 }, check: { none: 3 }, blocked: { no: 3 },
      tag: { power: 1 }, file: { 'items/all.yaml': 3 },
    },
  };
  const sidebar = new FakeNode('div');
  renderSidebar(sidebar, payload, WITH_WORKSPACES, {}, () => {});
  results.sidebar = {
    headings: findAll(sidebar, 'facet').map((block) => {
      const h = block.children.find((child) => child.tagName === 'H3');
      return h ? h.textContent : null;
    }),
    hasTree: findAll(sidebar, 'browse-node').length,
  };
  const broken = new FakeNode('div');
  renderSidebar(broken, payload, null, {}, () => {});
  results.failure = {
    note: (findAll(broken, 'muted').map((node) => node.textContent)).find((text) => text.toLowerCase().includes('browse')) || null,
    headings: findAll(broken, 'facet').map((block) => {
      const h = block.children.find((child) => child.tagName === 'H3');
      return h ? h.textContent : null;
    }),
    hasTree: findAll(broken, 'browse-node').length,
  };
}

// The pending tree state and the block-fill path app.js uses.
{
  const payload = {
    facets: {
      stage: { open: 2 }, check: { none: 3 }, blocked: { no: 3 },
      tag: { power: 1 }, file: { 'items/all.yaml': 3 },
    },
  };
  const container = new FakeNode('div');
  const block = renderSidebar(container, payload, undefined, {}, () => {});
  results.loading = {
    note: (find(block, 'browse-note') || {}).textContent || null,
    hasTree: findAll(block, 'browse-node').length,
    headings: findAll(container, 'facet').map((node) => {
      const h = node.children.find((child) => child.tagName === 'H3');
      return h ? h.textContent : null;
    }),
    textInputs: findAll(container, 'text-filter').length,
  };

  const before = container.children.slice();
  const browseAt = before.indexOf(block);
  const updated = updateBrowse(block, WITH_WORKSPACES, {}, () => {});
  const after = container.children.slice();
  results.updateBrowse = {
    replaced: updated !== block,
    sameLength: before.length === after.length,
    othersUntouched: before.every((node, i) => (i === browseAt ? after[i] === updated : after[i] === node)),
    treeRows: findAll(updated, 'browse-node').length,
    heading: updated.children.find((child) => child.tagName === 'H3').textContent,
  };
  const failed = updateBrowse(updated, null, {}, () => {});
  results.updateBrowse.failedNote = (find(failed, 'browse-note') || {}).textContent || null;
  results.updateBrowse.failedRows = findAll(failed, 'browse-node').length;
  const orphan = new FakeNode('div');
  orphan.className = 'facet browse';
  results.updateBrowse.orphanReturned = updateBrowse(orphan, WITH_WORKSPACES, {}, () => {}) === orphan;
}

{
  const { root } = render(WITH_WORKSPACES, {});
  const button = buttonFor(root, { workspace: 'alpha' });
  button.click();
  const statics = findAll(root, 'browse-static');
  statics[0].click();
  results.clickEvent = {
    row: {
      defaultPrevented: Boolean(button.lastEvent.defaultPrevented),
      propagationStopped: Boolean(button.lastEvent.propagationStopped),
    },
    static: {
      defaultPrevented: Boolean(statics[0].lastEvent.defaultPrevented),
      propagationStopped: Boolean(statics[0].lastEvent.propagationStopped),
    },
  };
}

console.log(JSON.stringify(results));
"""


@pytest.fixture(scope="module")
def results():
    if NODE is None:
        pytest.skip("no node on PATH to run the served editor modules")
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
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


def test_tree_structure_with_workspaces_null_board_and_null_prefix(results):
    got = results["withWorkspaces"]
    assert got["branches"] == [
        {"level": "workspace", "open": True, "label": "alpha", "count": "3", "active": False},
        {"level": "board", "open": True, "label": "board-a", "count": "2", "active": False},
        {"level": "board", "open": True, "label": "board-b", "count": "1", "active": False},
        {"level": "workspace", "open": True, "label": "beta", "count": "2", "active": False},
        {"level": "board", "open": True, "label": "(no board)", "count": "2", "active": False},
    ]
    assert got["types"] == [
        {"workspace": "alpha", "board": "board-a", "type": "requirement", "label": "REQ  requirement", "count": "2", "active": False},
        {"workspace": "alpha", "board": "board-b", "type": "decision", "label": "DEC  decision", "count": "1", "active": False},
        {"workspace": "beta", "board": "", "type": "bare", "label": "bare", "count": "1", "active": False},
        {"workspace": "beta", "board": "", "type": "note", "label": "NOTE  note", "count": "1", "active": False},
    ]


def test_tree_omits_the_workspace_level_when_every_workspace_is_null(results):
    got = results["noWorkspaces"]
    assert [b["level"] for b in got["branches"]] == ["board", "board", "board"]
    assert [b["label"] for b in got["branches"]] == ["(no board)", "board-a", "board-b"]
    assert [t["label"] for t in got["types"]] == ["NOTE  note", "REQ  requirement", "DEC  decision"]


def test_open_levels_follow_the_active_path_when_the_tree_is_large(results):
    assert all(not b["open"] for b in results["largeClosed"])
    active = {b["label"]: b["open"] for b in results["largeActive"]}
    assert active == {"alpha": True, "board-a": True}


def test_a_deep_link_opens_a_null_board_on_the_active_path(results):
    got = results["nullActivePath"]
    assert got["branches"] == [
        {"level": "board", "open": True, "label": "(no board)", "count": "13", "active": False},
    ]
    active = [t for t in got["types"] if t["active"]]
    assert len(active) == 1 and active[0]["type"] == "t5"


def test_active_path_is_highlighted(results):
    got = results["highlight"]
    assert [b["active"] for b in got["branches"]] == [True, True, False, False, False]
    assert [t["active"] for t in got["types"]] == [True, False, False, False]


def test_partial_board_deep_link_highlights_the_board_without_a_workspace_filter(results):
    got = results["partialBoardSmall"]
    assert [b["active"] for b in got["branches"]] == [False, True, False, False, False]
    assert all(b["open"] for b in got["branches"])
    assert [t["active"] for t in got["types"]] == [False, False, False, False]


def test_partial_type_deep_link_highlights_the_type_without_ancestor_filters(results):
    got = results["partialTypeSmall"]
    assert [b["active"] for b in got["branches"]] == [False, False, False, False, False]
    assert all(b["open"] for b in got["branches"])
    assert [t["active"] for t in got["types"]] == [True, False, False, False]


def test_partial_board_deep_link_opens_the_path_on_a_large_tree(results):
    got = results["partialBoardLarge"]
    assert [(b["label"], b["open"], b["active"]) for b in got] == [
        ("alpha", True, False),
        ("board-a", True, True),
    ]


def test_partial_type_deep_link_opens_the_path_on_a_large_tree(results):
    got = results["partialTypeLarge"]
    assert [(b["label"], b["open"], b["active"]) for b in got["branches"]] == [
        ("alpha", True, False),
        ("board-a", True, False),
    ]
    assert [t["type"] for t in got["types"] if t["active"]] == ["t5"]


def test_partial_board_deep_link_matches_only_the_selected_board_across_workspaces(results):
    got = results["partialBoardMulti"]
    assert [(b["label"], b["open"], b["active"]) for b in got] == [
        ("alpha", True, False),
        ("board-a", True, True),
        ("beta", False, False),
        ("board-b", False, False),
    ]


def test_partial_type_deep_link_opens_only_the_branch_that_holds_it(results):
    got = results["partialTypeMulti"]
    assert [(b["label"], b["open"], b["active"]) for b in got["branches"]] == [
        ("alpha", False, False),
        ("board-a", False, False),
        ("beta", True, False),
        ("board-b", True, False),
    ]
    assert [t["type"] for t in got["types"] if t["active"]] == ["b2"]


def test_null_workspace_and_board_rows_are_static_text_not_filters(results):
    got = results["staticRows"]
    assert got["statics"] == [
        {
            "tag": "SPAN",
            "label": "(no workspace)",
            "count": "2",
            "title": "items with no workspace; the filter has no null value",
        },
        {
            "tag": "SPAN",
            "label": "(no board)",
            "count": "1",
            "title": "items with no board; the filter has no null value",
        },
    ]
    assert got["calls"] == []


def test_each_click_produces_the_exact_filter_object(results):
    clicks = results["clicks"]
    assert clicks["workspaceSetsAndClears"] == [{"workspace": "alpha"}]
    assert clicks["workspaceActiveClearsAll"] == [{}]
    assert clicks["boardSetsWorkspaceAndClearsType"] == [
        {"workspace": "alpha", "board": "board-a"},
    ]
    assert clicks["boardActiveClearsBoardAndType"] == [{"workspace": "alpha"}]
    assert clicks["typeSetsAll"] == [
        {"workspace": "alpha", "board": "board-a", "type": "requirement"},
    ]
    assert clicks["typeActiveClearsType"] == [{"workspace": "alpha", "board": "board-a"}]
    assert clicks["noWorkspaceBoard"] == [{"board": "board-a"}]
    assert clicks["noWorkspaceType"] == [{"board": "board-a", "type": "requirement"}]
    assert clicks["noWorkspaceBoardActive"] == [{}]
    assert clicks["noWorkspaceTypeActive"] == [{"board": "board-a"}]


def test_clicking_a_highlighted_partial_deep_link_row_clears_it(results):
    clicks = results["partialClicks"]
    assert clicks["boardActivePartial"] == [{"stage": "open"}]
    assert clicks["typeActivePartial"] == [{"stage": "open"}]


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


def test_the_sidebar_replaces_the_three_flat_facets_with_one_browse_tree(results):
    got = results["sidebar"]
    assert got["headings"] == [
        "Free text", "Browse", "Coverage stage", "Check state", "Blocked",
        "Tag", "Source file", "Links to", "Linked from", "Missing link verb",
    ]
    assert got["hasTree"] == 5


def test_a_failed_tree_request_shows_a_note_and_keeps_the_other_facets(results):
    got = results["failure"]
    assert got["note"] and "browse" in got["note"].lower()
    assert got["hasTree"] == 0
    assert "Coverage stage" in got["headings"]
    assert "Source file" in got["headings"]


def test_the_pending_tree_state_renders_a_note_without_rows(results):
    got = results["loading"]
    assert got["note"] == "Loading\u2026"
    assert got["hasTree"] == 0
    assert got["headings"] == [
        "Free text", "Browse", "Coverage stage", "Check state", "Blocked",
        "Tag", "Source file", "Links to", "Linked from", "Missing link verb",
    ]
    assert got["textInputs"] == 4


def test_update_browse_replaces_only_the_browse_block(results):
    got = results["updateBrowse"]
    assert got["replaced"] is True
    assert got["sameLength"] is True
    assert got["othersUntouched"] is True
    assert got["treeRows"] == 5
    assert got["heading"] == "Browse"


def test_update_browse_renders_the_failure_note_for_a_null_tree(results):
    got = results["updateBrowse"]
    assert got["failedNote"] == "Browse tree unavailable"
    assert got["failedRows"] == 0


def test_update_browse_returns_a_detached_block_unchanged(results):
    assert results["updateBrowse"]["orphanReturned"] is True


def test_a_browse_row_click_prevents_the_summary_toggle(results):
    got = results["clickEvent"]
    assert got["row"] == {"defaultPrevented": True, "propagationStopped": True}
    # A static null row has no filter handler, so there is nothing to prevent.
    assert got["static"] == {"defaultPrevented": False, "propagationStopped": False}


def test_the_open_all_boundary_is_twelve_type_rows_and_empty_is_none(results):
    got = results["boundary"]
    assert [(b["label"], b["open"]) for b in got["twelve"]] == [
        ("alpha", True), ("board-a", True),
    ]
    assert got["largeCount"] == 13
    assert all(not b["open"] for b in got["thirteen"])
    assert got["emptyNote"] == "none"
    assert got["emptyRows"] == 0


def test_clicking_through_a_static_null_branch_drops_the_null_dimension(results):
    clicks = results["nullBranchClicks"]
    # (no board) under a real workspace: workspace kept, no board filter set.
    assert clicks["typeUnderNoBoard"] == [{"workspace": "beta", "type": "note"}]
    # (no workspace) with other workspaces present: no workspace set, stale
    # workspace/type cleared.
    assert clicks["boardUnderNoWorkspace"] == [{"board": "board-a"}]
    assert clicks["typeUnderNoWorkspaceBoard"] == [
        {"board": "board-a", "type": "requirement"},
    ]
    assert clicks["typeUnderNoWorkspaceNoBoard"] == [{"type": "note"}]
