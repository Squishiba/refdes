"""ID search in `q` and the dedicated `number` filter on `/api/items`.

`q` must search item ids as well as titles and tags (the same haystack
`refdes ls` searches, cli.py), and `number` selects items by the trailing
numeric entry number of their id: `7`, `007`, `10-20` and comma lists like
`3, 7, 10-15`; a malformed value is a 400, never a silently-empty list.
Because `number` is a filter parameter it also cross-filters the facets and
narrow the `groups` payload like every other filter."""

from __future__ import annotations

from urllib.parse import urlencode

import pytest
from conftest import write_project_config
from serve_support import Client

from refdes.serve.server import EditorApp

NUMBER_SCHEMA = """\
site:
  title: "Number filter test"
id:
  width: 3
boards:
  MAIN:
    label: "Main"
  AUX:
    label: "Aux"
link_types:
  satisfies: { inverse: satisfied_by, label: Satisfies }
types:
  requirement:
    prefix: REQ
    fields:
      text: { type: text, required: true }
      tags: { type: list }
  decision:
    prefix: DEC
    fields:
      title: { type: text, required: true }
  log:
    prefix: LOG
    append_only: true
    fields:
      summary: { type: text, required: true }
  note:
    prefix: NOTE
    fields:
      title: { type: text, required: true }
"""

NUMBER_ITEMS = """\
defaults: { type: requirement, board: MAIN }
items:
  - id: REQ-MAIN-003
    text: The board shall boot within 2 s.
    tags: [boot]
  - id: REQ-MAIN-007
    text: The rail shall supply 3.3 V.
    tags: [power, rail]
  - id: REQ-AUX-042
    text: The aux rail shall supply 5 V.
    board: AUX
  - id: DEC-MAIN-105
    type: decision
    title: Use the buck regulator.
  - id: LOG-MAIN-007
    type: log
    summary: Started the rail work.
  - id: LOG-MAIN-012
    type: log
    summary: Logged rail measurements.
  - id: LOG-MAIN-017
    type: log
    summary: Logged boot timings.
  - id: LOG-MAIN-042
    type: log
    summary: Logged the regulator decision.
  - id: LOG-MAIN-070
    type: log
    summary: Closed out the rail work.
  - id: NOTE-AB
    type: note
    title: A note with no entry number.
"""

ALL_IDS = [
    "DEC-MAIN-105",
    "LOG-MAIN-007",
    "LOG-MAIN-012",
    "LOG-MAIN-017",
    "LOG-MAIN-042",
    "LOG-MAIN-070",
    "NOTE-AB",
    "REQ-AUX-042",
    "REQ-MAIN-003",
    "REQ-MAIN-007",
]


@pytest.fixture
def served(tmp_path):
    config = write_project_config(tmp_path, NUMBER_SCHEMA)
    items = tmp_path / "items"
    items.mkdir(exist_ok=True)
    (items / "all.yaml").write_text(NUMBER_ITEMS, encoding="utf-8")
    app = EditorApp(config, poll_interval=60)
    app.start()
    try:
        yield app, Client(app)
    finally:
        app.stop()


def _ids(payload):
    return sorted(row["id"] for row in payload["items"])


def _get(client, **query):
    status, payload = client.api_get("/api/items?" + urlencode(query))
    assert status == 200, payload
    return payload


# ------------------------------------------------------- q searches item ids

@pytest.mark.parametrize(
    "q,expected",
    [
        ("LOG-MAIN-042", ["LOG-MAIN-042"]),  # full id
        ("LOG-MAIN", ["LOG-MAIN-007", "LOG-MAIN-012", "LOG-MAIN-017",
                      "LOG-MAIN-042", "LOG-MAIN-070"]),  # prefix + board
        ("042", ["LOG-MAIN-042", "REQ-AUX-042"]),  # number substring
        ("log-main-042", ["LOG-MAIN-042"]),  # case-insensitive id search
        ("REQ", ["REQ-AUX-042", "REQ-MAIN-003", "REQ-MAIN-007"]),
        # titles and tags still match
        ("regulator", ["DEC-MAIN-105", "LOG-MAIN-042"]),
        ("power", ["REQ-MAIN-007"]),
    ],
)
def test_q_matches_ids_titles_and_tags(served, q, expected):
    _app, client = served
    assert _ids(_get(client, q=q)) == sorted(expected)


# ------------------------------------------------------------ number filter

@pytest.mark.parametrize(
    "number,expected",
    [
        ("7", ["LOG-MAIN-007", "REQ-MAIN-007"]),  # not 017, not 070
        ("007", ["LOG-MAIN-007", "REQ-MAIN-007"]),  # leading zeros
        ("10-20", ["LOG-MAIN-012", "LOG-MAIN-017"]),
        ("010-020", ["LOG-MAIN-012", "LOG-MAIN-017"]),
        ("3, 7, 10-15", ["LOG-MAIN-007", "LOG-MAIN-012",
                         "REQ-MAIN-003", "REQ-MAIN-007"]),
        ("42", ["LOG-MAIN-042", "REQ-AUX-042"]),
        # ids with no trailing number never match, not even a full sweep
        ("0-100000", [i for i in ALL_IDS if i != "NOTE-AB"]),
    ],
)
def test_number_filter(served, number, expected):
    _app, client = served
    payload = _get(client, number=number)
    assert _ids(payload) == sorted(expected)
    assert payload["filters"]["number"] == number  # echoes like every filter


def test_number_ands_with_other_filters(served):
    _app, client = served
    assert _ids(_get(client, type="log", board="MAIN", number="7")) == [
        "LOG-MAIN-007"
    ]
    # 42 also belongs to REQ-AUX-042, which the type/board filters exclude
    assert _ids(_get(client, type="log", board="MAIN", number="42")) == [
        "LOG-MAIN-042"
    ]
    assert _ids(_get(client, q="rail", number="7")) == [
        "LOG-MAIN-007",
        "REQ-MAIN-007",
    ]


@pytest.mark.parametrize("bad", ["abc", "20-10", "1-", "1,", ",1", "1-2-3", "-5", "7-"])
def test_number_rejects_malformed_values(served, bad):
    _app, client = served
    status, payload = client.api_get("/api/items?" + urlencode({"number": bad}))
    assert status == 400, payload
    assert "number" in payload["error"]


# ------------------------------------------------- facets/groups cross-filter

def test_number_cross_filters_facets(served):
    _app, client = served
    payload = _get(client, number="7")
    assert payload["total"] == 2
    # a facet's counts ignore only its own filter: number applies to all
    assert payload["facets"]["type"] == {"log": 1, "requirement": 1}
    assert payload["facets"]["board"] == {"MAIN": 2}
    assert payload["facet_totals"]["type"] == 2
    assert payload["facet_totals"]["board"] == 2


def test_number_narrows_groups(served):
    _app, client = served
    payload = _get(client, number="7")
    assert payload["groups"] == [
        {"workspace": None, "board": "MAIN", "type": "log", "prefix": "LOG", "count": 1},
        {
            "workspace": None,
            "board": "MAIN",
            "type": "requirement",
            "prefix": "REQ",
            "count": 1,
        },
    ]
    both = _get(client, type="log", number="7")
    assert both["groups"] == [
        {"workspace": None, "board": "MAIN", "type": "log", "prefix": "LOG", "count": 1},
    ]
