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

const TAB_KEY = 'refdes.sidepanel.tab';
const COLLAPSED_KEY = 'refdes.sidepanel.collapsed';
const TABS = ['links', 'checks', 'coverage', 'preview'];
const NARROW_PX = 1200;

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

function outgoingCount(item) {
  return Object.values((item.links && item.links.outgoing) || {})
    .reduce((total, targets) => total + (Array.isArray(targets) ? targets.length : 0), 0);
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

function markHost(host, collapsed) {
  toggleClass(host, 'sidepanel-host', true);
  toggleClass(host, 'sidepanel-railed', collapsed);
}

// Remove the host's space reservation (the create form and the empty selection
// have no panel). The remembered tab/rail state is kept for the session.
export function homeSidePanel(host) {
  toggleClass(host, 'sidepanel-host', false);
  toggleClass(host, 'sidepanel-railed', false);
}

export function createSidePanel(host, item, parts = {}) {
  const storage = browserStorage();
  const state = session(host, storage);
  const counts = { links: outgoingCount(item), checks: failingCount(item) };

  const panel = el('div', 'sidepanel');
  const tabs = el('div', 'sidepanel-tabs');
  tabs.setAttribute('role', 'tablist');
  const panes = el('div', 'sidepanel-panes');
  panes.setAttribute('data-scroll-key', 'sidepanel-body');
  const buttons = new Map();
  const paneNodes = new Map();

  function makeTab(name, label) {
    const button = el('button', 'sidepanel-tab');
    button.type = 'button';
    button.setAttribute('data-tab', name);
    button.setAttribute('role', 'tab');
    button.setAttribute('id', `sidepanel-tab-${name}`);
    button.setAttribute('aria-controls', `sidepanel-pane-${name}`);
    const nameWithCount = counts[name] === undefined ? label : `${label}, ${counts[name]}`;
    button.setAttribute('aria-label', nameWithCount);
    button.setAttribute('title', nameWithCount);
    const glyph = icon(name);
    if (glyph) button.appendChild(glyph);
    button.appendChild(el('span', 'sidepanel-label', label));
    if (counts[name] !== undefined) {
      const variant = counts[name] ? (name === 'checks' ? ' bad' : '') : ' zero';
      button.appendChild(el('span', `sidepanel-count${variant}`, String(counts[name])));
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
  }

  function setCollapsed(next) {
    state.collapsed = next;
    write(storage, COLLAPSED_KEY, next ? '1' : '0');
    toggleClass(panel, 'rail', next);
    markHost(host, next);
    paintToggle();
    if (!next && state.tab === 'preview') buildPreview();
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
  // Focus in a link picker survives a re-render through the same
  // data-edit-key identity update.js already uses for the form controls.
  [...paneNodes.get('links').querySelectorAll('.link-filter')]
    .forEach((input, at) => input.setAttribute('data-edit-key', `sidepanel:link-filter:${at}`));
  if (parts.openPreview) paneNodes.get('preview').appendChild(parts.openPreview);

  for (const [name, label] of statics) {
    const button = makeTab(name, label);
    buttons.set(name, button);
    tabs.appendChild(button);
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
