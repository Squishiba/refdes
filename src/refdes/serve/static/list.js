// The item list pane. Rows come straight from /api/items — the built
// project, never a client-side guess — and each row links to the item view
// while keeping the current filter query in the URL.
//
// Design D3: a row is two lines. Line one is the status dot (red for a failing
// check, amber for an open stage, grey otherwise), the bold id, and on the
// right the type (plus the board when no board filter is active). Line two is
// the title, clamped to two lines by layout.css.

import { filterQuery } from './filters.js';
import { el } from './dom.js';
import { browserStorage } from './storage.js';
import { isHandleDirty, onDraftChange } from './drafts.js';

const RECENT_KEY = 'refdes.editor.recent';
const RECENT_MAX = 8;
const RECENT_SHOWN = 3;

// handle -> the <li> rows for that item (a handle appears in both the Recent
// block and All items). Rebuilt on every renderList; read in place by
// refreshDraftMarkers so a draft change marks rows without a list rebuild, a
// scroll jump, or a focus change.
let rowsByHandle = new Map();

function registerRow(handle, li) {
  if (!handle) return;
  const rows = rowsByHandle.get(handle);
  if (rows) rows.push(li);
  else rowsByHandle.set(handle, [li]);
}

// The marker is a real element (a pseudo-element cannot carry a title or an
// accessible name), present in every row and shown only while the li carries
// `.has-draft` (draftmark.css). Dirtiness is read with isHandleDirty, which
// never loads a draft, never populates drafts.js memory, and never reports a
// corrupt mirror -- so this probe cannot double-report or persist anything.
function applyMarker(li, dirty) {
  li.classList.toggle('has-draft', dirty);
}

export function refreshDraftMarkers() {
  for (const [handle, rows] of rowsByHandle) {
    const dirty = isHandleDirty(handle);
    for (const li of rows) applyMarker(li, dirty);
  }
}

// A browser may serve several projects from different ports: key the Recent
// list on the served origin (one project per server), so two projects never
// share it.
function recentKey() {
  const loc = globalThis.location;
  const scope = loc && loc.origin ? `${loc.origin}${loc.pathname || ''}` : 'refdes';
  return `${RECENT_KEY}:${scope}`;
}

export function loadRecent() {
  const storage = browserStorage();
  if (!storage) return [];
  try {
    const raw = JSON.parse(storage.getItem(recentKey()) || '[]');
    return Array.isArray(raw) ? raw.filter((handle) => typeof handle === 'string') : [];
  } catch (_) {
    return [];
  }
}

// Move `handle` to the front and keep the newest eight. Returns the list the
// caller can hand straight to renderList, even when storage is unavailable.
export function rememberRecent(handle) {
  if (!handle) return loadRecent();
  const next = [handle, ...loadRecent().filter((entry) => entry !== handle)].slice(0, RECENT_MAX);
  const storage = browserStorage();
  if (storage) {
    try {
      storage.setItem(recentKey(), JSON.stringify(next));
    } catch (_) {
      // Keep the in-memory list usable when localStorage refuses the write.
    }
  }
  return next;
}

// Resolve stored handles against the current payload, newest first, skipping
// anything the payload no longer carries and de-duplicating by handle.
function resolveRecent(items, handles) {
  const byRef = new Map();
  for (const item of items) {
    if (item.handle) byRef.set(item.handle, item);
    if (item.id) byRef.set(item.id, item);
  }
  const out = [];
  const seen = new Set();
  for (const ref of handles || []) {
    const item = byRef.get(ref);
    if (!item || seen.has(item.handle)) continue;
    seen.add(item.handle);
    out.push(item);
    if (out.length >= RECENT_SHOWN) break;
  }
  return out;
}

// Label (and an optional "showing first N" note) on the left, the count on the
// right. Grouping the label and note keeps the count pinned right when the note
// is present, instead of centring it as a third flex child.
function listHeader(label, count, note) {
  const head = el('div', 'list-header');
  const left = el('div', 'list-header-left');
  left.appendChild(el('span', 'list-header-label', label));
  if (note) left.appendChild(el('span', 'list-header-note muted', note));
  head.appendChild(left);
  if (count !== null && count !== undefined) {
    head.appendChild(el('span', 'list-header-count', String(count)));
  }
  return head;
}

function row(item, filters, selected, markCurrent) {
  const li = el('li', 'item-row');
  const link = el('a', 'item-link');
  link.href = `#/items/${encodeURIComponent(item.handle)}${filterQuery(filters)}`;
  if (selected && (item.handle === selected || item.id === selected)) {
    // The visual highlight may appear twice (Recent and All items), but only
    // the all-items row claims aria-current, so AT hears "current" once.
    li.classList.add('selected');
    if (markCurrent) link.setAttribute('aria-current', 'true');
  }

  const head = el('div', 'item-head');
  const dot = el('span', 'item-dot');
  if (item.check === 'fail') dot.classList.add('bad');
  else if (item.stage === 'open') dot.classList.add('warn');
  head.appendChild(dot);
  head.appendChild(el('span', 'item-id', item.id || item.handle));
  const draftMark = el('span', 'item-draft');
  draftMark.setAttribute('title', 'unsaved changes');
  draftMark.setAttribute('role', 'img');
  draftMark.setAttribute('aria-label', 'unsaved changes');
  head.appendChild(draftMark);
  link.appendChild(head);

  const meta = el('div', 'item-meta');
  meta.appendChild(el('span', 'item-type', item.type));
  if (item.board && !(filters && filters.board)) meta.appendChild(el('span', 'item-board', item.board));
  link.appendChild(meta);

  link.appendChild(el('div', 'item-title', item.title));
  li.appendChild(link);
  registerRow(item.handle, li);
  return li;
}

export function renderList(container, payload, filters, options = {}) {
  container.textContent = '';
  rowsByHandle = new Map(); // the DOM is rebuilt: drop the previous row registry
  const activeFilters = filters || {};
  const narrowed = Object.keys(activeFilters).length > 0;
  const selected = options.selected || null;
  const recent = narrowed ? [] : resolveRecent(payload.items, options.recent);

  if (recent.length) {
    container.appendChild(listHeader('Recent', null));
    const recentList = el('ul', 'item-list recent-list');
    for (const item of recent) recentList.appendChild(row(item, activeFilters, selected, false));
    container.appendChild(recentList);
  }

  const note = payload.total > payload.items.length ? `showing first ${payload.items.length}` : null;
  container.appendChild(listHeader(narrowed ? 'Matching' : 'All items', payload.total, note));

  const list = el('ul', 'item-list all-items');
  for (const item of payload.items) list.appendChild(row(item, activeFilters, selected, true));
  container.appendChild(list);
  if (!payload.items.length) container.appendChild(el('p', 'muted list-empty', 'No items match these filters.'));
  refreshDraftMarkers(); // initial state, incl. a mirror only sessionStorage holds (post-reload)
}

// The item list follows the drafts as they change, in place. Subscribing here
// (not in app.js) keeps the wiring with the rows it owns: the callback only
// toggles a class on rows already in the DOM, so the list is never rebuilt,
// its scroll position never moves, and keyboard focus is untouched.
onDraftChange(() => refreshDraftMarkers());
