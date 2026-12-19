"""Probe for the Windows byte-stability claims in windows-test-failures.md.

Run from the repo root:  python in-prog-logs/windows-test-failures-probe.py
(the sys.path insert below resolves src/ relative to the current directory).
"""
import os, sys, tempfile
sys.path.insert(0, "src")
from refdes import scaffold, textio

SCHEMA = """site:
  title: "Boards test"
id:
  width: 3
# comment above boards
boards:
  # power rails board
  board-a:
    label: "Board A"
    token: A
  board-b:
    label: "Board B"
    path: brd-b
workspaces:
  shared-ws:
    label: "Shared"
    shared: true
"""

def run(eol, op):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "refdes-project.yaml")
    textio.write_text(p, SCHEMA.replace("\n", eol))
    before = open(p, "rb").read()
    if op == "add":
        scaffold.add_board(p, "board-c", label="Board C")
    elif op == "remove":
        scaffold.remove_board(p, "board-b")
    elif op == "reorder":
        scaffold.reorder_boards(p, ["board-b", "board-a"])
    elif op == "rename":
        scaffold.rename_board(p, "board-a", new_name="board-pwr")
    after = open(p, "rb").read()
    # Count CR bytes to see if line-ending style is preserved.
    cr_before = before.count(b"\r")
    cr_after = after.count(b"\r")
    print(f"op={op:8} eol={eol!r:6} CR before={cr_before:3} CR after={cr_after:3} "
          f"prefix_outside_same={before.split(b'boards:')[0]==after.split(b'boards:')[0]} "
          f"style_preserved={(cr_before>0)==(cr_after>0)}")

for eol in ("\n", "\r\n"):
    for op in ("add", "remove", "reorder", "rename"):
        run(eol, op)
