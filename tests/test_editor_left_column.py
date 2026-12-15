"""The compact left column: list rows, Recent and the rail (W2a).

The design is docs/design/editor-compact-layout.md D1/D3. `list.js` renders the
two-line rows and the per-browser Recent block; `layout.js` owns the collapsed
rail and its localStorage choice. Like the other served-module tests
(test_editor_browse_tree.py), node imports the real modules with a tiny DOM
stub and asserts the markup and the persisted state. The row anchors, the
current filter query in their href, and the no-innerHTML rule remain pinned by
tests/test_serve_list_rows.py; these tests add the D3/Recent/rail behaviour.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess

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
    this.href = '';
  }

  set className(value) { this._cls = String(value); }
  get className() { return this._cls || ''; }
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
        if (on) self.classList.add(name); else self.classList.remove(name);
        return on;
      },
    };
  }
  _classes() { return (this.className || '').split(/\s+/).filter(Boolean); }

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

  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  dispatchEvent(type, event = {}) {
    const detail = Object.assign({ type, target: this }, event);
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
globalThis.location = { origin: 'http://127.0.0.1:8812', pathname: '/edit/' };

const list = await import(url('list.js'));
const layout = await import(url('layout.js'));

const ITEMS = [
  { handle: 'k1', id: 'REQ-001', type: 'requirement', title: 'First line\nSecond line that should clamp', board: 'board-a', workspace: 'hw', stage: 'open', check: 'none' },
  { handle: 'k2', id: 'REQ-002', type: 'requirement', title: 'Second', board: 'board-a', workspace: 'hw', stage: 'satisfied', check: 'fail' },
  { handle: 'k3', id: 'REQ-003', type: 'note', title: 'Third', board: null, workspace: 'hw', stage: null, check: 'pass' },
];
const PAYLOAD = { total: 3, items: ITEMS };
// Four present items: the Recent block must still show only the newest three.
const ITEMS4 = ITEMS.concat([
  { handle: 'k4', id: 'REQ-004', type: 'requirement', title: 'Fourth', board: 'board-b', workspace: 'hw', stage: null, check: 'none' },
]);
const PAYLOAD4 = { total: 4, items: ITEMS4 };

function rowInfo(row) {
  const dot = find(row, 'item-dot');
  const id = find(row, 'item-id');
  const title = find(row, 'item-title');
  const meta = find(row, 'item-meta');
  const link = find(row, 'item-link');
  const extraDot = dot ? dot._classes().filter((c) => c !== 'item-dot').join(' ') : null;
  return {
    dot: extraDot,
    id: id ? id.textContent : null,
    title: title ? { className: title.className, text: title.textContent } : null,
    meta: meta ? meta.textContent : null,
    selected: hasClass(row, 'selected'),
    ariaCurrent: link ? link.getAttribute('aria-current') : null,
  };
}
function headers(container) {
  return findAll(container, 'list-header').map((head) => {
    const label = find(head, 'list-header-label');
    const count = find(head, 'list-header-count');
    return { label: label ? label.textContent : null, count: count ? count.textContent : null };
  });
}
function ids(rows) { return rows.map((row) => row.id); }

function render(payload, filters, options) {
  const container = new FakeNode('div');
  list.renderList(container, payload, filters, options);
  return {
    headers: headers(container),
    rows: findAll(container, 'item-row').map(rowInfo),
    recent: findAll(container, 'recent-list').flatMap((node) => findAll(node, 'item-row')).map(rowInfo),
    all: findAll(container, 'all-items').flatMap((node) => findAll(node, 'item-row')).map(rowInfo),
  };
}

const results = {};

results.rows = render(PAYLOAD, {}, {}).rows.map((row) => ({
  dot: row.dot, id: row.id, titleClass: row.title && row.title.className, title: row.title && row.title.text,
}));

results.board = {
  shown: render(PAYLOAD, {}, {}).rows[0].meta,
  filtered: render(PAYLOAD, { board: 'board-a' }, {}).rows[0].meta,
};

{
  const got = render(PAYLOAD, {}, { recent: ['k3', 'k1', 'k2', 'gone'] });
  results.recentOrder = {
    headers: got.headers,
    recent: ids(got.recent),
    all: ids(got.all),
  };
}

{
  // Four present entries: resolveRecent must stop at three.
  const got = render(PAYLOAD4, {}, { recent: ['k4', 'k3', 'k2', 'k1'] });
  results.recentCap = { headers: got.headers, recent: ids(got.recent) };
}

{
  const got = render(PAYLOAD, {}, { recent: ['gone'] });
  results.recentSkipped = { headers: got.headers, recent: ids(got.recent) };
}

{
  const got = render(PAYLOAD, { q: 'req' }, { recent: ['k1'] });
  results.recentNarrowed = { headers: got.headers, recent: ids(got.recent) };
}

{
  // A board filter is a scope, not just a free-text search: Recent hides and
  // the header reads "Matching".
  const got = render(PAYLOAD, { board: 'board-a' }, { recent: ['k1'] });
  results.recentScoped = { headers: got.headers, recent: ids(got.recent) };
}

{
  // The current item gets the visual highlight in both lists but only the
  // all-items row claims aria-current.
  const got = render(PAYLOAD, {}, { recent: ['k2'], selected: 'k2' });
  results.selected = {
    recent: got.recent.map((row) => ({ id: row.id, selected: row.selected, ariaCurrent: row.ariaCurrent })),
    all: got.all.map((row) => ({ id: row.id, selected: row.selected, ariaCurrent: row.ariaCurrent })),
  };
}

{
  globalThis.localStorage.clear();
  const steps = [];
  for (const handle of ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'a']) {
    steps.push(list.rememberRecent(handle).slice());
  }
  const keyA = globalThis.localStorage.keys()[0] || null;
  const before = list.loadRecent();
  globalThis.location = { origin: 'http://127.0.0.1:9999', pathname: '/edit/' };
  const otherProject = list.loadRecent();
  globalThis.location = { origin: 'http://127.0.0.1:8812', pathname: '/edit/' };
  results.memory = {
    last: before,
    lastStep: steps[steps.length - 1],
    keyedOnOrigin: keyA,
    otherProject,
  };
}

{
  // Re-opening an item already in the list moves it to the front and leaves
  // one copy. 'c' is mid-list (not the oldest), so the dedup is observable.
  globalThis.localStorage.clear();
  for (const handle of ['a', 'b', 'c', 'd', 'e', 'f', 'g']) list.rememberRecent(handle);
  const after = list.rememberRecent('c');
  results.memory.dedup = {
    list: after,
    unique: new Set(after).size === after.length,
    keptOldest: after.includes('a'),
  };
}

{
  // The "showing first N" note must not push the count to the centre: the
  // label and note are grouped left, the count is the header's last child.
  const container = new FakeNode('div');
  list.renderList(container, { total: 600, items: ITEMS }, {}, {});
  const head = find(container, 'list-header');
  const left = find(head, 'list-header-left');
  const note = find(head, 'list-header-note');
  const count = find(head, 'list-header-count');
  results.headerNote = {
    label: find(head, 'list-header-label').textContent,
    note: note ? note.textContent : null,
    count: count ? count.textContent : null,
    headerChildren: head.children.map((child) => child.className),
    countIsLast: head.children[head.children.length - 1] === count,
    noteInLeft: Boolean(left) && find(left, 'list-header-note') === note,
  };
}

{
  const st = storageStub({ 'refdes.editor.leftrail': '1' });
  const col = new FakeNode('div');
  const button = new FakeNode('button');
  layout.initRail(col, button, st);
  results.rail = {
    collapsed: {
      rail: hasClass(col, 'rail'),
      expanded: button.getAttribute('aria-expanded'),
      ariaLabel: button.getAttribute('aria-label'),
      title: button.getAttribute('title'),
    },
  };
  button.click();
  results.rail.expanded = {
    rail: hasClass(col, 'rail'),
    stored: st.getItem('refdes.editor.leftrail'),
    expanded: button.getAttribute('aria-expanded'),
    ariaLabel: button.getAttribute('aria-label'),
    title: button.getAttribute('title'),
  };
  const col2 = new FakeNode('div');
  const button2 = new FakeNode('button');
  layout.initRail(col2, button2, st);
  results.rail.reload = { rail: hasClass(col2, 'rail') };
  button2.click();
  results.rail.collapsedAgain = {
    rail: hasClass(col2, 'rail'),
    stored: st.getItem('refdes.editor.leftrail'),
    ariaLabel: button2.getAttribute('aria-label'),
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


def test_rows_are_two_lines_with_a_status_dot_id_and_title(results):
    rows = results["rows"]
    assert [r["dot"] for r in rows] == ["warn", "bad", ""]
    assert [r["id"] for r in rows] == ["REQ-001", "REQ-002", "REQ-003"]
    assert all(r["titleClass"] and "item-title" in r["titleClass"].split() for r in rows)
    assert rows[0]["title"] == "First line\nSecond line that should clamp"


def _stylesheet(name):
    with open(os.path.join(STATIC, name), encoding="utf-8") as fh:
        return fh.read()


def _layout_css():
    return _stylesheet("layout.css")


def _style_css():
    return _stylesheet("style.css")


def _strip_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def _selectors(css):
    """Every selector in the stylesheet, comments stripped first (the comments
    name classes, which would otherwise read as selectors). An @-rule prelude
    is not a selector and is skipped."""
    selectors = []
    for block in re.findall(r"([^{}]+)\{", _strip_comments(css)):
        for selector in block.split(","):
            selector = selector.strip()
            if selector and not selector.startswith("@"):
                selectors.append(selector)
    return selectors


# Every class that styles a list row. A rule for one of these outside
# .leftcol leaks onto the item detail pane: item.js builds its header meta line
# as a bare `.item-meta` and this file loads after style.css.
ROW_CLASSES = {
    "item-list", "item-row", "item-link", "item-head", "item-id", "item-dot",
    "item-meta", "item-type", "item-board", "item-title",
    "list", "list-empty", "list-header", "list-header-left",
    "list-header-label", "list-header-count", "list-header-note",
    "recent-list", "all-items",
}


def test_the_title_carries_the_two_line_clamp_in_the_slice_stylesheet():
    css = _strip_comments(_layout_css())
    match = re.search(r"\.item-title\s*\{([^}]*)\}", css)
    assert match, "layout.css has no .item-title rule"
    block = match.group(1)
    assert "display: -webkit-box" in block
    assert "-webkit-line-clamp: 2" in block
    assert "-webkit-box-orient: vertical" in block
    assert "overflow: hidden" in block
    # The title is a flex child of the two-line row: a full-width basis forces
    # it onto its own line under the id/type line.
    assert "flex-basis: 100%" in block


def test_the_status_dot_colours_are_in_the_slice_stylesheet():
    """D3: the dot is red for a failing check and amber for an open stage. The
    rows only carry the bad/warn class names; these rules give them colour."""
    css = _strip_comments(_layout_css())
    for cls in ("bad", "warn"):
        match = re.search(rf"\.leftcol \.item-dot\.{cls}\s*\{{([^}}]*)\}}", css)
        assert match, f"layout.css has no .leftcol .item-dot.{cls} rule"
        assert "background:" in match.group(1), match.group(1)


def test_the_left_column_and_rail_keep_the_d1_sizes():
    css = _layout_css()
    assert re.search(r"\.leftcol\s*\{[^}]*width:\s*310px", css)
    assert re.search(r"\.leftcol\.rail\s*\{[^}]*width:\s*42px", css)


def _rule(css, selector):
    """The declaration block of an exact selector, comments stripped."""
    match = re.search(
        r"(?<![\w.-])" + re.escape(selector) + r"\s*\{([^}]*)\}", _strip_comments(css)
    )
    assert match, f"no {selector} rule"
    return match.group(1)


def test_the_sidebar_cannot_be_squeezed_out_by_a_long_list():
    """The board/workspace/type selectors live in the sidebar. With
    `flex: 0 1 auto` the sidebar's basis was its content height, so a list of a
    few thousand pixels shrank the sidebar (shrink 1, min-height 0) to a strip
    and cut the scope row off. A zero shrink factor is the fix; the max-height
    cap is what keeps space for the list."""
    block = _rule(_layout_css(), ".leftcol .sidebar")
    assert re.search(r"flex:\s*0 0 auto", block), block
    assert not re.search(r"flex:\s*0 1", block), block
    assert re.search(r"min-height:\s*0", block)
    assert re.search(r"max-height:\s*55%", block)
    assert re.search(r"overflow-y:\s*auto", block)


def test_the_list_is_the_flexible_half_with_a_zero_basis():
    """`flex: 1 1 auto` made the list's content height its basis, which is what
    left nothing for the sidebar to shrink against."""
    block = _rule(_layout_css(), ".leftcol .list")
    assert re.search(r"flex:\s*1 1 0\b", block), block
    assert not re.search(r"flex:\s*1 1 auto", block), block
    assert re.search(r"min-height:\s*0", block)
    assert re.search(r"overflow-y:\s*auto", block)


def test_the_scope_selects_use_the_row_width_instead_of_a_118px_cap():
    """A fixed 118px cap clipped board/workspace/type names. The selects must
    take the row width and be allowed to shrink below their content width."""
    block = _rule(_stylesheet("scope.css"), ".leftcol .scope select")
    assert "118px" not in block, block
    assert re.search(r"max-width:\s*100%", block), block
    assert re.search(r"min-width:\s*0", block), block


def test_the_sidebar_children_do_not_double_the_horizontal_padding():
    """.leftcol .sidebar pads 8px 12px; a child adding its own 8px cost the
    scope row 16px of width for no visual gain."""
    css = _strip_comments(_stylesheet("scope.css"))
    for selector in (
        ".leftcol .search-box",
        ".leftcol .scope-block",
        ".leftcol .attention-line",
        ".leftcol .filters-panel",
        ".leftcol .active-filters",
    ):
        block = _rule(css, selector)
        padding = re.search(r"padding:\s*([^;}]+)", block)
        assert padding, f"{selector} has no padding: {block}"
        sides = _padding_sides(padding.group(1))
        assert sides[0] in {"0", "0px"} and sides[1] in {"0", "0px"}, (selector, sides)


def _padding_sides(value):
    """(left, right) from a CSS padding shorthand."""
    sides = value.split()
    if len(sides) == 4:
        return sides[3], sides[1]
    if len(sides) >= 2:
        return sides[1], sides[1]
    return sides[0], sides[0]


def test_the_shell_wires_the_one_left_column():
    """The node harness drives layout.js directly; nothing would notice if the
    page stopped giving it a column to collapse (index.html) or stopped calling
    initRail (app.js). Pin the wiring, as the preview task-pane test pins its
    shell."""
    html = _stylesheet("index.html")
    assert re.search(r'<div id="leftcol" class="leftcol">', html)
    assert re.search(r'<button id="rail-toggle"[^>]*class="rail-toggle"', html)
    style_at = html.index('/edit/static/style.css')
    layout_at = html.index('/edit/static/layout.css')
    assert style_at < layout_at, "layout.css must load after style.css"
    app = _stylesheet("app.js")
    assert re.search(r"getElementById\('leftcol'\)", app)
    assert re.search(r"getElementById\('rail-toggle'\)", app)
    assert re.search(r"initRail\(\s*leftColumn\s*,\s*railToggle\s*\)", app)


def test_the_card_rules_are_retired_from_style_css():
    """The slice moved list styling to layout.css; the old card rules must not
    creep back into the global stylesheet (they would restyle .leftcol rows and
    anything else using the class)."""
    retired = {
        "list-head", "item-list", "item-row", "item-link", "item-head",
        "item-id", "item-type", "item-title",
    }
    offenders = []
    for selector in _selectors(_style_css()):
        classes = set(re.findall(r"\.([A-Za-z0-9_-]+)", selector))
        if classes & retired:
            offenders.append(selector)
        # .item-meta is allowed only for the detail header's restored look.
        if "item-meta" in classes and ".detail" not in selector:
            offenders.append(selector)
    assert offenders == [], f"retired list/card rules in style.css: {offenders}"


def test_selectors_skip_at_rule_preludes():
    parsed = _selectors("@media (min-width: 1px) { .leftcol .item-dot { background: red } }")
    assert parsed == [".leftcol .item-dot"]


def test_every_list_row_rule_is_scoped_under_the_left_column():
    offenders = []
    for selector in _selectors(_layout_css()):
        classes = set(re.findall(r"\.([A-Za-z0-9_-]+)", selector))
        if classes & ROW_CLASSES and ".leftcol" not in selector:
            offenders.append(selector)
    assert offenders == [], f"list rules leak outside .leftcol: {offenders}"


def test_the_detail_header_item_meta_is_not_restyled_by_layout_css():
    """item.js:162 builds the open item's header line as `.item-meta`; every
    rule for that class here must be scoped to the left column or the detail
    header silently loses wrapping/colour/alignment (the PR's F1)."""
    metas = [
        selector for selector in _selectors(_layout_css())
        if "item-meta" in re.findall(r"\.([A-Za-z0-9_-]+)", selector)
    ]
    assert metas, "layout.css no longer styles the list row meta"
    assert all(".leftcol" in selector for selector in metas), metas


def test_the_detail_header_meta_keeps_its_original_layout():
    """Scoping the list's .item-meta must not leave the detail header on
    browser defaults: style.css keeps the original flex/wrap/baseline rule."""
    with open(os.path.join(STATIC, "style.css"), encoding="utf-8") as fh:
        css = fh.read()
    match = re.search(r"\.detail\s+\.item-meta\s*\{([^}]*)\}", css)
    assert match, "the detail header's .item-meta lost its rule"
    block = match.group(1)
    assert "display: flex" in block
    assert "flex-wrap: wrap" in block
    assert "align-items: baseline" in block
    assert "font-size: 12px" in block


def test_the_board_is_shown_only_when_no_board_filter_is_active(results):
    shown = results["board"]["shown"]
    filtered = results["board"]["filtered"]
    assert "requirement" in shown and "board-a" in shown
    assert "requirement" in filtered and "board-a" not in filtered


def test_recent_shows_at_most_three_newest_present_items_above_all_items(results):
    got = results["recentOrder"]
    assert got["headers"] == [
        {"label": "Recent", "count": None},
        {"label": "All items", "count": "3"},
    ]
    assert got["recent"] == ["REQ-003", "REQ-001", "REQ-002"]
    assert got["all"] == ["REQ-001", "REQ-002", "REQ-003"]


def test_recent_display_caps_at_three_even_with_four_present_entries(results):
    got = results["recentCap"]
    assert got["headers"] == [
        {"label": "Recent", "count": None},
        {"label": "All items", "count": "4"},
    ]
    assert got["recent"] == ["REQ-004", "REQ-003", "REQ-002"]


def test_recent_is_hidden_when_every_entry_has_left_the_payload(results):
    got = results["recentSkipped"]
    assert [h["label"] for h in got["headers"]] == ["All items"]
    assert got["recent"] == []


def test_recent_is_hidden_when_a_filter_or_search_narrows_the_list(results):
    got = results["recentNarrowed"]
    assert "Recent" not in [h["label"] for h in got["headers"]]
    assert got["recent"] == []


def test_a_board_scope_also_hides_recent_and_the_header_reads_matching(results):
    got = results["recentScoped"]
    assert [h["label"] for h in got["headers"]] == ["Matching"]
    assert got["recent"] == []


def test_the_current_item_highlights_both_lists_but_only_all_items_is_current(results):
    got = results["selected"]
    recent = {row["id"]: row for row in got["recent"]}
    all_items = {row["id"]: row for row in got["all"]}
    assert recent["REQ-002"]["selected"] is True
    assert recent["REQ-002"]["ariaCurrent"] is None
    assert all_items["REQ-002"]["selected"] is True
    assert all_items["REQ-002"]["ariaCurrent"] == "true"
    # Nothing else claims the highlight or "current".
    assert [row for row in got["all"] if row["selected"]] == [all_items["REQ-002"]]
    assert [row for row in got["all"] if row["ariaCurrent"]] == [all_items["REQ-002"]]


def test_recent_remembers_eight_per_project_most_recent_first(results):
    got = results["memory"]
    assert len(got["last"]) == 8
    assert got["last"][0] == "a"
    assert got["lastStep"] == got["last"]
    assert got["keyedOnOrigin"] and "http://127.0.0.1:8812" in got["keyedOnOrigin"]
    assert got["otherProject"] == []


def test_reopening_an_item_moves_it_to_the_front_without_a_duplicate(results):
    got = results["memory"]["dedup"]
    assert got["list"][0] == "c"
    assert got["unique"] is True
    assert got["keptOldest"] is True


def test_the_header_keeps_the_count_on_the_right_when_the_first_page_note_shows(results):
    got = results["headerNote"]
    assert got["label"] == "All items"
    assert got["note"] == "showing first 3"
    assert got["count"] == "600"
    assert got["headerChildren"] == ["list-header-left", "list-header-count"]
    assert got["countIsLast"] is True
    assert got["noteInLeft"] is True


def test_the_header_groups_label_and_note_so_the_count_sits_right():
    css = _layout_css()
    assert ".list-header-left" in css
    assert re.search(r"\.list-header\s*\{[^}]*justify-content:\s*space-between", css)


def test_the_rail_choice_is_restored_and_toggled_in_local_storage(results):
    rail = results["rail"]
    assert rail["collapsed"] == {
        "rail": True,
        "expanded": "false",
        "ariaLabel": "Expand the item list",
        "title": "Expand the item list",
    }
    assert rail["expanded"] == {
        "rail": False,
        "stored": "0",
        "expanded": "true",
        "ariaLabel": "Collapse the item list",
        "title": "Collapse the item list",
    }
    assert rail["reload"] == {"rail": False}
    assert rail["collapsedAgain"] == {
        "rail": True,
        "stored": "1",
        "ariaLabel": "Expand the item list",
    }
