"""The rendered site's 404 page is descriptive, not a shrug.

A plain "not found" sends a reader with a broken link back to clicking it
again. The preview 404 names the requested path, explains the one page
shape that produces links nobody can follow (a link that pins the target's
surrogate key: `ID@key.html` -- written by pre-0.9.0 sites, and by current
builds when the link's target item is missing), links the page such a link
wanted when it exists, and points at `refdes build` when the site is
simply stale. Asset names with a plain `@` (`logo@2x.png`) get the plain
page, not the surrogate-key lecture.

The security posture is unchanged: traversal (`safe_relative_parts`
refusing) and the missing/invalid launch token keep the generic
text/plain deny, so probing the server reveals nothing new.
"""

from __future__ import annotations

from conftest import write_project_config
from serve_support import Client

from refdes.serve.server import EditorApp

SCHEMA = """\
site: { title: "404 page test", out: _site }
types:
  requirement:
    prefix: REQ
    fields:
      title: { type: text, required: true }
"""

REQS = (
    "defaults: { type: requirement }\n"
    "items:\n"
    "  - id: REQ-001\n    title: The rail regulation.\n"
)


def start(root):
    app = EditorApp(str(root / "refdes-project.yaml"), poll_interval=60)
    app.start()
    return app


def make_root(tmp_path):
    write_project_config(tmp_path, SCHEMA)
    items = tmp_path / "items"
    items.mkdir()
    (items / "reqs.yaml").write_text(REQS, encoding="utf-8")
    return tmp_path


def test_a_missing_page_404_names_the_path_and_the_index(tmp_path):
    app = start(make_root(tmp_path))
    try:
        client = Client(app)
        status, headers, body = client.request("GET", "/preview/no-such-page.html", cookie=True)
        assert status == 404
        assert headers["content-type"].startswith("text/html")
        text = body.decode("utf-8")
        assert "/preview/no-such-page.html" in text
        assert "/preview/" in text, "a way back to the site index"
        assert "refdes build" in text, "the stale-site hint"
    finally:
        app.stop()


def test_a_key_pinned_link_404_explains_the_composite_and_links_the_target(tmp_path):
    app = start(make_root(tmp_path))
    try:
        client = Client(app)
        status, _headers, body = client.request(
            "GET", "/preview/req-001@aaa123456789.html", cookie=True
        )
        assert status == 404
        text = body.decode("utf-8")
        assert "surrogate key" in text, "names the shape of the bad link"
        assert "refdes build" in text, "names the fix"
        assert "/preview/req-001.html" in text, "links the page the link wanted"
    finally:
        app.stop()


def test_a_key_pinned_link_to_a_missing_target_says_the_target_is_absent(tmp_path):
    app = start(make_root(tmp_path))
    try:
        client = Client(app)
        status, _headers, body = client.request(
            "GET", "/preview/req-999@aaa123456789.html", cookie=True
        )
        assert status == 404
        text = body.decode("utf-8")
        assert "surrogate key" in text
        assert "/preview/req-999.html" not in text, "no link to a page that is not there"
        # A current build CAN write such a link: the builder keeps an unresolvable
        # link target raw (build.py keeps display_against when the target item is
        # missing), so the copy must not promise the site is simply old.
        assert "not in this project" in text, "names the target-missing cause"
        # build.py's Layer-3 diagnostic (_unknown_key_message) blames the key,
        # never the display half: a composite's label may be stale. This page
        # must not disagree with it by naming the item.
        assert "the part after the <code>@</code>" in text, "blames the key, not the label"
        assert "the part before the <code>@</code>" not in text
    finally:
        app.stop()


def test_a_key_pinned_link_whose_bare_page_exists_does_not_blame_the_item(tmp_path):
    app = start(make_root(tmp_path))
    try:
        client = Client(app)
        status, _headers, body = client.request(
            "GET", "/preview/req-001@aaa123456789.html", cookie=True
        )
        assert status == 404
        text = body.decode("utf-8")
        assert "/preview/req-001.html" in text, "the Open link"
        # The item's page is right there: the page cannot claim the item is
        # missing. The key is what the site lost (build.py Layer-3: the label
        # may name a live item whose key was lost, or a different item).
        assert "not in this project" not in text, "the item is in this project"
    finally:
        app.stop()


def test_the_404_copy_has_no_double_hyphens(tmp_path):
    app = start(make_root(tmp_path))
    try:
        client = Client(app)
        _status, _headers, body = client.request(
            "GET", "/preview/req-001@aaa123456789.html", cookie=True
        )
        text = body.decode("utf-8")
        assert "--" not in text, "the page's prose uses &mdash;"
    finally:
        app.stop()


def test_an_asset_named_at_is_not_lectured_about_surrogate_keys(tmp_path):
    app = start(make_root(tmp_path))
    try:
        client = Client(app)
        status, _headers, body = client.request(
            "GET", "/preview/assets/logo@2x.png", cookie=True
        )
        assert status == 404
        text = body.decode("utf-8")
        assert "/preview/assets/logo@2x.png" in text, "the path is named"
        assert "surrogate key" not in text, "a @2x asset is not a composite link"
        assert "/preview/assets/logo.png" not in text, "no invented page link"
    finally:
        app.stop()


def test_traversal_and_unauthenticated_stay_the_generic_deny(tmp_path):
    app = start(make_root(tmp_path))
    try:
        client = Client(app)
        status, headers, body = client.request(
            "GET", "/preview/..%2Frefdes-project.yaml", cookie=True
        )
        assert status == 404
        assert headers["content-type"].startswith("text/plain")
        assert b"surrogate" not in body
        status, headers, body = client.request("GET", "/preview/index.html")
        assert status == 403, "no cookie: the auth refusal, unchanged"
        assert headers["content-type"].startswith("text/plain")
    finally:
        app.stop()
