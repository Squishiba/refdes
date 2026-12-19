"""Duplicate / nested project markers.

`refdes init` run inside a project directory writes a blank stub
refdes-project.yaml (it refuses to clobber the real one, so the stub lands
wherever it was run), and every command run from that subdirectory then
builds the stub -- the real project becomes invisible (owner report,
2026-12-18: a whole site rendered from a stub, and the 404 hunt started
there). The builder ignores the nested file by design, so the one thing
that helps is saying so:

- a marker ABOVE the chosen root: this command is building a nested
  project; the outer one is being ignored; a warning, because a monorepo
  of projects nests markers deliberately;
- a marker inside items/: a build input that is not an item file, in a
  place no legitimate project puts one. The walk's .yaml filter feeds it
  to the item loader, where it blocked the build as a parse error before
  0.9.1; it stays blocked, with a message that names the cause (a stray
  `refdes init` in a subdirectory writes exactly this).
"""

from __future__ import annotations

from conftest import write_project_config

from refdes import parse
from refdes.scaffold import init as scaffold_init
from refdes.schema import load_project

MINI = (
    "site: { title: T, out: _site }\n"
    "types:\n"
    "  note:\n"
    "    prefix: NOTE\n"
    "    label: Note\n"
    "    plural: Notes\n"
)


def _warn_text(project) -> str:
    return "\n".join(d.message for d in project.warnings)


def _error_text(project) -> str:
    return "\n".join(d.message for d in project.errors)


def test_marker_above_the_chosen_root_warns(tmp_path):
    write_project_config(tmp_path, MINI)
    sub = tmp_path / "sub"
    sub.mkdir()
    write_project_config(sub, MINI)
    project = load_project(config_path=str(sub / "refdes-project.yaml"))
    text = _warn_text(project)
    assert "refdes-project.yaml also exists above this project" in text
    assert str(tmp_path / "refdes-project.yaml") in text
    assert "refdes init" in text


def test_marker_inside_the_item_tree_blocks_the_build(tmp_path):
    write_project_config(tmp_path, MINI)
    items = tmp_path / "items"
    items.mkdir()
    (items / "refdes-project.yaml").write_text(
        "site: { title: stub }\n", encoding="utf-8"
    )
    (items / "note.yaml").write_text("items: []\n", encoding="utf-8")
    project = load_project(config_path=str(tmp_path / "refdes-project.yaml"))
    parse.load_items(project)
    text = _error_text(project)
    assert "inside the item tree is not an item file" in text
    assert "delete it" in text


def test_clean_project_carries_no_marker_warnings(tmp_path):
    write_project_config(tmp_path, MINI)
    items = tmp_path / "items"
    items.mkdir()
    (items / "note.yaml").write_text("items: []\n", encoding="utf-8")
    project = load_project(config_path=str(tmp_path / "refdes-project.yaml"))
    parse.load_items(project)
    text = _warn_text(project)
    assert "also exists above" not in text
    assert "item tree" not in text


def test_init_stub_in_a_subdirectory_is_flagged(tmp_path):
    """The owner's scenario, end to end: init inside a project dir, then
    load from the stub -- the outer project's marker must be named."""
    write_project_config(tmp_path, MINI)
    sub = tmp_path / "docs"
    sub.mkdir()
    stub = scaffold_init(str(sub), write_vscode_settings=False)
    project = load_project(config_path=stub)
    text = _warn_text(project)
    assert "also exists above this project" in text
    assert str(tmp_path / "refdes-project.yaml") in text
