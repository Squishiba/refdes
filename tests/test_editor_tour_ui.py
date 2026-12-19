"""The interactive tutorial engine: tour.js walks tutcontent.js over the live
editor as an OVERLAY (it is not a route: it owns no pane and adds no
pane-clears), spotlighting each step's selector, skipping missing targets,
running demo() callbacks with a cleanup contract, and persisting progress in
browserStorage under refdes.editor.tour. The pins this file enforces, under
the same node + FakeNode posture as ``test_editor_review_ui.py``:

- the registries: every HELP_TEXTS / TOUR_STEPS entry carries a non-empty
  sel string, title and text; step ids are unique;
- the walk: steps render in order, a missing target is skipped (and recorded),
  the counter reads "3 / 3" after skipping "2";
- persistence: a step writes {seen: true, step: N}; Finish clears the key,
  Escape keeps it;
- demos: a demo() mounts into the popover's host, its cleanup runs on the
  step advance (and the host detaches);
- teardown: Escape destroys the overlay; a nav step sets location.hash and
  awaits the hashchange before highlighting;
- hover help: Shift+H toggles, a click on a help target pops the card
  (title + text), Escape closes the card first and exits on the second press;
- the shell: index.html carries the Tour button and loads tour.css, app.js
  wires the control and the invite; every class tour.js/tutcontent.js builds
  has a rule in tour.css, the keyframes exist, and everything animated is
  disabled under prefers-reduced-motion.

These tests are written to be RUN; per the task's overnight rule they were
not executed (no pytest, no node harness runs)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess

import pytest

STATIC = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "refdes", "serve", "static"
)

NODE = shutil.which("node")

NODE_TIMEOUT_S = 120

HARNESS = r"""
const STATIC = __STATIC__;
const url = (name) => `file://${STATIC}/${name}`;

class FakeNode {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.children = [];
    this.listeners = {};
    this.dataset = {};
    this.attrs = {};
    this.parentNode = null;
    this.hidden = false;
    this.id = '';
    this.style = {};
    this.rect = null;
    this._text = '';
  }
  set className(v) { this._cls = String(v); }
  get className() { return this._cls || ''; }
  // DOM-faithful textContent: assigning text replaces every child; reading
  // concatenates the children when there are any.
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this.children.length
      ? this.children.map((c) => c.textContent).join('')
      : this._text;
  }
  get firstChild() { return this.children[0] || null; }
  appendChild(child) { child.parentNode = this; this.children.push(child); return child; }
  insertBefore(child, ref) {
    const at = this.children.indexOf(ref);
    child.parentNode = this;
    if (at < 0) this.children.push(child);
    else this.children.splice(at, 0, child);
    return child;
  }
  removeChild(child) {
    this.children = this.children.filter((c) => c !== child);
    child.parentNode = null;
    return child;
  }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; }
  getBoundingClientRect() {
    return this.rect || { left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 };
  }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
  }
  dispatch(type, event = {}) {
    const detail = Object.assign({ type, target: this }, event);
    for (const fn of (this.listeners[type] || []).slice()) fn(detail);
  }
  click() { this.dispatch('click'); }
  focus() {}
}

function makeEvents(extra) {
  return Object.assign({
    listeners: {},
    addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); },
    removeEventListener(type, fn) {
      this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn);
    },
    dispatch(type, event = {}) {
      const detail = Object.assign({ type, target: this }, event);
      for (const fn of (this.listeners[type] || []).slice()) fn(detail);
    },
  }, extra);
}

const windowStub = makeEvents({ innerWidth: 1200, innerHeight: 900 });
const locationStub = {
  _hash: '#/items',
  get hash() { return this._hash; },
  set hash(v) {
    if (this._hash === v) return;
    this._hash = v;
    windowStub.dispatch('hashchange');
  },
};

function storageStub() {
  const store = new Map();
  return {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  };
}

function mk(tag, cls, id) {
  const n = new FakeNode(tag);
  if (cls) n.className = cls;
  if (id) n.id = id;
  return n;
}

const body = new FakeNode('body');
const documentStub = makeEvents({
  body,
  createElement: (tag) => new FakeNode(tag),
  createElementNS: (ns, tag) => new FakeNode(tag),
  querySelector: (sel) => (String(sel).includes('refdes-token') ? { content: 'tok' } : null),
  getElementById: (id) => {
    const queue = body.children.slice();
    while (queue.length) {
      const n = queue.shift();
      if (n.id === id) return n;
      queue.push(...n.children);
    }
    return null;
  },
});

globalThis.document = documentStub;
globalThis.window = windowStub;
globalThis.location = locationStub;
globalThis.localStorage = storageStub();
globalThis.requestAnimationFrame = (fn) => setTimeout(fn, 0);

// The page, as the shell has it: the top bar with the Tour button, the rail
// toggle, the list pane and the detail pane (with rects to spotlight).
const header = mk('header', 'topbar');
const tourBtn = mk('button', 'btn tour-btn', 'tour-btn');
header.appendChild(tourBtn);
const railBtn = mk('button', 'rail-toggle', 'rail-toggle');
const listPane = mk('section', 'list', 'list');
const detailPane = mk('section', 'detail', 'detail');
body.appendChild(header);
body.appendChild(railBtn);
body.appendChild(listPane);
body.appendChild(detailPane);
header.rect = { left: 0, top: 0, right: 1200, bottom: 42, width: 1200, height: 42 };
listPane.rect = { left: 10, top: 120, right: 310, bottom: 600, width: 300, height: 480 };
detailPane.rect = { left: 320, top: 120, right: 1100, bottom: 800, width: 780, height: 680 };

function findByClass(root, cls) {
  if ((root.className || '').split(/\s+/).includes(cls)) return root;
  for (const child of root.children) {
    const hit = findByClass(child, cls);
    if (hit) return hit;
  }
  return null;
}

const tick = (ms) => new Promise((r) => setTimeout(r, ms));
const counterText = () => {
  const c = findByClass(documentStub.body, 'tour-counter');
  return c ? c.textContent : null;
};

const { startTour, createTourControl, createTourInvite, TOUR_STORAGE_KEY } = await import(url('tour.js'));
const { HELP_TEXTS, TOUR_STEPS } = await import(url('tutcontent.js'));

const results = {};

// -- the registries: complete entries, unique ids, string selectors
results.helpCount = HELP_TEXTS.length;
results.stepCount = TOUR_STEPS.length;
results.helpRegistryOk =
  HELP_TEXTS.length > 0 &&
  HELP_TEXTS.every(
    (h) => h && typeof h.sel === 'string' && h.sel && typeof h.title === 'string' && h.title &&
      typeof h.text === 'string' && h.text
  );
results.stepsRegistryOk =
  TOUR_STEPS.length > 0 &&
  TOUR_STEPS.every(
    (s) => s && typeof s.id === 'string' && s.id && typeof s.sel === 'string' && s.sel &&
      typeof s.title === 'string' && s.title && typeof s.text === 'string' && s.text
  );
results.stepIdsUnique = new Set(TOUR_STEPS.map((s) => s.id)).size === TOUR_STEPS.length;

// The follow-along step is practice-driven; the item-pane steps open (and
// keep) an item instead of navigating to the list, which would hide the
// pane they spotlight.
results.practiceStepOk = (() => {
  const s = TOUR_STEPS.find((x) => x.id === 'open-an-item');
  return !!s && s.practice === true && typeof s.done === 'function';
})();
results.itemPaneNavsOk =
  ['field-grid', 'format-bar', 'live-calc', 'save-bar', 'side-panel'].every(
    (id) => TOUR_STEPS.find((x) => x.id === id).nav === 'first-item'
  ) &&
  ['welcome', 'sidebar-search', 'list-rows', 'open-an-item'].every(
    (id) => TOUR_STEPS.find((x) => x.id === id).nav === '#/items'
  );

// -- the top-bar control: glyph injected, click launches
{
  let launches = 0;
  const control = createTourControl({ doc: documentStub, launch: () => { launches += 1; } });
  results.controlWired = control.node === tourBtn;
  results.controlIcon = tourBtn.children.some(
    (c) => c.tagName === 'SVG' && c.getAttribute('class') === 'ico'
  );
  tourBtn.click();
  results.controlLaunches = launches;
}

// -- the invite bar: list route + unseen only, No thanks marks seen
{
  const store = storageStub();
  locationStub.hash = '#/items';
  const invite = createTourInvite({ storage: store, doc: documentStub });
  results.inviteShown = invite.node.hidden === false;
  results.inviteOpensBodyClass =
    (body.className || '').split(/\s+/).includes('tour-invite-open');
  locationStub.hash = '#/items/REQ-001';
  invite.refresh();
  results.inviteHiddenOnItem = invite.node.hidden === true;
  results.inviteClassGoneOnItem =
    !(body.className || '').split(/\s+/).includes('tour-invite-open');
  locationStub.hash = '#/items';
  invite.refresh();
  results.inviteBackOnList = invite.node.hidden === false;
  findByClass(invite.node, 'tour-invite-dismiss').click();
  results.dismissHides = invite.node.hidden === true;
  results.dismissClassGone =
    !(body.className || '').split(/\s+/).includes('tour-invite-open');
  results.dismissSeen = JSON.parse(store.getItem(TOUR_STORAGE_KEY)).seen === true;
  const seenStore = storageStub();
  seenStore.setItem(TOUR_STORAGE_KEY, JSON.stringify({ seen: true, step: 3 }));
  const invite2 = createTourInvite({ storage: seenStore });
  results.seenHidesInvite = invite2.node.hidden === true;
}

// -- the walk: in-order steps, missing target skipped + recorded, demo
//    cleanup on advance, persistence, Finish clears and tears down
{
  const store = storageStub();
  const cleaned = [];
  const steps = [
    {
      id: 's1', sel: '#list', title: 'One', text: 'first step',
      demo: (host, ctx) => {
        host.appendChild(ctx.el('p', 'tour-demo-note', 'worked example'));
        return () => { host.textContent = ''; cleaned.push('s1'); };
      },
    },
    { id: 's2', sel: '#no-such-element', title: 'Two', text: 'skipped' },
    { id: 's3', sel: '.detail', title: 'Three', text: 'third step' },
  ];
  const tour = startTour({ doc: documentStub, win: windowStub, loc: locationStub, storage: store, steps });
  await tick(40);
  results.stepOneCounter = counterText();
  results.demoMounted = findByClass(documentStub.body, 'tour-demo') !== null;
  results.demoText = (findByClass(documentStub.body, 'tour-demo') || { textContent: '' }).textContent;
  results.cleanupBeforeAdvance = cleaned.length === 0;
  findByClass(documentStub.body, 'tour-next').click();
  await tick(40);
  results.afterNextCounter = counterText();
  results.skipped = tour.skipped;
  results.demoCleanedOnAdvance = cleaned.join(',') === 's1';
  results.demoDetached = findByClass(documentStub.body, 'tour-demo') === null;
  results.persistedStep = JSON.parse(store.getItem(TOUR_STORAGE_KEY));
  findByClass(documentStub.body, 'tour-finish').click();
  results.finishCleared = store.getItem(TOUR_STORAGE_KEY) === null;
  results.finishOverlayGone = findByClass(documentStub.body, 'tour-overlay') === null;
}

// -- a nav step: the hash is applied before the target is highlighted
{
  locationStub.hash = '#/items';
  const steps = [{ id: 'n1', nav: '#/new', sel: '.detail', title: 'Nav', text: 'a nav step' }];
  const tour = startTour({ doc: documentStub, win: windowStub, loc: locationStub, storage: storageStub(), steps });
  await tick(40);
  results.navApplied = locationStub.hash === '#/new';
  results.navCounter = counterText();
  tour.destroy();
}

// -- a practice step: the overlay yields clicks; meeting the goal advances
{
  locationStub.hash = '#/items';
  const steps = [
    {
      id: 'drill', sel: '#list', title: 'Do it', text: 'click a row',
      practice: true, done: () => locationStub.hash.startsWith('#/items/'),
    },
    { id: 'after', sel: '.detail', title: 'After', text: 'next step' },
  ];
  const tour = startTour({ doc: documentStub, win: windowStub, loc: locationStub, storage: storageStub(), steps });
  await tick(40);
  const overlay = findByClass(documentStub.body, 'tour-overlay');
  results.practiceClassOn = (overlay.className || '').split(/\s+/).includes('practice');
  locationStub.hash = '#/items/REQ-001';
  await tick(40);
  results.practiceAdvanced = counterText() === '2 / 2';
  const overlay2 = findByClass(documentStub.body, 'tour-overlay');
  results.practiceClassOff = !(overlay2.className || '').split(/\s+/).includes('practice');
  tour.destroy();
}

// -- 'first-item' nav: opens the first list row, keeps an item already open
{
  locationStub.hash = '#/items';
  const link = mk('a', 'item-link');
  // The real anchor: the href ATTRIBUTE carries the relative '#/items/ID'
  // the router matches, while the .href IDL getter resolves it to an
  // absolute URL. The engine must read the attribute.
  link.setAttribute('href', '#/items/REQ-007');
  link.href = 'http://host/#/items/REQ-007';
  const row = mk('li', 'item-row');
  row.appendChild(link);
  listPane.appendChild(row);
  const steps = [{ id: 'fi', nav: 'first-item', sel: '.detail', title: 'FI', text: 'item pane step' }];
  const tour = startTour({ doc: documentStub, win: windowStub, loc: locationStub, storage: storageStub(), steps });
  await tick(40);
  results.firstItemNavOpens = locationStub.hash === '#/items/REQ-007';
  results.firstItemCounter = counterText();
  tour.destroy();
  locationStub.hash = '#/items/REQ-002';
  const tour2 = startTour({ doc: documentStub, win: windowStub, loc: locationStub, storage: storageStub(), steps });
  await tick(40);
  results.firstItemKeepsOpen = locationStub.hash === '#/items/REQ-002';
  tour2.destroy();
  listPane.removeChild(row);
}

// -- Escape: destroys the overlay, keeps the persisted progress
{
  locationStub.hash = '#/items';
  const store = storageStub();
  const steps = [{ id: 'e1', sel: '#list', title: 'Esc', text: 'escape me' }];
  const tour = startTour({ doc: documentStub, win: windowStub, loc: locationStub, storage: store, steps });
  await tick(40);
  results.escOverlayBefore = findByClass(documentStub.body, 'tour-overlay') !== null;
  windowStub.dispatch('keydown', { key: 'Escape' });
  results.escDestroyed = findByClass(documentStub.body, 'tour-overlay') === null;
  const kept = JSON.parse(store.getItem(TOUR_STORAGE_KEY));
  results.escProgressKept = !!kept && kept.seen === true && kept.step === 0;
  tour.destroy();
}

// -- Enter advances to the next step
{
  const steps = [
    { id: 'p1', sel: '#list', title: 'One', text: 'a' },
    { id: 'p2', sel: '.detail', title: 'Two', text: 'b' },
  ];
  const tour = startTour({ doc: documentStub, win: windowStub, loc: locationStub, storage: storageStub(), steps });
  await tick(40);
  windowStub.dispatch('keydown', { key: 'Enter' });
  await tick(40);
  results.enterCounter = counterText();
  tour.destroy();
}

// -- hover help: Shift+H, a click pops the card, Escape closes it first
{
  locationStub.hash = '#/items';
  const steps = [{ id: 'h1', sel: '#list', title: 'H', text: 'help step' }];
  const helpTexts = [{ sel: '#list', title: 'List help', text: 'The list, explained.' }];
  const tour = startTour({
    doc: documentStub, win: windowStub, loc: locationStub, storage: storageStub(), steps, helpTexts,
  });
  await tick(40);
  windowStub.dispatch('keydown', { key: 'H', shiftKey: true });
  documentStub.dispatch('click', { target: listPane });
  const card = findByClass(documentStub.body, 'tour-help-card');
  results.helpShown = !!card && card.hidden === false;
  results.helpText = card ? card.textContent : null;
  windowStub.dispatch('keydown', { key: 'Escape' });
  results.helpClosedFirst = card.hidden === true && findByClass(documentStub.body, 'tour-overlay') !== null;
  windowStub.dispatch('keydown', { key: 'Escape' });
  results.tourExitedAfterHelp = findByClass(documentStub.body, 'tour-overlay') === null;
  tour.destroy();
}

console.log(JSON.stringify(results));
"""


def _run_harness():
    script = HARNESS.replace("__STATIC__", json.dumps(STATIC.replace(os.sep, "/")))
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=NODE_TIMEOUT_S,
        check=False,
    )
    assert proc.returncode == 0, f"node harness failed:\n{proc.stdout}\n{proc.stderr}"
    return json.loads(proc.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(NODE is None, reason="no node on PATH to run the served tour modules")
def test_the_tour_walks_persists_and_destroys_under_node():
    r = _run_harness()

    # (e) the registries the engine walks
    assert r["helpCount"] > 0 and r["stepCount"] > 0
    assert r["helpRegistryOk"] is True
    assert r["stepsRegistryOk"] is True
    assert r["stepIdsUnique"] is True

    # the follow-along step is practice-driven; item-pane steps use first-item
    assert r["practiceStepOk"] is True
    assert r["itemPaneNavsOk"] is True

    # the top-bar control: the Tour button gets its glyph and launches
    assert r["controlWired"] is True
    assert r["controlIcon"] is True
    assert r["controlLaunches"] == 1

    # the invite bar: unseen + list route only, No thanks marks seen
    assert r["inviteShown"] is True
    assert r["inviteOpensBodyClass"] is True
    assert r["inviteClassGoneOnItem"] is True
    assert r["inviteHiddenOnItem"] is True
    assert r["inviteBackOnList"] is True
    assert r["dismissHides"] is True
    assert r["dismissClassGone"] is True
    assert r["dismissSeen"] is True
    assert r["seenHidesInvite"] is True

    # (a) the walk: in order, missing target skipped and recorded
    assert r["stepOneCounter"] == "1 / 3"
    assert r["afterNextCounter"] == "3 / 3"
    assert r["skipped"] == ["s2"]

    # (c) demo: mounted, cleaned on the step advance, host detached
    assert r["demoMounted"] is True
    assert "worked example" in r["demoText"]
    assert r["cleanupBeforeAdvance"] is True
    assert r["demoCleanedOnAdvance"] is True
    assert r["demoDetached"] is True

    # persistence on show; (b) Finish clears the key and the overlay
    assert r["persistedStep"] == {"seen": True, "step": 2}
    assert r["finishCleared"] is True
    assert r["finishOverlayGone"] is True

    # a nav step sets the hash and highlights after the hashchange
    assert r["navApplied"] is True
    assert r["navCounter"] == "1 / 1"

    # a practice step yields its clicks and advances when the goal is met
    assert r["practiceClassOn"] is True
    assert r["practiceAdvanced"] is True
    assert r["practiceClassOff"] is True

    # 'first-item' opens the first row and keeps an item already open
    assert r["firstItemNavOpens"] is True
    assert r["firstItemCounter"] == "1 / 1"
    assert r["firstItemKeepsOpen"] is True

    # (d) Escape destroys the overlay and keeps the progress
    assert r["escOverlayBefore"] is True
    assert r["escDestroyed"] is True
    assert r["escProgressKept"] is True

    # Enter is Next
    assert r["enterCounter"] == "2 / 2"

    # hover help: Shift+H, the card shows title + text, Escape closes it
    # first and exits on the second press
    assert r["helpShown"] is True
    assert r["helpText"] == "List helpThe list, explained."
    assert r["helpClosedFirst"] is True
    assert r["tourExitedAfterHelp"] is True


def test_every_class_the_tour_builds_has_a_rule():
    """Same parity pin as the review panel's: every class tour.js and
    tutcontent.js builds (buttons styled by .btn are exempt, as in
    test_editor_review_ui.py) has a rule in tour.css, the keyframes exist,
    and every animation is disabled under prefers-reduced-motion."""
    tour = open(os.path.join(STATIC, "tour.js"), encoding="utf-8").read()
    content = open(os.path.join(STATIC, "tutcontent.js"), encoding="utf-8").read()
    css = open(os.path.join(STATIC, "tour.css"), encoding="utf-8").read() + open(
        os.path.join(STATIC, "tour-content.css"), encoding="utf-8"
    ).read()
    built = set()
    for source in (tour, content):
        for class_string in re.findall(r"el\('[a-z]+', '([^']+)'", source):
            tokens = class_string.split()
            if "btn" in tokens:
                continue
            built.update(t for t in tokens if t.startswith("tour-"))
    assert built, "the scan must find the classes tour.js builds"
    missing = sorted(c for c in built if ("." + c) not in css)
    assert not missing, f"classes the tour builds with no rule in tour.css: {missing}"

    for name in ("tour-spotlight-in", "tour-popover-in", "tour-btn-wiggle"):
        assert f"@keyframes {name}" in css, f"missing keyframes: {name}"
    assert "steps(3" in css, "the spotlight uses stepped (8-bit) timing"
    assert "steps(4" in css, "the popover slides in steps(4)"
    at = css.index("@media (prefers-reduced-motion: reduce)")
    assert "animation: none" in css[at:], "every animation is off under reduced motion"
    for cls in (".tour-spotlight", ".tour-popover", ".tour-btn .ico"):
        assert cls in css[at:], f"{cls} is animated but not disabled under reduced motion"

    # a practice step makes the OVERLAY click-through (the overlay is the
    # full-viewport hit target; a pass-through blocker inside it is inert),
    # the popover keeps its clicks, and the open invite bar pushes the
    # Navis pill/panel clear of its buttons
    tour_css = open(os.path.join(STATIC, "tour.css"), encoding="utf-8").read()
    at = tour_css.index(".tour-overlay.practice {")
    assert "pointer-events: none" in tour_css[at:at + 80]
    at = tour_css.index(".tour-overlay.practice .tour-popover")
    assert "pointer-events: auto" in tour_css[at:at + 160]
    assert ".tour-blocker.practice" not in tour_css, (
        "the blocker rule is inert while the overlay itself eats clicks"
    )
    for sel in (
        "body.tour-invite-open .navis-toggle",
        "body.tour-invite-open .navis-panel",
    ):
        assert sel in tour_css, f"missing rule: {sel}"


def test_the_shell_loads_and_wires_the_tour():
    index = open(os.path.join(STATIC, "index.html"), encoding="utf-8").read()
    assert 'href="/edit/static/tour.css"' in index, "the editor page must load tour.css"
    assert index.index('href="/edit/static/tour.css"') > index.index(
        'href="/edit/static/style.css"'
    ), "tour.css loads after style.css"
    tour_at = index.index('href="/edit/static/tour.css"')
    script_at = index.index("<script")
    assert tour_at < script_at, "the tour.css link precedes the module script"
    assert 'href="/edit/static/tour-content.css"' in index, (
        "the demos' stylesheet must load beside tour.css"
    )
    content_at = index.index('href="/edit/static/tour-content.css"')
    assert content_at > tour_at, "tour-content.css loads after tour.css"
    assert "/edit/static/" not in index[content_at + len('href="/edit/static/tour-content.css"') : script_at], (
        "tour-content.css is the last css link: no stylesheet loads after it"
    )
    assert re.search(r'<button id="tour-btn" class="btn tour-btn"', index), (
        "index.html must carry the Tour button"
    )
    assert "onclick" not in index and "onload" not in index
    app = open(os.path.join(STATIC, "app.js"), encoding="utf-8").read()
    assert "from './tour.js'" in app, "app.js must import the tour engine"
    assert "createTourControl(" in app and "createTourInvite(" in app
    assert app.index("createTourInvite(") < app.index("createTourControl(")
