# preview-404 target-missing copy fix (follow-up to PR #547)

Task: PR #547 review (agent `be1f2484`), findings 1-3. Worktree branch
`fix-preview-404-target-missing`, started from main at 2e0c2679
(fast-forward confirmed, tree clean). Landed as PR #550 (branch
`fix-preview-404-key-blame`, off 4944229b): the uncommitted diff was
committed and pushed by the landing agent, worker attribution in the
commit message.

## Finding 1 (Medium) — the real bug

`_preview_404` appended "the item the link names (the part before the
`@`) is not in this project, so its page cannot be written" before the
bare-page probe ran, so the claim printed even when the bare page
exists: the page told the reader the item is missing while offering
"Open bnd-001.html" two lines below. It also contradicted build.py's
Layer-3 diagnostic (`_unknown_key_message`, build.py:908-947), which
deliberately blames the *key*, never the label, because a composite's
display half may be stale ("the label may now name a different item").

Fix (src/refdes/serve/server.py, `_preview_404`): run the probe first;
append the target-missing sentence only when `target is None` (no bare
page, so no Open link is offered). Reworded to blame the key, matching
build.py's vocabulary: "the key the link names (the part after the
`@`) is not in this project: no item declares it, so the target's page
cannot be written. The target item may have been deleted, or its key
lost or changed." When the bare page exists the paragraph ends at
"rebuild with `refdes build`." and keeps the Open link.

The pre-existing test
`test_a_key_pinned_link_to_a_missing_target_says_the_target_is_absent`
kept its `not in this project` assertion (still true under the new
wording) and gained the key-blame assertion.

## Finding 2 (Low) — `--` vs `&mdash;`

The composite paragraph used `--` twice where the page title and the
rest of the copy use `&mdash;`; both replaced.

## Finding 3 — scope

Nothing else touched: `.html` gate, escaping, traversal/auth deny, all
other copy unchanged. Diff = server.py + test file + changelog fragment
+ this log.

## Tests (red-first)

tests/test_serve_preview_404.py, reusing `make_root`/`start`/`Client`:

- extended the missing-target test: asserts the copy blames "the part
  after the `@`" and not "the part before the `@`" — red on pre-fix
  code.
- new `test_a_key_pinned_link_whose_bare_page_exists_does_not_blame_the_item`
  (req-001@aaa123456789.html; bare page exists): Open link present,
  `not in this project` absent — red on pre-fix code (the printed
  failure showed the claim next to the Open link).
- new `test_the_404_copy_has_no_double_hyphens`: `--` absent from the
  rendered 404 — red on pre-fix code.

Before the fix: 3 failed, 4 passed. After: 7 passed. Full suite once:
6699 passed, 2 skipped (173.82 s). `ruff check` on the two touched
files: only the pre-existing UP012 at server.py:629 (present on main,
untouched line).

## Headless Chromium (own scratch project, port 8850)

.scratch/404proj (one REQ-001 item, built, `refdes serve` on 8850;
.scratch/pptr/drive404.mjs, chromium via puppeteer-core). Visited each
URL once, read `document.body.innerText`:

- `/preview/req-001@zzzzzzzzzzzz.html` (bare page exists): surrogate-
  key explanation with em dashes, ending "rebuild with refdes build.",
  then "Open req-001.html". No "not in this project" text, no `--`.
- `/preview/req-999@zzzzzzzzzzzz.html` (bare page missing): same
  explanation plus "the key the link names (the part after the @) is
  not in this project: no item declares it, so the target's page
  cannot be written. The target item may have been deleted, or its key
  lost or changed." No Open link, no `--`.

Server stopped by the PID started for it.

## Status

Done. Changelog fragment: folded into the pending
changelog.d/descriptive-preview-404.added.md (the 404 feature is
unreleased, so the copy correction rides in the same fragment; no
separate .fixed.md).
Not verified at authoring time: CI (windows-latest was red on main for
the three unrelated tests — test_serve_boards x2, test_editor_review_ui
— fixed in parallel by PR #551). Landed with ubuntu/py3.13/pr-size
green; #551's windows-latest pass (first green windows run on main
since 2026-12-14) covers the suite on this tree.
