// Filter state lives in the URL: #/items?board=board-a&stage=open. The hash
// query carries exactly the same parameter names the /api/items endpoint
// takes, so a view is deep-linkable, survives reload, and the server's
// `filters` echo is the authority on what is active.

import { el } from './dom.js';

export const FILTER_PARAMS = [
  'q', 'type', 'board', 'workspace', 'tag', 'file',
  'stage', 'check', 'blocked', 'links_to', 'linked_from', 'missing_verb',
];

// Flat facets rendered in the sidebar, in order. Type / board / workspace are
// not here: they are the Browse tree. The counts come from the server; the UI
// never counts anything itself.
export const FACETS = [
  ['stage', 'Coverage stage'],
  ['check', 'Check state'],
  ['blocked', 'Blocked'],
  ['tag', 'Tag'],
  ['file', 'Source file'],
];

// The three dimensions the Browse tree groups by. They are exactly the filters
// the tree request must drop: `groups` applies every active filter, including
// these, so keeping them would make the tree collapse after a click.
const GROUPING_PARAMS = ['type', 'board', 'workspace'];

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

// The Browse tree's own request: every non-grouping filter (so the counts
// follow the free-text box, tags, stage, ...), but not type/board/workspace,
// and `limit=1` because the groups are computed over every match, not the
// page. It is a second request so clicking a row never shrinks the tree.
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

// --- the Browse tree -------------------------------------------------------
// One workspace -> board -> type tree in place of the old flat type / board /
// workspace facets. `groups` is the server's grouping payload; counts are
// summed from its type rows. Native <details>/<summary> carries the collapse
// state, so the module holds none.

const sameValue = (a, b) => (a == null ? null : a) === (b == null ? null : b);

// An unset ancestor filter matches every value: a hand-typed or bookmarked
// `?board=board-a` (no workspace) still highlights the board, and `?type=x`
// still highlights the type under every workspace/board that has one.
const filterMatches = (filterValue, actualValue) => filterValue == null || sameValue(filterValue, actualValue);

// The one active-row predicate: the highlight and the click both use it, so a
// row drawn active always clears (rather than narrowing) when clicked. `type`
// is the row's type, or null for a board row, or null for a workspace row with
// `board` null too.
function rowIsActive(filters, workspace, board, type) {
  if (type != null) {
    return sameValue(filters.type, type)
      && filterMatches(filters.board, board)
      && filterMatches(filters.workspace, workspace);
  }
  if (board != null) {
    return sameValue(filters.board, board)
      && filterMatches(filters.workspace, workspace);
  }
  return workspace != null && sameValue(filters.workspace, workspace);
}

function compareValues(a, b) {
  if (a === b) return 0;
  if (a === null) return -1;
  if (b === null) return 1;
  return a < b ? -1 : 1;
}

function buildTree(groups) {
  const tree = new Map();
  let anyWorkspace = false;
  for (const group of groups) {
    const workspace = group.workspace == null ? null : group.workspace;
    const board = group.board == null ? null : group.board;
    if (workspace !== null) anyWorkspace = true;
    if (!tree.has(workspace)) tree.set(workspace, new Map());
    const boards = tree.get(workspace);
    if (!boards.has(board)) boards.set(board, []);
    boards.get(board).push(group);
  }
  return { tree, anyWorkspace };
}

function browseButton(kind, workspace, board, type, label, count, active, onClick) {
  const button = el('button', 'facet-value');
  button.type = 'button';
  button.dataset.browse = kind;
  button.dataset.workspace = workspace == null ? '' : workspace;
  button.dataset.board = board == null ? '' : board;
  button.dataset.type = type == null ? '' : type;
  if (active) button.classList.add('active');
  button.appendChild(el('span', 'facet-label', label));
  button.appendChild(el('span', 'facet-count', String(count)));
  button.addEventListener('click', (event) => {
    // The filter button sits inside <summary>: filter without also toggling
    // the disclosure, which the summary marker still does on its own.
    if (event && event.preventDefault) event.preventDefault();
    if (event && event.stopPropagation) event.stopPropagation();
    onClick();
  });
  return button;
}

// "(no board)" / "(no workspace)" group null-valued items, but the API has no
// null filter value. Draw those rows as muted text with the honest count and a
// title, never as a button that looks selectable but cannot select anything.
function staticRow(kind, label, count) {
  const span = el('span', 'facet-value browse-static muted');
  const what = kind === 'workspace' ? 'workspace' : 'board';
  span.setAttribute('title', `items with no ${what}; the filter has no null value`);
  span.appendChild(el('span', 'facet-label', label));
  span.appendChild(el('span', 'facet-count', String(count)));
  return span;
}

function browseBranch(kind, workspace, board, label, count, active, open, onClick, children, clickable) {
  const details = el('details', `browse-node browse-${kind}`);
  details.dataset.browse = kind;
  details.open = open;
  const summary = el('summary', 'browse-summary');
  summary.appendChild(clickable
    ? browseButton(kind, workspace, board, null, label, count, active, onClick)
    : staticRow(kind, label, count));
  details.appendChild(summary);
  for (const child of children) details.appendChild(child);
  return details;
}

function workspaceNext(filters, workspace) {
  const next = { ...filters };
  delete next.board;
  delete next.type;
  if (workspace == null || rowIsActive(filters, workspace, null, null)) delete next.workspace;
  else next.workspace = workspace;
  return next;
}

function boardNext(filters, workspace, board, hasWorkspace) {
  const next = { ...filters };
  delete next.type;
  if (rowIsActive(filters, workspace, board, null)) {
    delete next.board;
  } else {
    if (hasWorkspace) {
      if (workspace === null) delete next.workspace;
      else next.workspace = workspace;
    }
    if (board === null) delete next.board;
    else next.board = board;
  }
  return next;
}

function typeNext(filters, workspace, board, type, hasWorkspace) {
  const next = { ...filters };
  if (rowIsActive(filters, workspace, board, type)) {
    delete next.type;
    return next;
  }
  if (hasWorkspace) {
    if (workspace === null) delete next.workspace;
    else next.workspace = workspace;
  }
  if (board === null) delete next.board;
  else next.board = board;
  next.type = type;
  return next;
}

function typeLabel(group) {
  return group.prefix ? `${group.prefix}  ${group.type}` : group.type;
}

export function renderBrowse(container, groups, filters, onChange) {
  const block = el('div', 'facet browse');
  block.appendChild(el('h3', null, 'Browse'));
  if (groups === undefined) {
    // The list already rendered; the tree request is still in flight.
    block.appendChild(el('p', 'muted browse-note', 'Loading\u2026'));
    container.appendChild(block);
    return block;
  }
  if (groups === null) {
    // The tree request failed: say so once, draw no rows, and leave every
    // other facet and the list alone.
    block.appendChild(el('p', 'muted browse-note', 'Browse tree unavailable'));
    container.appendChild(block);
    return block;
  }
  if (!groups.length) {
    block.appendChild(el('p', 'muted', 'none'));
    container.appendChild(block);
    return block;
  }

  const { tree, anyWorkspace } = buildTree(groups);
  const openAll = groups.length <= 12;

  for (const workspace of [...tree.keys()].sort(compareValues)) {
    const boards = tree.get(workspace);
    const boardNodes = [];
    let workspaceCount = 0;
    let workspaceHasActive = false;
    for (const board of [...boards.keys()].sort(compareValues)) {
      const rows = boards.get(board);
      const boardCount = rows.reduce((sum, group) => sum + group.count, 0);
      workspaceCount += boardCount;
      const types = el('div', 'browse-types');
      let boardHasActive = false;
      for (const group of [...rows].sort((a, b) => compareValues(a.type, b.type))) {
        const active = rowIsActive(filters, workspace, board, group.type);
        if (active) boardHasActive = true;
        types.appendChild(browseButton(
          'type', workspace, board, group.type, typeLabel(group), group.count, active,
          () => onChange(typeNext(filters, workspace, board, group.type, anyWorkspace)),
        ));
      }
      const boardActive = board !== null && rowIsActive(filters, workspace, board, null);
      if (boardActive || boardHasActive) workspaceHasActive = true;
      boardNodes.push(browseBranch(
        'board', workspace, board, board === null ? '(no board)' : board,
        boardCount, boardActive, openAll || boardActive || boardHasActive,
        () => onChange(boardNext(filters, workspace, board, anyWorkspace)),
        [types], board !== null,
      ));
    }
    if (anyWorkspace) {
      const workspaceActive = rowIsActive(filters, workspace, null, null);
      block.appendChild(browseBranch(
        'workspace', workspace, null,
        workspace === null ? '(no workspace)' : workspace,
        workspaceCount, workspaceActive, openAll || workspaceActive || workspaceHasActive,
        () => onChange(workspaceNext(filters, workspace)),
        boardNodes, workspace !== null,
      ));
    } else {
      for (const node of boardNodes) block.appendChild(node);
    }
  }
  container.appendChild(block);
  return block;
}

// Fill a Browse block that was rendered while the tree request was pending.
// Only this block is replaced, so the list and the other facets are never
// delayed by (or re-rendered for) the tree request.
export function updateBrowse(block, groups, filters, onChange) {
  const parent = block.parentNode;
  if (!parent) return block;
  const fresh = renderBrowse(el('div'), groups, filters, onChange);
  parent.replaceChild(fresh, block);
  return fresh;
}

export function renderSidebar(container, payload, groups, filters, onChange) {
  container.textContent = '';
  container.appendChild(textFilter('q', 'Free text', 'title or tags', filters, onChange));
  const browse = renderBrowse(container, groups, filters, onChange);
  for (const [name, label] of FACETS) {
    container.appendChild(facetBlock(name, label, filters, payload.facets[name], onChange));
  }
  container.appendChild(textFilter('links_to', 'Links to', 'item id or key', filters, onChange));
  container.appendChild(textFilter('linked_from', 'Linked from', 'item id or key', filters, onChange));
  container.appendChild(textFilter('missing_verb', 'Missing link verb', 'e.g. satisfies', filters, onChange));
  const clear = el('button', 'clear-filters');
  clear.type = 'button';
  clear.textContent = 'Clear all filters';
  clear.addEventListener('click', () => onChange({}));
  container.appendChild(clear);
  return browse;
}
