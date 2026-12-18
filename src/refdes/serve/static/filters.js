// Filter state lives in the URL: #/items?board=board-a&stage=open. The hash
// query carries exactly the same parameter names the /api/items endpoint
// takes, so a view is deep-linkable, survives reload, and the server's
// `filters` echo is the authority on what is active.

import { el } from './dom.js';
import { browserStorage } from './storage.js';

export const FILTER_PARAMS = [
  'q', 'type', 'board', 'workspace', 'tag', 'file',
  'stage', 'check', 'blocked', 'links_to', 'linked_from', 'missing_verb', 'number',
];

// Facets in the Filters disclosure, in order. Type / board / workspace are not
// here: they are the scope row. The counts come from the server; the UI never
// counts anything itself.
export const FACETS = [
  ['stage', 'Coverage stage'],
  ['check', 'Check state'],
  ['blocked', 'Blocked'],
  ['tag', 'Tag'],
  ['file', 'Source file'],
];

// The three dimensions the scope row groups by. They are exactly the filters
// the groups request must drop: `groups` applies every active filter,
// including these, so keeping them would make the counts collapse after a
// select.
const GROUPING_PARAMS = ['type', 'board', 'workspace'];
const SCOPE_PARAMS = ['workspace', 'board', 'type'];

export function parseFilters(hash) {
  const q = hash.indexOf('?');
  const params = new URLSearchParams(q === -1 ? '' : hash.slice(q + 1));
  const filters = {};
  for (const name of FILTER_PARAMS) {
    const value = params.get(name);
    if (value !== null && value !== '') filters[name] = value;
  }
  return filters;
}

export function filterQuery(filters) {
  const params = new URLSearchParams();
  for (const name of FILTER_PARAMS) {
    const value = filters[name];
    if (value !== undefined && value !== '') params.set(name, value);
  }
  const qs = params.toString();
  return qs ? `?${qs}` : '';
}

// The scope row's own request: every non-grouping filter (so the counts follow
// the free-text box, tags, stage, ...), but not type/board/workspace, and
// `limit=1` because the groups are computed over every match, not the page. It
// is a second request so selecting a scope never shrinks the option counts.
export function treeQuery(filters) {
  const params = new URLSearchParams();
  for (const name of FILTER_PARAMS) {
    if (GROUPING_PARAMS.includes(name)) continue;
    const value = filters[name];
    if (value !== undefined && value !== '') params.set(name, value);
  }
  params.set('limit', '1');
  return `?${params.toString()}`;
}

// One-click behavior on a facet value: set it; clicking the active value
// clears it. Free-text-ish params (q, links_to, ...) are edited in inputs.
export function withFacet(filters, name, value) {
  const next = { ...filters };
  if (next[name] === value) delete next[name];
  else next[name] = value;
  return next;
}

function facetBlock(name, label, filters, counts, onChange) {
  const block = el('div', 'facet');
  block.appendChild(el('h3', null, label));
  const values = Object.entries(counts || {}).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  if (!values.length) block.appendChild(el('p', 'muted', 'none'));
  for (const [value, count] of values) {
    const button = el('button', 'facet-value');
    button.type = 'button';
    button.dataset.facet = name;
    button.dataset.value = value;
    if (filters[name] === value) button.classList.add('active');
    button.appendChild(el('span', 'facet-label', value));
    button.appendChild(el('span', 'facet-count', String(count)));
    button.addEventListener('click', () => onChange(withFacet(filters, name, value)));
    block.appendChild(button);
  }
  return block;
}

function textFilter(name, label, placeholder, filters, onChange) {
  const block = el('div', 'facet');
  block.appendChild(el('h3', null, label));
  const input = el('input', 'text-filter');
  input.type = 'text';
  input.placeholder = placeholder;
  input.value = filters[name] || '';
  input.setAttribute('aria-label', label);
  input.addEventListener('change', () => {
    const next = { ...filters };
    if (input.value.trim()) next[name] = input.value.trim();
    else delete next[name];
    onChange(next);
  });
  block.appendChild(input);
  return block;
}

// --- the scope row (D2) ----------------------------------------------------
// One native <select> per non-trivial level, fed by the same `groups` payload
// the #502 tree used. Counts are summed from the group rows that match the
// levels above, so picking a workspace narrows the board options and a board
// narrows the types, exactly as the old tree did. Null workspace/board groups
// have no filter value; they still show their honest count as a disabled
// option (and remain visible in the list under "any").

const compareText = (a, b) => (a === b ? 0 : a < b ? -1 : 1);

export function scopeLevels(groups) {
  if (!Array.isArray(groups) || !groups.length) return [];
  const levels = [];
  if (new Set(groups.map((group) => group.workspace).filter((value) => value != null)).size > 1) {
    levels.push('workspace');
  }
  if (new Set(groups.map((group) => group.board).filter((value) => value != null)).size > 1) {
    levels.push('board');
  }
  // The type level is always useful, even in a single-type project: it is the
  // one level that can still narrow the list after workspace/board hide.
  levels.push('type');
  return levels;
}

function matchesUpper(group, upper) {
  return Object.entries(upper).every(([name, value]) => value == null || group[name] === value);
}

function levelOptions(groups, level, filters) {
  const upper = {};
  if (level === 'board') {
    if (filters.workspace) upper.workspace = filters.workspace;
  } else if (level === 'type') {
    if (filters.workspace) upper.workspace = filters.workspace;
    if (filters.board) upper.board = filters.board;
  }
  const rows = groups.filter((group) => matchesUpper(group, upper));
  if (level === 'type') {
    const types = new Map();
    for (const group of rows) {
      const entry = types.get(group.type) || { count: 0, prefix: null };
      entry.count += group.count;
      if (entry.prefix == null && group.prefix) entry.prefix = group.prefix;
      types.set(group.type, entry);
    }
    return {
      nullCount: 0,
      values: [...types.entries()]
        .sort((a, b) => compareText(a[0], b[0]))
        .map(([type, entry]) => ({
          value: type,
          label: entry.prefix ? `${entry.prefix} ${type}` : type,
          count: entry.count,
        })),
    };
  }
  const values = new Map();
  let nullCount = 0;
  for (const group of rows) {
    const value = group[level];
    if (value == null) {
      nullCount += group.count;
      continue;
    }
    values.set(value, (values.get(value) || 0) + group.count);
  }
  return {
    nullCount,
    values: [...values.entries()]
      .sort((a, b) => compareText(a[0], b[0]))
      .map(([value, count]) => ({ value, label: value, count })),
  };
}

function option(value, text, disabled) {
  const node = el('option');
  node.value = value;
  node.textContent = text;
  if (disabled) node.disabled = true;
  return node;
}

function scopeNext(groups, filters, level, value) {
  const next = { ...filters };
  if (value && value !== '__null__') next[level] = value;
  else delete next[level];
  const here = SCOPE_PARAMS.indexOf(level);
  for (const lower of SCOPE_PARAMS.slice(here + 1)) {
    const wanted = next[lower];
    if (wanted == null) continue;
    const above = SCOPE_PARAMS.slice(0, SCOPE_PARAMS.indexOf(lower));
    const exists = groups.some((group) => String(group[lower]) === String(wanted)
      && above.every((name) => next[name] == null || String(group[name]) === String(next[name])));
    if (!exists) delete next[lower];
  }
  return next;
}

export function renderScope(container, groups, filters, onChange) {
  const block = el('div', 'scope-block');
  if (groups === undefined) {
    // The list already rendered; the groups request is still in flight.
    block.appendChild(el('p', 'muted scope-note', 'Loading scope\u2026'));
    container.appendChild(block);
    return block;
  }
  if (groups === null) {
    // The groups request failed: say so once and leave every other facet and
    // the list alone.
    block.appendChild(el('p', 'muted scope-note', 'Scope unavailable'));
    container.appendChild(block);
    return block;
  }
  if (!groups.length) {
    block.appendChild(el('p', 'muted scope-note', 'none'));
    container.appendChild(block);
    return block;
  }

  const row = el('div', 'scope');
  row.appendChild(el('span', 'scope-in', 'In'));
  const levels = scopeLevels(groups);
  for (const level of levels) {
    if (row.children.length > 1) row.appendChild(el('span', 'scope-sep', '\u25b8'));
    const select = el('select', 'scope-select');
    select.dataset.level = level;
    select.setAttribute('aria-label', `Scope by ${level}`);
    select.appendChild(option('', `any ${level}`, false));
    const options = levelOptions(groups, level, filters);
    if (options.nullCount) {
      select.appendChild(option('__null__', `(no ${level}) (${options.nullCount})`, true));
    }
    for (const entry of options.values) {
      select.appendChild(option(entry.value, `${entry.label} (${entry.count})`, false));
    }
    select.value = filters[level] || '';
    if (filters[level]) select.classList.add('set');
    select.addEventListener('change', () => onChange(scopeNext(groups, filters, level, select.value)));
    row.appendChild(select);
  }
  if (SCOPE_PARAMS.some((name) => filters[name])) {
    const clear = el('a', 'scope-clear', 'clear');
    clear.setAttribute('href', '#');
    clear.addEventListener('click', (event) => {
      if (event && event.preventDefault) event.preventDefault();
      const next = { ...filters };
      for (const name of SCOPE_PARAMS) delete next[name];
      onChange(next);
    });
    row.appendChild(clear);
  }
  block.appendChild(row);
  container.appendChild(block);
  return block;
}

// Fill the scope block that was rendered while the groups request was
// pending. Only this block is replaced, so the list and the other facets are
// never delayed by (or re-rendered for) the second request.
export function updateScope(block, groups, filters, onChange) {
  const parent = block.parentNode;
  if (!parent) return block;
  const fresh = renderScope(el('div'), groups, filters, onChange);
  parent.replaceChild(fresh, block);
  return fresh;
}

// --- the attention line and the Filters disclosure (D4) --------------------

const FILTERS_OPEN_KEY = 'refdes.editor.filtersopen';

function filtersOpen(storage) {
  try {
    return Boolean(storage) && storage.getItem(FILTERS_OPEN_KEY) === '1';
  } catch (_) {
    return false;
  }
}

function writeFiltersOpen(open, storage) {
  try {
    if (storage) storage.setItem(FILTERS_OPEN_KEY, open ? '1' : '0');
  } catch (_) {
    // Private mode or a full quota: the disclosure still works this visit.
  }
}

// The line under the scope row: failing/open quick filters, then the Filters
// disclosure holding every facet that is not scope or search. The counts come
// from the list payload's own facets -- already cross-filtered for the current
// scope, search and other filters -- never from a client-side recount.
export function renderAttention(container, payload, filters, onChange, panel, storage) {
  container.textContent = '';
  const facets = (payload && payload.facets) || {};
  const fail = (facets.check && facets.check.fail) || 0;
  const open = (facets.stage && facets.stage.open) || 0;

  if (fail) container.appendChild(attentionChip('bad', `${fail} failing`, filters.check === 'fail',
    () => onChange(withFacet(filters, 'check', 'fail'))));
  if (open) container.appendChild(attentionChip('warn', `${open} open`, filters.stage === 'open',
    () => onChange(withFacet(filters, 'stage', 'open'))));
  if (!fail && !open) container.appendChild(el('span', 'muted attention-empty', 'nothing failing or open here'));

  container.appendChild(el('span', 'attention-spacer'));
  const toggle = el('button', 'filters-toggle');
  toggle.type = 'button';
  container.appendChild(toggle);

  let openDisclosure = filtersOpen(storage);
  const apply = () => {
    panel.hidden = !openDisclosure;
    toggle.textContent = `${openDisclosure ? '\u25be' : '\u25b8'} Filters`;
    toggle.setAttribute('aria-expanded', openDisclosure ? 'true' : 'false');
  };

  panel.textContent = '';
  panel.className = 'filters-panel';
  for (const [name, label] of FACETS) {
    panel.appendChild(facetBlock(name, label, filters, facets[name], onChange));
  }
  panel.appendChild(textFilter('links_to', 'Links to', 'item id or key', filters, onChange));
  panel.appendChild(textFilter('linked_from', 'Linked from', 'item id or key', filters, onChange));
  panel.appendChild(textFilter('missing_verb', 'Missing link verb', 'e.g. satisfies', filters, onChange));
  panel.appendChild(textFilter('number', 'Entry number', 'e.g. 42 or 10-20', filters, onChange));
  const clear = el('button', 'clear-filters');
  clear.type = 'button';
  clear.textContent = 'Clear all filters';
  clear.addEventListener('click', () => onChange({}));
  panel.appendChild(clear);

  apply();
  toggle.addEventListener('click', () => {
    openDisclosure = !openDisclosure;
    writeFiltersOpen(openDisclosure, storage);
    apply();
  });
  return toggle;
}

function attentionChip(kind, text, active, onClick) {
  const chip = el('button', 'attention-chip');
  chip.type = 'button';
  const dot = el('span', `attention-dot ${kind}`, '\u25cf ');
  dot.setAttribute('aria-hidden', 'true');
  chip.appendChild(dot);
  chip.appendChild(el('span', 'attention-label', text));
  if (active) chip.classList.add('active');
  chip.addEventListener('click', onClick);
  return chip;
}

function searchBox(filters, onChange) {
  const wrap = el('div', 'search-box');
  const input = el('input', 'text-filter search-filter');
  input.type = 'text';
  input.placeholder = 'id, title, or tags';
  input.setAttribute('placeholder', 'id, title, or tags');
  input.setAttribute('aria-label', 'Search');
  input.value = filters.q || '';
  input.addEventListener('change', () => {
    const next = { ...filters };
    if (input.value.trim()) next.q = input.value.trim();
    else delete next.q;
    onChange(next);
  });
  wrap.appendChild(input);
  return wrap;
}

// Active non-scope filters as removable chips above the list. The scope row
// already shows workspace/board/type; repeating them here would be noise.
function renderActiveChips(container, filters, onChange) {
  const chips = el('div', 'active-filters');
  for (const name of FILTER_PARAMS) {
    if (SCOPE_PARAMS.includes(name)) continue;
    const value = filters[name];
    if (value === undefined || value === '') continue;
    const chip = el('span', 'active-chip');
    chip.appendChild(el('span', 'active-chip-label', `${name}: ${value}`));
    const remove = el('button', 'active-chip-remove', '\u00d7');
    remove.type = 'button';
    remove.setAttribute('aria-label', `Remove ${name} filter`);
    remove.addEventListener('click', () => {
      const next = { ...filters };
      delete next[name];
      onChange(next);
    });
    chip.appendChild(remove);
    chips.appendChild(chip);
  }
  if (chips.children.length) container.appendChild(chips);
  return chips;
}

export function renderSidebar(container, payload, groups, filters, onChange) {
  container.textContent = '';
  container.appendChild(searchBox(filters, onChange));
  const scope = renderScope(container, groups, filters, onChange);
  // Boards management lives with the scope controls it changes (route #/boards).
  const boardsNav = el('div', 'boards-nav');
  const boardsButton = el('button', 'boards-open', 'Boards');
  boardsButton.type = 'button';
  boardsButton.setAttribute('title', 'Manage the project boards');
  boardsButton.addEventListener('click', () => {
    location.hash = '#/boards';
  });
  boardsNav.appendChild(boardsButton);
  container.appendChild(boardsNav);
  const line = el('div', 'attention-line');
  const panel = el('div', 'filters-panel');
  renderAttention(line, payload, filters, onChange, panel, browserStorage());
  container.appendChild(line);
  container.appendChild(panel);
  renderActiveChips(container, filters, onChange);
  return scope;
}
