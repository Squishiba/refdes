// The editor shell: a hash router over #/items[?filters] and
// #/items/<handle>[?filters]. The filter query is the state — reload and
// deep links land on the same view. Everything shown is fetched from the
// API; nothing here computes a project fact.

import { api } from './api.js';
import { parseFilters, filterQuery, treeQuery, renderSidebar, updateScope } from './filters.js';
import { renderList, loadRecent, rememberRecent } from './list.js';
import { renderItem, destroyLiveCalc } from './item.js';
import { createForm } from './create.js';
import { createBoardsPanel } from './boards.js';
import { mountNavisPanel, homeNavisToggle } from './navis-panel.js';
import { homeSidePanel } from './sidepanel.js';
import { initRail } from './layout.js';
import { createTourControl, createTourInvite, startTour } from './tour.js';

const banner = document.getElementById('banner');
const sidebar = document.getElementById('sidebar');
const listPane = document.getElementById('list');
const detailPane = document.getElementById('detail');
const leftColumn = document.getElementById('leftcol');
const railToggle = document.getElementById('rail-toggle');

// The filters and the item list share one left column (design D1); ☰ collapses
// it to a rail and the browser remembers the choice.
initRail(leftColumn, railToggle);

// The tutorial (tour.js) is an overlay, not a route: it owns no pane, so no
// pane-clear teardown applies to it. The Tour button lives in the top bar;
// the invite bar mounts under it and re-checks (seen? list route?) on every
// navigation.
const tourInvite = createTourInvite({ launch: () => startTour() });
const topbar = document.querySelector('.topbar');
if (topbar && topbar.parentNode) topbar.parentNode.insertBefore(tourInvite.node, topbar.nextSibling);
window.addEventListener('hashchange', tourInvite.refresh);
createTourControl({ launch: () => startTour() });

function parseRoute() {
  const hash = location.hash || '#/items';
  const q = hash.indexOf('?');
  const path = q === -1 ? hash : hash.slice(0, q);
  const filters = parseFilters(hash);
  if (path === '#/new') {
    // #/new?type=log&amends=LOG-001 — the amend affordance links here so the
    // form opens pre-filled; the form itself fetches the schema it needs.
    return { name: 'create', handle: null, filters, params: new URLSearchParams(q === -1 ? '' : hash.slice(q + 1)) };
  }
  if (path === '#/boards') {
    return { name: 'boards', handle: null, filters };
  }
  const m = path.match(/^#\/items(?:\/(.+))?$/);
  if (!m) return { name: 'items', handle: null, filters };
  return { name: 'item', handle: m[1] ? decodeURIComponent(m[1]) : null, filters };
}

let requestSeq = 0;

// The scope row's groups are a second request over the non-grouping filters
// only, so selecting a type/board/workspace does not shrink the option counts.
// Its result is reused while that non-grouping query is unchanged (a scope
// change is one request, not two); a free-text/tag/... change refetches it. A
// rebuild invalidates it.
let groupsCache = { key: null, groups: null };

function invalidateGroups() {
  groupsCache = { key: null, groups: null };
}

async function renderRoute() {
  const route = parseRoute();
  const seq = ++requestSeq;
  const groupsKey = treeQuery(route.filters);
  const cached = groupsCache.key === groupsKey;
  const listPromise = api(`/api/items${filterQuery(route.filters)}`);
  const groupsPromise = cached
    ? Promise.resolve(groupsCache.groups)
    : api(`/api/items${groupsKey}`).then((groups) => groups.groups || []).catch(() => null);
  let payload;
  try {
    payload = await listPromise;
  } catch (err) {
    sidebar.textContent = '';
    listPane.textContent = '';
    const p = document.createElement('p');
    p.className = 'banner bad';
    p.textContent = err.status === 400
      ? `Bad filter: ${err.message}`
      : `Could not load items: ${err.message}`;
    listPane.appendChild(p);
    return;
  }
  if (seq !== requestSeq) return; // superseded by a newer navigation
  // Render the list, attention line and filters as soon as the list answers.
  // The scope row is filled in when its own (secondary) request resolves, so a
  // slow or hung groups request never delays or breaks the list.
  const setFilters = (next) => {
    location.hash = `#/items${filterQuery(next)}`;
  };
  let scopeBlock = renderSidebar(
    sidebar, payload, cached ? groupsCache.groups : undefined, route.filters, setFilters,
  );
  // A visible item view is an "opened" item: add it to this browser's Recent
  // list (keyed on the served project) before rendering, so it shows first.
  const opened = route.handle
    && payload.items.find((item) => item.handle === route.handle || item.id === route.handle);
  const recent = route.handle
    ? rememberRecent((opened && opened.handle) || route.handle)
    : loadRecent();
  renderList(listPane, payload, route.filters, {
    selected: opened ? opened.handle : route.handle,
    recent,
  });
  if (!cached) {
    // A cache hit already rendered the real scope synchronously; only fill the
    // pending block once, when a freshly fetched groups payload resolves.
    groupsPromise.then((groups) => {
      if (seq !== requestSeq) return; // a newer route owns the sidebar now
      if (groups !== null) groupsCache = { key: groupsKey, groups };
      scopeBlock = updateScope(scopeBlock, groups, route.filters, setFilters);
    });
  }
  if (route.name === 'create') {
    destroyLiveCalc(detailPane); // the pane may still hold the item view's live panel (§3.8)
    homeNavisToggle(); // no item header here: the toggle falls back to its fixed spot
    homeSidePanel(detailPane); // no item panel: give the pane back its width
    detailPane.textContent = '';
    detailPane.appendChild(createForm({
      type: route.params.get('type'),
      amends: route.params.get('amends'),
      board: route.params.get('board'),
      workspace: route.params.get('workspace'),
    }));
  } else if (route.name === 'boards') {
    destroyLiveCalc(detailPane); // the pane may still hold the item view's live panel (§3.8)
    homeNavisToggle(); // no item header here: the toggle falls back to its fixed spot
    homeSidePanel(detailPane); // no item panel: give the pane back its width
    detailPane.textContent = '';
    detailPane.appendChild(createBoardsPanel());
  } else if (route.handle) {
    renderItem(detailPane, route.handle);
  } else if (payload.items.length === 1) {
    renderItem(detailPane, payload.items[0].handle);
  } else {
    destroyLiveCalc(detailPane); // empty selection: same clear, same teardown (§3.8)
    homeNavisToggle(); // no item header here either
    homeSidePanel(detailPane); // and no side panel
    detailPane.textContent = '';
    const p = document.createElement('p');
    p.className = 'muted';
    p.textContent = 'Select an item.';
    detailPane.appendChild(p);
  }
}

window.addEventListener('hashchange', renderRoute);

const gitBadge = document.getElementById('git-badge');
let openRevision = null;   // the revision the current view was loaded against

function showGit(git) {
  if (!git || !git.available) { gitBadge.hidden = true; return; }
  const dirty = git.worktree_dirty ? ' \u00b7 modified' : '';
  const staged = git.index_dirty ? ' \u00b7 staged' : '';
  gitBadge.textContent = `${git.branch} @ ${git.head}${dirty}${staged}`;
  gitBadge.hidden = false;
}

function showBanner(info) {
  const messages = [];
  if (info.load_error) messages.push(`The project no longer loads: ${info.load_error}`);
  else if (info.stale) messages.push('The project changed on disk; rebuilding\u2026');
  if (openRevision !== null && info.revision !== openRevision) {
    messages.push('The files changed since this page was loaded.');
  }
  banner.textContent = messages.join(' ');
  banner.className = info.load_error ? 'banner bad' : 'banner';
  banner.hidden = messages.length === 0;
}

let lastServed = null;
export async function poll() {
  try {
    const info = await api('/api/revision');
    showGit(info.git);
    showBanner(info);
    if (lastServed !== null && info.serial !== lastServed) {
      window.dispatchEvent(new CustomEvent('refdes:rebuilt', { detail: info }));
    }
    lastServed = info.serial;
  } catch (err) {
    banner.textContent = `Lost contact with refdes serve (${err.message}). It may have been stopped.`;
    banner.className = 'banner bad';
    banner.hidden = false;
  }
}

// A rebuild re-renders the view; an unsaved draft survives it because drafts
// live in drafts.js, not in the DOM the re-render replaces.
window.addEventListener('refdes:rebuilt', () => {
  invalidateGroups();
  renderRoute();
});

// live-calc dropped a response as stale-model: the form's baseline trails
// the served model (the rebuild raced between the view's GET and the
// baseline capture). Re-render now — the draft survives — and let the next
// poll re-capture the baseline from the model the view was just refetched
// against. This cannot storm (round 7): live-calc never fires it for a
// draft-backed baseline (a conflict form INTENTIONALLY trails the model —
// re-rendering keeps the same baseline and only destroys the conflict box),
// and never twice for the same dropped server revision — if the re-sync
// did not fix it, it will not. A genuinely new model revision fires again.
window.addEventListener('refdes:stale-calc', () => {
  lastServed = null;
  invalidateGroups();
  renderRoute();
});

// The read-only Navis panel (design §11, N5d-1): the shell mounts it once
// on the body and owns nothing of its content — the module fetches
// /api/navis itself and rides the same poller's `refdes:rebuilt` signal
// (a save lands in it on the next poll), so there is no second poller here.
// The body test is for node harnesses that stub `document` minimally; a
// module script in the real page always runs after the body exists.
if (document.body) mountNavisPanel(document.body, api);

// The baseline serial must be captured before the first view is fetched.
// The serve answers the two boot fetches on parallel handler threads, so a
// watcher rebuild landing between them is ordered by arrival: poll-first
// leaves lastServed at or behind the view's build (a rebuild between them
// fires `refdes:rebuilt` on the next poll and the view re-renders);
// view-first can capture a serial NEWER than the view's build, and then no
// rebuild event ever fires — live-calc's revision guard drops every
// response for the life of the draft, silently.
poll().then(renderRoute);
setInterval(poll, 2000);
