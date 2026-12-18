"""Threads Phase 3b: rendering a thread on its entries' pages.

docs/design/threads.md §8's "Rendering" row: a chain view reusing the log
timeline rendering, plus a "currently concludes" panel sourced from the
chain fold. The panel shows verdict fields only (decided 2026-09-14): the
thread's folded value of each decision-style field some entry declares
(`status`, `rationale`, `options`, `checks`) and its folded `satisfies`,
`selects`, `constrained_by` links — each attributed to the entry the value
came from. Narrative fields (`date`, `author`, `summary`, body) stay in the
timeline, never in the panel.

The schema here declares `follows:` by hand — `hardware@3` does not declare
it yet (that's the standard-layer phase) — so every project in this file is
the "any project whose schema declares it" case §7 describes.
"""

from __future__ import annotations

import json
import os

import pytest

from conftest import write_project_config

from refdes import build as build_mod
from refdes import chains, keys as keys_mod, parse, render
from refdes.schema import load_project

THREAD_SCHEMA = """\
site: { title: Thread Render, out: _site }
id: { width: 3, ledger: .refdes/ids.yaml }
link_types:
  follows: { inverse: followed_by, label: Follows }
  satisfies: { inverse: satisfied_by, label: Satisfies }
  selects: { inverse: selected_by, label: Selects }
  constrained_by: { inverse: constrains, label: Constrained by }
  amends: { inverse: amended_by, label: Amends }
  addresses: { inverse: addressed_by, label: Addresses }
types:
  log:
    prefix: LOG
    label: Log entry
    plural: Log entries
    fields:
      date: { type: date }
      summary: { type: text, required: true }
      author: { type: person }
      status: { type: enum, choices: [proposed, accepted, on_hold] }
      rationale: { type: text }
      options: { type: options }
      checks: { type: checks }
    links:
      follows: [log]
      satisfies: [requirement]
      selects: [component]
      constrained_by: [bound]
      amends: [log]
      addresses: [requirement]
  requirement:
    prefix: REQ
    label: Requirement
    plural: Requirements
    fields:
      summary: { type: text }
  component:
    prefix: CMP
    label: Component
    plural: Components
    fields:
      summary: { type: text }
  bound:
    prefix: BND
    label: Bound
    plural: Bounds
    fields:
      summary: { type: text }
"""

REFS = (
    "defaults: { type: requirement }\n"
    "items:\n"
    "  - id: REQ-001\n    summary: The rail regulation requirement.\n"
    "  - id: REQ-002\n    summary: The thermal requirement.\n"
)


def _render(tmp_path, items_yaml, refs=REFS):
    write_project_config(tmp_path, THREAD_SCHEMA)
    items = tmp_path / "items"
    items.mkdir(exist_ok=True)
    (items / "log.yaml").write_text(items_yaml, encoding="utf-8")
    (items / "reqs.yaml").write_text(refs, encoding="utf-8")
    project = load_project(config_path=str(tmp_path / "refdes-project.yaml"))
    parse.load_items(project)
    keys_mod.mint_missing(project)
    build_mod.build(project)
    out = render.render_site(project)
    return project, out


def _page(out, name):
    with open(os.path.join(out, f"{name}.html"), encoding="utf-8") as fh:
        return fh.read()


def _writable_render(tmp_path, items_yaml, refs=REFS):
    """The same pipeline through the WRITABLE load: keys and (phase 1)
    continuation ids mint, the site builds and renders."""
    from refdes import loader

    write_project_config(tmp_path, THREAD_SCHEMA)
    items = tmp_path / "items"
    items.mkdir(exist_ok=True)
    (items / "log.yaml").write_text(items_yaml, encoding="utf-8")
    (items / "reqs.yaml").write_text(refs, encoding="utf-8")
    project, _stale = loader.load_tree(
        str(tmp_path / "refdes-project.yaml"), require_ids=True, write=True
    )
    build_mod.build(project)
    out = render.render_site(project)
    return project, out


MIGRATED_LOG = (
    "defaults: { type: log }\n"
    "items:\n"
    "  - id: LOG-001\n    summary: Head.\n"
    "  - summary: Continuation.\n    follows: [LOG-001]\n"
)


def test_a_migrated_continuation_gets_its_former_slug_as_a_redirect_stub(tmp_path):
    """docs/design/log-entry-ids.md §4 (owner decision §7.2, one release):
    the mint moves the entry's slug from its key to its id, so the old
    `<key>.html` page is rewritten as a stub redirecting to `log-002.html`
    -- through the manifest-tracking page seam, so the build that stops
    writing stubs prunes them with the same mechanism that retires a
    deleted item's page (tests/test_render_assets.py:532's seam)."""
    project, out = _writable_render(tmp_path, MIGRATED_LOG)
    continuation = project.item_by_id("LOG-002")
    key = continuation.key

    stub = _page(out, key)
    assert "url=log-002.html" in stub
    assert 'href="log-002.html"' in stub
    with open(os.path.join(out, render.MANIFEST_NAME), encoding="utf-8") as fh:
        manifest = json.load(fh)
    assert f"{key}.html" in manifest and "log-002.html" in manifest

    # The window closes the same way the design says it does: a build that
    # no longer writes the stub deletes it through the manifest prune. The
    # cheapest such build here drops the entry's `follows:` (the predicate
    # the stub writer shares with the mint).
    (tmp_path / "items" / "log.yaml").write_text(
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n    summary: Head.\n"
        f"  - id: LOG-002\n    key: {key}\n    summary: Continuation.\n",
        encoding="utf-8",
    )
    project2, _stale = _writable_render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n    summary: Head.\n"
        f"  - id: LOG-002\n    key: {key}\n    summary: Continuation.\n",
    )
    assert not os.path.isfile(os.path.join(out, f"{key}.html"))
    assert os.path.isfile(os.path.join(out, "log-002.html"))


def test_a_malformed_key_gets_no_redirect_stub(tmp_path):
    """A declared key is author text, and the stub name embeds it -- so only
    a WELL-FORMED key (keys.malformed_key_message, whose alphabet is
    path-safe by construction) decides a stub filename. A hostile key is
    corruption the lint reports; render must survive it, keep the id page,
    and write no file named after the key (found by the full-suite run: the
    raw name ENOENTs on this filesystem, and `key: ../../x` would be worse
    than a crash)."""
    hostile = 'evil"><script>alert(1)</script>'
    project, out = _writable_render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n    summary: Head.\n"
        f"  - id: LOG-002\n    key: '{hostile}'\n    summary: Continuation.\n"
        "    follows: [LOG-001]\n",
    )
    assert os.path.isfile(os.path.join(out, "log-002.html"))
    written_pages = [
        name
        for name in os.listdir(out)
        if name.endswith(".html")
    ]
    assert not [name for name in written_pages if "script" in name], written_pages
    assert not any(".." in name for name in written_pages)


def panel(html: str) -> str:
    """The "currently concludes" panel's own markup, or "" when absent."""
    start = html.find('<div class="thread-concludes">')
    if start < 0:
        return ""
    end = html.find('<ol class="timeline thread-timeline">', start)
    return html[start:end if end > 0 else len(html)]


def test_the_log_page_links_key_pinned_targets_by_id_not_composite(tmp_path):
    """Issue #532: a key-pinned target (`LOG-001@<key>`, the form a writable
    load writes into link text) made the timeline build its href from the
    raw composite -- `log-001@<key>.html` is a 404 (19 broken links on one
    project's log.html, preview and static alike). The timeline reads
    resolved_links like every other graph consumer: address, text and
    data-ref all carry the target's display id."""
    def key_for(data):
        return data + keys_mod.check_char(data)

    head_key = key_for("aaa1234567")
    req_key = key_for("aaa9876543")
    project, out = _render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        f"  - id: LOG-001\n    key: {head_key}\n    summary: Head.\n"
        "  - id: LOG-002\n    summary: Amends the head.\n"
        f"    amends: [LOG-001@{head_key}]\n    addresses: [REQ-001@{req_key}]\n",
        refs=(
            "defaults: { type: requirement }\n"
            "items:\n"
            f"  - id: REQ-001\n    key: {req_key}\n    summary: The rail regulation requirement.\n"
            "  - id: REQ-002\n    summary: The thermal requirement.\n"
        ),
    )
    amender = project.item_by_id("LOG-002")
    assert "@" in amender.links["amends"][0], "the raw link is a composite"
    assert amender.resolved_links["amends"] == ["LOG-001"]

    html = _page(out, "log")
    assert 'href="log-001.html"' in html
    assert 'href="req-001.html"' in html
    assert "@" not in "".join(
        line for line in html.splitlines() if 'class="ref"' in line
    ), "no composite text reaches address, text, or data-ref"


def timeline(html: str) -> str:
    """The thread timeline's own markup, or "" when absent."""
    start = html.find('<ol class="timeline thread-timeline">')
    if start < 0:
        return ""
    end = html.find("</ol>", start)
    return html[start:end]


# A three-entry linear thread: LOG-001 declares status, LOG-002 is silent on
# it, LOG-003 declares satisfies without restating status.
LINEAR = (
    "defaults: { type: log }\n"
    "items:\n"
    "  - id: LOG-001\n    date: 2026-04-01\n    summary: Chose the topology.\n"
    "    author: A. Na\n    status: accepted\n"
    "  - id: LOG-002\n    date: 2026-04-02\n    summary: Bench notes.\n"
    "    author: B. Ob\n    follows: [LOG-001]\n"
    "  - id: LOG-003\n    date: 2026-04-03\n    summary: Concluded.\n"
    "    author: A. Na\n    follows: [LOG-002]\n    satisfies: [REQ-001]\n"
)


def test_panel_shows_status_from_the_latest_declaring_entry(tmp_path):
    """The value comes from the latest entry that declared it, attributed to
    that entry — and a silent later entry does not clear it (LOG-002 and
    LOG-003 never restate `status`)."""
    _project, out = _render(tmp_path, LINEAR)
    body = panel(_page(out, "log-002"))
    assert "status" in body and "accepted" in body
    # Attributed to LOG-001, the entry that declared it — not to the page's
    # own entry, which never declared anything.
    assert 'href="log-001.html"' in body
    assert 'href="log-002.html"' not in body


def test_a_silent_later_entry_does_not_clear_the_folded_value(tmp_path):
    _project, out = _render(tmp_path, LINEAR)
    for page in ("log-001", "log-002", "log-003"):
        body = panel(_page(out, page))
        assert "accepted" in body, page


def test_panel_shows_satisfies_from_the_nearest_declaring_entry(tmp_path):
    """The link fold walks to the nearest entry declaring that link name and
    attributes the targets to it."""
    _project, out = _render(tmp_path, LINEAR)
    body = panel(_page(out, "log-002"))
    assert "satisfies" in body and "REQ-001" in body
    assert 'href="log-003.html"' in body  # LOG-003 is the declaring entry


def test_narrative_fields_are_not_in_the_panel(tmp_path):
    """date/author/summary stay in the timeline; the panel is verdicts only."""
    _project, out = _render(tmp_path, LINEAR)
    body = panel(_page(out, "log-002"))
    assert body  # a panel exists on a thread page
    for narrative in ("2026-04-01", "2026-04-02", "A. Na", "B. Ob", "Bench notes"):
        assert narrative not in body


def test_forked_thread_panel_says_so_names_the_tips_and_folds_nothing(tmp_path):
    _project, out = _render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n    date: 2026-04-01\n    summary: Head.\n    status: accepted\n"
        "  - id: LOG-002\n    date: 2026-04-02\n    summary: Branch A.\n    follows: [LOG-001]\n"
        "  - id: LOG-003\n    date: 2026-04-03\n    summary: Branch B.\n    follows: [LOG-001]\n",
    )
    body = panel(_page(out, "log-001"))
    assert "forked" in body
    assert 'href="log-002.html"' in body and 'href="log-003.html"' in body
    # No folded values while forked — not even the head's own declaration.
    assert "accepted" not in body
    assert "<dl>" not in body


def test_timeline_lists_every_thread_entry_in_date_order_with_current_marked(tmp_path):
    """Including an id-less entry, which links by its key and shows a
    readable label."""
    project, out = _render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-002\n    date: 2026-04-02\n    summary: Second.\n    follows: [LOG-001]\n"
        "  - id: LOG-001\n    date: 2026-04-01\n    summary: First.\n"
        "  - date: 2026-04-03\n    summary: Id-less third.\n    follows: [LOG-002]\n",
    )
    key = next(i.key for i in project.items.values() if not i.id)
    body = timeline(_page(out, "log-002"))
    positions = [
        body.find(needle)
        for needle in ('href="log-001.html"', 'href="log-002.html"', f'href="{key}.html"')
    ]
    assert -1 not in positions and positions == sorted(positions)
    assert "Id-less third." in body
    # The current page's own entry is marked, and only it.
    assert body.count("tl-current") == 1
    current = body.split('class="tl-entry tl-current"')[1]
    assert 'href="log-002.html"' in current.split('class="tl-entry')[0]


def test_an_id_less_entry_with_no_summary_is_labelled_by_key(tmp_path):
    project, out = _render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n    date: 2026-04-01\n    summary: First.\n"
        "  - date: 2026-04-02\n    follows: [LOG-001]\n",
    )
    key = next(i.key for i in project.items.values() if not i.id)
    body = timeline(_page(out, "log-001"))
    assert f'href="{key}.html"' in body
    assert f"entry {key}" in body


def test_an_item_not_in_a_thread_renders_no_thread_section(tmp_path):
    _project, out = _render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n    date: 2026-04-01\n    summary: A lone entry.\n"
        "  - id: LOG-002\n    date: 2026-04-02\n    summary: Another lone entry.\n",
    )
    for page in ("log-001", "log-002"):
        html = _page(out, page)
        assert '<section class="thread">' not in html
        assert panel(html) == "" and timeline(html) == ""


# ------------------------------------------------------- chain helper additions


def test_resolve_current_with_source_attributes_the_source_entry(tmp_path):
    project, _out = _render(tmp_path, LINEAR)
    value, source = chains.resolve_current_with_source(
        project, project.item_by_id("LOG-002"), "status"
    )
    assert value == "accepted"
    assert source is project.item_by_id("LOG-001")


def test_rendering_hands_every_page_one_follows_graph(tmp_path, monkeypatch):
    """`thread_view` runs on every item page, so the graph behind it is built
    once per build and handed down. Building it per page made a site render
    quadratic in the item count — for every project, including the ones with
    no `follows:` anywhere."""
    project, _out = _render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n    date: 2026-04-01\n    summary: Head.\n"
        "  - id: LOG-002\n    date: 2026-04-02\n    summary: B.\n    follows: [LOG-001]\n"
        "  - id: LOG-003\n    date: 2026-04-03\n    summary: C.\n    follows: [LOG-002]\n"
        "  - id: LOG-004\n    date: 2026-04-04\n    summary: D.\n    follows: [LOG-003]\n"
        "  - id: LOG-005\n    date: 2026-04-05\n    summary: E.\n    follows: [LOG-004]\n"
        "  - id: LOG-006\n    date: 2026-04-06\n    summary: F.\n    follows: [LOG-005]\n",
    )
    calls = []
    real = chains.build_graph
    monkeypatch.setattr(
        chains, "build_graph", lambda *a, **kw: (calls.append(1), real(*a, **kw))[1]
    )
    render.render_site(project, draft=False)
    # One graph for the build (this project has no pages, so nothing else
    # asks for one) — not one per item page.
    assert len(calls) == 1

    # And `thread_view` given a graph never reaches for one of its own.
    graph = real(project)
    monkeypatch.setattr(
        chains,
        "build_graph",
        lambda *a, **kw: pytest.fail("thread_view rebuilt the follows graph"),
    )
    for item in project.items.values():
        render.thread_view(item, project, graph=graph)


def test_tied_declarations_of_the_same_value_still_fold(tmp_path):
    """Two entries at the same nearest distance declaring the SAME value is
    not ambiguous -- only different values are. A silent merge entry whose
    two parents both say `accepted` folds to `accepted`, attributed to a
    deterministic one of them (earliest by date, then file, then line)."""
    project, _out = _render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n    date: 2026-04-01\n    summary: Head.\n"
        "  - id: LOG-002\n    date: 2026-04-02\n    summary: A.\n"
        "    status: accepted\n    follows: [LOG-001]\n"
        "  - id: LOG-003\n    date: 2026-04-03\n    summary: B.\n"
        "    status: accepted\n    follows: [LOG-001]\n"
        "  - id: LOG-004\n    date: 2026-04-04\n    summary: Merged, silent.\n"
        "    follows: [LOG-002, LOG-003]\n",
    )
    merge = project.item_by_id("LOG-004")
    assert chains.resolve_current(project, merge, "status") == "accepted"
    value, source = chains.resolve_current_with_source(project, merge, "status")
    assert value == "accepted"
    assert source is project.item_by_id("LOG-002")  # earliest of the tied pair


def test_a_fork_elsewhere_in_the_thread_is_forked_for_every_entry(tmp_path):
    """One fork definition (threads.md §3): the fold and the panel both ask
    the whole connected component, so an entry whose own forward reach looks
    settled is still forked when a sibling branch of the same thread isn't.

    H1 -> A -> M <- B <- H2, and C follows H2: from A the forward reach is
    the single tip M, but the component has two tips (M and C), so nothing
    in it -- A or C included -- concludes anything, and both pages say so.
    """
    project, out = _render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n    date: 2026-04-01\n    summary: H1.\n"
        "  - id: LOG-002\n    date: 2026-04-02\n    summary: A.\n    follows: [LOG-001]\n"
        "  - id: LOG-003\n    date: 2026-04-03\n    summary: H2.\n"
        "  - id: LOG-004\n    date: 2026-04-04\n    summary: B.\n    follows: [LOG-003]\n"
        "  - id: LOG-005\n    date: 2026-04-05\n    summary: Merged.\n    status: accepted\n"
        "    follows: [LOG-002, LOG-004]\n"
        "  - id: LOG-006\n    date: 2026-04-06\n    summary: C.\n    follows: [LOG-003]\n",
    )
    for start in ("LOG-002", "LOG-006"):
        assert chains.resolve_current(project, project.item_by_id(start), "status") is None
        assert chains.resolve_current_with_source(project, project.item_by_id(start), "status") == (None, None)
        body = panel(_page(out, start.lower()))
        assert "forked" in body, start
        assert "accepted" not in body, start


def test_the_panel_folds_a_thread_once_per_key(tmp_path):
    """The panel asks for five verdict fields and three verdict links on
    every entry page of a thread. A `ChainGraph` memoizes per (component, key),
    so a thread costs one fold per key — not one per entry per key — and the
    with-source fold shares the memo its value-only sibling uses."""
    project, _out = _render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-001\n    date: 2026-04-01\n    summary: Head.\n"
        "    status: accepted\n    satisfies: [REQ-001]\n"
        "  - id: LOG-002\n    date: 2026-04-02\n    summary: B.\n    follows: [LOG-001]\n"
        "  - id: LOG-003\n    date: 2026-04-03\n    summary: C.\n    follows: [LOG-002]\n",
    )
    graph = chains.build_graph(project)
    by_key = build_mod._key_index(project)
    entries = [project.item_by_id(f"LOG-00{n}") for n in (1, 2, 3)]
    for entry in entries:
        chains.resolve_current_with_source(project, entry, "status", graph=graph)
        chains.resolve_current(project, entry, "status", graph=graph)
    assert list(graph._resolve_cache) == [(graph.component_id(graph._handles[id(entries[0])]), "status")]

    chains.resolve_current_link_with_source(
        project, entries[0], "satisfies", graph=graph, by_key=by_key
    )
    comp = graph.component_id(graph._handles[id(entries[0])])
    assert sorted(key for _c, key in graph._resolve_cache) == ["link:satisfies", "status"]
    assert graph._resolve_cache[(comp, "link:satisfies")][1] is entries[0]


def test_resolve_current_link_with_source_returns_targets_and_source(tmp_path):
    project, _out = _render(tmp_path, LINEAR)
    targets, source = chains.resolve_current_link_with_source(
        project, project.item_by_id("LOG-001"), "satisfies"
    )
    assert [i.id for i in targets] == ["REQ-001"]
    assert source is project.item_by_id("LOG-003")


def test_thread_entries_walks_both_directions_in_date_order(tmp_path):
    project, _out = _render(
        tmp_path,
        "defaults: { type: log }\n"
        "items:\n"
        "  - id: LOG-003\n    date: 2026-04-03\n    summary: Third.\n    follows: [LOG-002]\n"
        "  - id: LOG-001\n    date: 2026-04-01\n    summary: First.\n"
        "  - id: LOG-002\n    date: 2026-04-02\n    summary: Second.\n    follows: [LOG-001]\n",
    )
    entries = chains.thread_entries(project, project.item_by_id("LOG-002"))
    assert [i.id for i in entries] == ["LOG-001", "LOG-002", "LOG-003"]


def test_thread_entries_of_a_lone_item_is_just_it(tmp_path):
    project, _out = _render(
        tmp_path,
        "defaults: { type: log }\nitems:\n  - id: LOG-001\n    date: 2026-04-01\n    summary: Lone.\n",
    )
    entries = chains.thread_entries(project, project.item_by_id("LOG-001"))
    assert [i.id for i in entries] == ["LOG-001"]
