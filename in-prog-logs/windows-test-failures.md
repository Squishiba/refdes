# Fix Windows-only test failures (board config bytes + review panel)

Task: three tests fail only on the windows-latest CI job, on every open PR.
Branch/PR: `fix(windows): keep config bytes on board edits and make the
review-panel test line-ending safe`.

## Investigation

Read `tests/test_serve_boards.py`, `tests/test_editor_review_ui.py`, the
board-management product code (`src/refdes/scaffold.py` boards section,
`src/refdes/serve/edit.py` `apply_board_op`/`_board_*`), and
`src/refdes/textio.py`.

The hypothesis in the task was that the board-management product code reads
or writes `refdes-project.yaml` in text mode and so mangles line endings on
Windows. It does not. Every board write goes through `textio`:
`_read_settings` reads with `textio.read_text` (`newline=""`),
`_write_config_text` writes with `textio.atomic_write_text`
(`newline=""`), and the rename's `board:` pin rewrite reads/writes as bytes
(`textio.read_text` + `_atomic_replace(path, bytes)`). `textio` uses
`newline=""` / binary I/O, which is platform-independent (it disables
translation on every OS, not just POSIX). A probe
(`in-prog-logs/windows-test-failures-probe.py`, checked in alongside this
log) fed a CRLF `refdes-project.yaml` through
add/remove/reorder/rename: the prefix before the `boards:` span came back
byte-identical and the CR counts showed the CRLF style preserved in every
op (the probe compares that prefix and the CR counts; it does not
byte-compare the suffix after the boards block). So the product
code is correct and the fix belongs in the tests.

## Root causes (all test-side)

1. `test_remove_force_keeps_the_history`: the `project_root` fixture wrote
   `items/brd-b/r.yaml` with `write_text(B_ITEMS, encoding="utf-8")` (no
   `newline=""`). Text mode turns LF into CRLF on Windows. A force-remove
   never touches that file, so on disk it is CRLF while the assert compares
   to `B_ITEMS.encode()` (LF) -> Windows-only failure.

2. `test_rename_keeps_config_bytes_outside_the_boards_span`: the fixture
   writes the config through `write_project_config` (conftest), also text
   mode -> CRLF on Windows. The test compares `read_bytes().decode()` (raw,
   CRLF) against `config_text()` which used `read_text()` (text mode, folds
   CRLF to LF). LF vs CRLF -> Windows-only failure.

3. `test_the_review_panel_copies_validates_and_imports...`:
   `subprocess.run(text=True)` at the node harness had no `encoding=`, so on
   Windows it decodes node's UTF-8 stdout with cp1252. The panel status
   string `Prompt loaded — select and copy from the box` (review.js:149)
   carries an em dash, which cp1252 mangles -> "identical-looking" assert
   failure. Same rule as `tests/test_editor_live_calc.py:510-512`.

## Changes (test-only; no src change)

- `tests/conftest.py` `write_project_config`: `newline=""` on both config
  writes -> the config bytes on disk equal the LF fixture constant on every
  platform.
- `tests/test_serve_boards.py` `project_root`: `newline=""` on the four
  item/seal writes.
- `tests/test_serve_boards.py` `config_text`: read with
  `open(..., newline="")` (not `read_text(newline=)`, a 3.13-only keyword
  R3 forbids), so it returns the file's real terminators and matches a raw
  `read_bytes().decode()`.
- `tests/test_editor_review_ui.py`: `encoding="utf-8"` on the node
  `subprocess.run`.

## New tests (Linux-runnable)

- `test_the_item_fixture_writes_the_constant_bytes`: reproduces the Windows
  text-mode write on Linux via `newline="\r\n"` and asserts the fixed
  `newline=""` write yields the LF constant bytes.
- `test_config_text_returns_the_config_bytes_verbatim`: CRLF config round
  trips through `config_text`; an LF config stays LF.
- `test_a_crlf_config_keeps_its_line_endings_outside_the_boards_span`:
  rename a CRLF config, assert the bytes outside the span (terminators
  included) are byte-identical.
- `test_a_crlf_item_file_keeps_its_bytes_after_a_force_remove`: force-remove
  keeps the untouched item file's exact CRLF bytes and the config's
  outside-span bytes.
- `test_the_node_subprocess_decodes_its_stdout_as_utf8`: ast scan of
  `test_editor_review_ui.py`; fails if a `subprocess.run(text=True)` lacks
  `encoding=`.

## Red/green evidence

The three new CRLF `config_text` board tests fail against the pre-fix
`config_text` (monkeypatched back to `read_text`) and pass with the fix. The
review-panel guard test flags the pre-fix `subprocess.run` at line 343 and
passes after. The direct fixture/conftest `newline=""` fix has no Linux
manifestation (Linux text mode already writes LF); it is proven by the
windows-latest job going green.

## Not changed

No changelog fragment: the product board code never rewrote a user's CRLF
config (byte-safe `textio` writers), so no user-visible behavior changed.
`refdes init`'s fresh-file `open(..., "w")` (scaffold.py:866) is out of
scope: it creates a brand-new config, not a span edit of an existing one,
and none of the failing tests touch it.
