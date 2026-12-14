// The docked side panel (design docs/design/editor-compact-layout.md, D8;
// slice W4a). Links, Checks, Coverage and Preview live in tabs on the right of
// the item pane; the panel collapses to a 46 px rail of tab icons. The blocks
// it shows are the ones item.js used to render below the body -- this module
// only places them and owns the tab/rail state. The open tab and the collapsed
// choice are remembered in localStorage (storage.js); the scroll position is
// carried across a re-render by item.js's update.js helpers (data-scroll-key).
//
// The Checks count is the number of checks whose `ok` is false. Diagnostics are
// deliberately not added: a failing check already travels as a
// `check_violation` diagnostic (build.py emits both), so adding diagnostics
// would double-count it, and a non-check diagnostic is not a failing check.

import { el } from './dom.js';
import { icon } from './icons.js';
import { browserStorage } from './storage.js';
import { getDraft, onDraftChange } from './drafts.js';
import { effectiveLinks } from './pickers.js';

const TAB_KEY = 'refdes.sidepanel.tab';
const COLLAPSED_KEY = 'refdes.sidepanel.collapsed';
const TABS = ['links', 'checks', 'coverage', 'preview'];
const NARROW_PX = 1200;

// The pane-level channel between the header's summary line (item.js) and the
// panel: RAIL_EVENT says the rail state changed, EDIT_LINKS_EVENT asks the
// panel to open on the Links tab.
export const RAIL_EVENT = 'refdes:sidepanel:rail';
export const EDIT_LINKS_EVENT = 'refdes:sidepanel:edit-links';

function read(storage, key) {
  try { return storage ? storage.getItem(key) : null; } catch (_) { return null; }
}

function write(storage, key, value) {
  try { if (storage) storage.setItem(key, value); } catch (_) { /* stay for the visit */ }
}

function toggleClass(node, name, on) {
  const names = new Set(String(node.className || '').split(/\s+/).filter(Boolean));
  if (on) names.add(name); else names.delete(name);
  node.className = [...names].join(' ');
}

function outgoingCount(item, draft) {
  // What the item WILL link once the draft applies, counted with the one
  // arithmetic the editor chips and the rail's summary line share
  // (pickers.js's effectiveLinks). The badge must move with a pending op,
  // not wait for the save's re-render.
  const perVerb = effectiveLinks(item, draft);
  let total = 0;
  for (const verb of Object.keys(perVerb)) total += perVerb[verb].kept.length + perVerb[verb].added.length;
  return total;
}

function failingCount(item) {
  return (item.checks || []).filter((check) => check.ok === false).length;
}

// The page-session state lives on the host pane, so it survives every
// re-render of the same pane (and an item switch) but starts fresh on a reload.
// Below 1200 px a fresh page opens as a rail; a stored choice only wins on a
// wide window, so an explicit narrow expand lasts until the page reloads.
function session(host, storage) {
  if (host._refdesSidePanel) return host._refdesSidePanel;
  const width = Number(globalThis.innerWidth);
  const narrow = width > 0 && width < NARROW_PX;
  const storedTab = read(storage, TAB_KEY);
  const storedCollapsed = read(storage, COLLAPSED_KEY);
  host._refdesSidePanel = {
    tab: TABS.includes(storedTab) ? storedTab : 'links',
    collapsed: narrow ? true : storedCollapsed === '1',
  };
  return host._refdesSidePanel;
}

// The Navis toggle/panel float over the editor pane (style.css reads
// --navis-right); tell them where the pane's right edge is so they never
// hide behind the panel. Guarded so the minimal Node DOM stubs of the
// harnesses (no documentElement) never throw.
function setNavisRight(px) {
  if (typeof document !== 'undefined' && document.documentElement
    && document.documentElement.style
    && typeof document.documentElement.style.setProperty === 'function') {
    document.documentElement.style.setProperty('--navis-right', px);
  }
}

function markHost(host, collapsed) {
  toggleClass(host, 'sidepanel-host', true);
  toggleClass(host, 'sidepanel-railed', collapsed);
  setNavisRight(collapsed ? '58px' : '392px'); // rail 46px + 12px gap / panel 380px + 12px
}

// Remove the host's space reservation (the create form and the empty selection
// have no panel). The remembered tab/rail state is kept for the session.
export function isRailed(host) {
  return session(host, browserStorage()).collapsed;
}

export function homeSidePanel(host) {
  if (host._refdesPanelDrafts) {
    host._refdesPanelDrafts();
    host._refdesPanelDrafts = null;
  }
  toggleClass(host, 'sidepanel-host', false);
  toggleClass(host, 'sidepanel-railed', false);
  setNavisRight('12px'); // no panel on the create/empty views: float at the viewport edge
}

export function createSidePanel(host, item, parts = {}) {
  const storage = browserStorage();
  const state = session(host, storage);
  // the ROUTE handle the item is rendered under: the draft and every
  // pending-op arithmetic key on it (item.handle can be a surrogate key)
  const handle = parts.handle;
  const counts = {
    links: outgoingCount(item, handle ? getDraft(handle) : null),
    checks: failingCount(item),
  };

  const panel = el('div', 'sidepanel');
  const tabs = el('div', 'sidepanel-tabs');
  tabs.setAttribute('role', 'tablist');
  const panes = el('div', 'sidepanel-panes');
  panes.setAttribute('data-scroll-key', 'sidepanel-body');
  const buttons = new Map();
  const countNodes = new Map();
  const paneNodes = new Map();

  function countLabel(name, label) {
    return counts[name] === undefined ? label : `${label}, ${counts[name]}`;
  }

  // The tab badges are painted, not built, so a pending link op can move the
  // count on the same buttons (the rail shows the very same nodes). The
  // nodes are tracked here, not queried: every harness stub that builds a
  // tab strip is not required to support querySelector.
  function paintTabCounts() {
    for (const [name, label] of [['links', 'Links'], ['checks', 'Checks']]) {
      const button = buttons.get(name);
      if (!button) continue;
      const text = countLabel(name, label);
      button.setAttribute('aria-label', text);
      button.setAttribute('title', text);
      const node = countNodes.get(name);
      if (!node) continue;
      node.textContent = String(counts[name]);
      const variant = counts[name] ? (name === 'checks' ? ' bad' : '') : ' zero';
      node.className = `sidepanel-count${variant}`;
    }
  }

  function makeTab(name, label) {
    const button = el('button', 'sidepanel-tab');
    button.type = 'button';
    button.setAttribute('data-tab', name);
    button.setAttribute('role', 'tab');
    button.setAttribute('id', `sidepanel-tab-${name}`);
    button.setAttribute('aria-controls', `sidepanel-pane-${name}`);
    const glyph = icon(name);
    if (glyph) button.appendChild(glyph);
    button.appendChild(el('span', 'sidepanel-label', label));
    // the rail hides the label and the svg is aria-hidden: every tab keeps
    // its name and tooltip; links/checks get the counted text on top
    button.setAttribute('title', label);
    button.setAttribute('aria-label', label);
    if (counts[name] !== undefined) {
      const node = el('span', 'sidepanel-count', '');
      countNodes.set(name, node);
      button.appendChild(node);
    }
    button.addEventListener('click', () => {
      if (state.collapsed) setCollapsed(false);
      activate(name);
    });
    return button;
  }

  const toggle = el('button', 'sidepanel-toggle');
  toggle.type = 'button';

  function paintToggle() {
    toggle.textContent = '';
    const glyph = icon(state.collapsed ? 'expand' : 'collapse');
    if (glyph) toggle.appendChild(glyph);
    const title = state.collapsed ? 'Expand the panel' : 'Collapse the panel';
    toggle.setAttribute('title', title);
    toggle.setAttribute('aria-label', title);
    toggle.setAttribute('aria-expanded', String(!state.collapsed));
  }

  function buildPreview() {
    if (paneNodes.get('preview')._built) return;
    paneNodes.get('preview')._built = true;
    if (parts.makePreview) {
      const frame = parts.makePreview();
      if (frame) paneNodes.get('preview').appendChild(frame);
    }
  }

  function revealLinks() {
    const node = paneNodes.get('links').querySelectorAll('.links-edit')[0];
    if (node && node.revealLinks) node.revealLinks();
  }

  function activate(name) {
    state.tab = name;
    write(storage, TAB_KEY, name);
    for (const [tab, button] of buttons) {
      const on = tab === name;
      toggleClass(button, 'on', on);
      button.setAttribute('aria-selected', String(on));
      const pane = paneNodes.get(tab);
      if (pane) pane.hidden = !on;
    }
    // The preview iframe is created only when its pane is actually shown, so a
    // rail or another tab never loads the preview page.
    if (name === 'preview' && !state.collapsed) buildPreview();
    if (name === 'links' && !state.collapsed) revealLinks();
  }

  function setCollapsed(next) {
    state.collapsed = next;
    write(storage, COLLAPSED_KEY, next ? '1' : '0');
    toggleClass(panel, 'rail', next);
    markHost(host, next);
    paintToggle();
    if (!next && state.tab === 'preview') buildPreview();
    if (!next && state.tab === 'links') revealLinks();
    // The header's summary line lives in item.js: tell it the rail changed
    // (minimal DOM stubs may have no event dispatch, same guard as below).
    if (host.dispatchEvent) {
      host.dispatchEvent(new CustomEvent(RAIL_EVENT, { detail: { collapsed: next } }));
    }
  }

  const statics = [['links', 'Links', parts.links], ['checks', 'Checks', parts.checks],
    ['coverage', 'Coverage', parts.coverage], ['preview', 'Preview', null]];
  for (const [name, label, blocks] of statics) {
    const pane = el('div', 'sidepanel-pane');
    pane.setAttribute('data-pane', name);
    pane.setAttribute('role', 'tabpanel');
    pane.setAttribute('id', `sidepanel-pane-${name}`);
    pane.setAttribute('aria-labelledby', `sidepanel-tab-${name}`);
    for (const block of blocks || []) {
      if (block) pane.appendChild(block);
    }
    paneNodes.set(name, pane);
    panes.appendChild(pane);
  }
  if (parts.openPreview) paneNodes.get('preview').appendChild(parts.openPreview);

  for (const [name, label] of statics) {
    const button = makeTab(name, label);
    buttons.set(name, button);
    tabs.appendChild(button);
  }
  paintTabCounts();
  // one subscription per pane: a re-render replaces the panel's (and a panel
  // built without a handle leaves none), so the draft's listener list never
  // grows across revisions and never keeps a dead panel's paint alive
  if (host._refdesPanelDrafts) host._refdesPanelDrafts();
  host._refdesPanelDrafts = null;
  if (handle) {
    let lastLinks = JSON.stringify(((getDraft(handle) || {}).links) || {});
    const unsubscribe = onDraftChange((changed) => {
      if (changed !== handle) return;
      counts.links = outgoingCount(item, getDraft(handle));
      paintTabCounts();
      const links = JSON.stringify(((getDraft(handle) || {}).links) || {});
      if (links === lastLinks) return; // a field keystroke must not repaint the line
      lastLinks = links;
      // the rail's summary line rides the same event: the newest paint
      // recomputes it from the draft the badge just moved (the minimal DOM
      // stubs of some harnesses have no event dispatch; the panel itself
      // has already repainted in that case)
      if (host.dispatchEvent) {
        host.dispatchEvent(new CustomEvent(RAIL_EVENT, { detail: { collapsed: state.collapsed } }));
      }
    });
    host._refdesPanelDrafts = unsubscribe;
  }
  // The summary line's "edit links" opens this panel on its Links tab. The
  // newest panel answers; the listener is bound to the pane once.
  host._refdesOpenLinks = () => {
    setCollapsed(false);
    activate('links');
  };
  if (!host._refdesEditLinksBound) {
    host._refdesEditLinksBound = true;
    host.addEventListener(EDIT_LINKS_EVENT, () => {
      if (host._refdesOpenLinks) host._refdesOpenLinks();
    });
  }
  tabs.appendChild(el('span', 'sidepanel-sp'));
  tabs.appendChild(toggle);
  toggle.addEventListener('click', () => setCollapsed(!state.collapsed));

  panel.appendChild(tabs);
  panel.appendChild(panes);
  toggleClass(panel, 'rail', state.collapsed);
  markHost(host, state.collapsed);
  paintToggle();
  activate(state.tab);
  return panel;
}
