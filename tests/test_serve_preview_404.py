"""The rendered site's 404 page is descriptive, not a shrug.

A plain "not found" sends a reader with a broken link back to clicking it
again. The preview 404 names the requested path, explains the one shape
that produces pages nobody can find (a link that pins the target's
surrogate key: `ID@key.html` -- pre-0.9.0 sites, fixed in 0.9.0), links
the page such a link wanted when it exists, and points at `refdes build`
when the site is simply stale.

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


def test_a_key_pinned_link_to_a_missing_target_links_nothing(tmp_path):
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
