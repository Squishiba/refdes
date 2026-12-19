Task: get main's Tests workflow green again.

- Cause: the CI `ruff check --select E9,F src tests` step failed on tests/test_serve_boards.py (from #529): unused `import hashlib`, unused `import os`, and an unused walrus target `before_span` at the `boards_span(...)` assert. Red on main since #538 and on #539's commit.
- Fix: removed the two imports and the walrus (`boards_span(config_text(root))[1]` is the same call).
- Verified: `ruff check --select E9,F src tests` clean; tests/test_serve_boards.py 27 passed. Test-only, so no changelog fragment.
- Finished.
