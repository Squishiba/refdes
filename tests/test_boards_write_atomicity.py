"""The board-management config writes are atomic, mirroring
`test_preset_write_atomicity.py`: ENOSPC injected against the temp
`textio.atomic_write_text` creates for `refdes-project.yaml` must leave the
config byte-identical, the refusal must name the destination truthfully, and
no temp may survive. A symlinked config keeps being a symlink: the write
resolves to the target, and a failed write through the link changes nothing.

Every board operation (`scaffold.add_board` / `remove_board` /
`reorder_boards` / `rename_board`) ends in the same `_write_config_text`,
so each is exercised once against the injected failure.
"""

from __future__ import annotations

import os

import pytest

from refdes import scaffold as scaffold_mod
from refdes.scaffold import Refused

needs_symlink = pytest.mark.skipif(os.name == "nt", reason="needs POSIX symlinks")

CONFIG_TMP_PREFIX = ".refdes-project.yaml.refdes-tmp-"
REAL_TMP_PREFIX = ".actual-project.yaml.refdes-tmp-"

CONFIG = """\
site:
  title: "Atomic boards"
id:
  width: 3
boards:
  # power rails
  board-a:
    label: "Board A"
  board-b:
    label: "Board B"
    path: brd-b
types: {}
"""


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "refdes-project.yaml"
    path.write_text(CONFIG, encoding="utf-8")
    return str(path)


class _FailingDisk:
    """ENOSPC injection aimed at `textio.atomic_write_text`'s temp file --
    the same mechanical failure injector as `test_preset_write_atomicity.py`
    (its docstring explains why the fd-targeted wrapper is safe to install
    over the real `os` for the length of one call)."""

    def __init__(self, monkeypatch, targets):
        self.monkeypatch = monkeypatch
        self.targets = targets
        self.victims: set[int] = set()

    def install(self, *, at_write: bool) -> None:
        real_open, real_fsync, real_fdopen = os.open, os.fsync, os.fdopen
        victims, targets = self.victims, self.targets

        def recording_open(path, flags, *args, **kwargs):
            fd = real_open(path, flags, *args, **kwargs)
            if targets(os.path.basename(str(path))):
                victims.add(fd)
            return fd

        if at_write:

            class _NoSpaceHandle:
                def __init__(self, real, fd):
                    self._real, self._fd = real, fd

                def write(self, text):
                    if self._fd in victims:
                        raise OSError(28, "No space left on device")
                    return self._real.write(text)

                def __enter__(self):
                    self._real.__enter__()
                    return self

                def __exit__(self, exc_type, exc, tb):
                    return self._real.__exit__(exc_type, exc, tb)

                def __getattr__(self, name):
                    return getattr(self._real, name)

            def fdopen_at_write(fd, *args, **kwargs):
                real = real_fdopen(fd, *args, **kwargs)
                return _NoSpaceHandle(real, fd) if fd in victims else real

            self.monkeypatch.setattr(os, "fdopen", fdopen_at_write)
        else:

            def fsync(fd):
                if fd in victims:
                    raise OSError(28, "No space left on device")
                return real_fsync(fd)

            self.monkeypatch.setattr(os, "fsync", fsync)

        self.monkeypatch.setattr(os, "open", recording_open)

    def temp_survivors(self, directory) -> list[str]:
        return [p.name for p in os.scandir(directory) if ".refdes-tmp-" in p.name]


def _no_litter(root) -> None:
    names = sorted(os.listdir(root))
    assert not [n for n in names if ".refdes-tmp-" in n], names


def _ops(config):
    """One call per board operation, all config-side."""
    return {
        "add": lambda: scaffold_mod.add_board(config, "board-c", label="Board C"),
        "remove": lambda: scaffold_mod.remove_board(config, "board-b"),
        "reorder": lambda: scaffold_mod.reorder_boards(config, ["board-b", "board-a"]),
        "rename": lambda: scaffold_mod.rename_board(config, "board-a", new_name="board-pwr"),
    }


@pytest.mark.parametrize("at_write", [True, False], ids=["at-write", "at-fsync"])
def test_board_ops_failure_keeps_the_config_byte_identical(tmp_path, config, monkeypatch, at_write):
    with open(config, "rb") as fh:
        before = fh.read()
    disk = _FailingDisk(monkeypatch, lambda name: name.startswith(CONFIG_TMP_PREFIX))
    for op, call in _ops(config).items():
        disk.install(at_write=at_write)
        with pytest.raises(Refused) as caught:
            call()
        message = str(caught.value)
        assert "cannot write refdes-project.yaml" in message, (op, message)
        assert "No space left on device" in message, (op, message)
        with open(config, "rb") as fh:
            assert fh.read() == before, op
        _no_litter(tmp_path)
        assert disk.temp_survivors(tmp_path) == [], op
        monkeypatch.undo()


def test_board_ops_success_lands(tmp_path, config):
    scaffold_mod.add_board(config, "board-c", label="Board C")
    scaffold_mod.rename_board(config, "board-a", new_name="board-pwr")
    scaffold_mod.reorder_boards(config, ["board-b", "board-pwr", "board-c"])
    scaffold_mod.remove_board(config, "board-c")
    text = open(config, encoding="utf-8").read()
    assert "board-pwr" in text and "board-c" not in text
    assert "# power rails" in text
    _no_litter(tmp_path)


@needs_symlink
def test_add_board_through_a_symlink_keeps_the_link_and_edits_the_target(tmp_path, config):
    marker = config
    real = os.path.join(os.path.dirname(config), "actual-project.yaml")
    with open(real, "w", encoding="utf-8") as fh:
        fh.write(open(marker, encoding="utf-8").read())
    os.unlink(marker)
    os.symlink("actual-project.yaml", marker)

    scaffold_mod.add_board(marker, "board-c", label="Board C")

    assert os.path.islink(marker), "the symlink must not be replaced by a file"
    with open(real, encoding="utf-8") as fh:
        assert "board-c" in fh.read()
    _no_litter(tmp_path)


@needs_symlink
@pytest.mark.parametrize("at_write", [True, False], ids=["at-write", "at-fsync"])
def test_add_board_failure_through_a_symlink_changes_nothing(tmp_path, config, monkeypatch, at_write):
    marker = config
    real = os.path.join(os.path.dirname(config), "actual-project.yaml")
    with open(real, "w", encoding="utf-8") as fh:
        fh.write(open(marker, encoding="utf-8").read())
    os.unlink(marker)
    os.symlink("actual-project.yaml", marker)
    with open(real, "rb") as fh:
        before = fh.read()
    disk = _FailingDisk(monkeypatch, lambda name: name.startswith(REAL_TMP_PREFIX))
    disk.install(at_write=at_write)

    with pytest.raises(Refused) as caught:
        scaffold_mod.add_board(marker, "board-c", label="Board C")

    assert "cannot write refdes-project.yaml" in str(caught.value)
    with open(real, "rb") as fh:
        assert fh.read() == before
    assert os.path.islink(marker), "a refused write must not have replaced the link"
    _no_litter(tmp_path)
    assert disk.temp_survivors(tmp_path) == []
