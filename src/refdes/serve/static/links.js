// The link editor in the side panel's Links tab (design
// docs/design/editor-compact-layout.md, D9; slice W5). One row per editable
// verb: the verb and its declared target type(s), an add button that opens a
// type-ahead, and the item's links as chips -- pending adds green, pending
// removes struck through, each with an undo. Incoming links are read-only
// `verb  ID  title` rows whose ids are links.
//
// The data flow is the old picker's, unchanged: candidates come from
// candidatesFor (the schema decides the types), adds and removes are draft
// ops in the one draft, the editor sends the candidate's handle (never a
// composite), and a removal names the target as the item writes it -- the
// service owns the DISPLAY-ID@key spelling.
//
// The popup's open state and typed text are kept by item and verb, so a
// revision-triggered re-render rebuilds the editor with the author's search
// still in front of them; update.js restores its focus through the
// `data-edit-key` on the search input.

import { getDraft, draftLinkAdd, draftLinkRemove, draftLinkCancel } from './drafts.js';
import { displayHalf, displayId, candidatesFor, matchesFilter } from './pickers.js';
import { el } from './dom.js';
import { icon } from './icons.js';

const MAX_RESULTS = 8;
const popupState = new Map(); // `${handle}::${verb}` -> { open, query }
// Incoming titles come from one full-page /api/items fetch. It is shared
// across items (the page is the whole project), keyed by the item revision
// the titles were fetched for, so opening several items in one revision
// fetches once. `reveal()` asks for it only when the Links tab is shown.
let titlesCache = null; // Map<displayId, title>
let titlesCacheKey = null;
// A rebuild changes other items' titles too, not just the open item's, so the
// cached page is dropped app-wide when the model rebuilds (app.js fires this).
if (typeof window !== 'undefined' && window.addEventListener) {
  window.addEventListener('refdes:rebuilt', () => {
    titlesCache = null;
    titlesCacheKey = null;
  });
}

// The id shown for a raw target: a kept/removed target is display text
// already, and an added target is the handle we sent -- resolve it back to
// the candidate's display id when the fetched rows hold it.
function labelFor(target, all) {
  const row = all.find(
    (candidate) => candidate.handle === target || displayId(candidate) === displayHalf(target),
  );
  return row ? displayId(row) : displayHalf(target);
}

function incomingRows(item) {
  const wrap = el('div', 'link-incoming');
  const entries = [];
  for (const [verb, targets] of Object.entries((item.links && item.links.incoming) || {})) {
    for (const target of targets || []) entries.push([verb, target]);
  }
  if (!entries.length) {
    wrap.appendChild(el('p', 'muted', 'nothing links here'));
    return wrap;
  }
  const titleNodes = [];
  for (const [verb, target] of entries) {
    const row = el('div', 'link-incoming-row');
    row.appendChild(el('span', 'link-incoming-verb', verb));
    const id = displayHalf(target);
    const link = el('a', 'link-incoming-id', id);
    link.href = `#/items/${encodeURIComponent(id)}`;
    link.setAttribute('title', `open ${id}`);
    row.appendChild(link);
    const title = el('span', 'link-incoming-title', '');
    row.appendChild(title);
    titleNodes.push([id, title]);
    wrap.appendChild(row);
  }
  // The item view carries incoming ids, not titles. The same list API that
  // feeds the pickers gives the titles in one more full page; a row past the
  // page keeps its id alone rather than inventing a title. The fetch is lazy
  // (reveal() runs only when the Links tab is shown) and its page is cached
  // per revision, so navigating between items in one revision fetches once.
  function paintTitles(titles) {
    for (const [id, node] of titleNodes) node.textContent = titles.get(id) || '';
  }
  function reveal() {
    const key = item.revision;
    if (titlesCache && titlesCacheKey === key) {
      paintTitles(titlesCache);
      return;
    }
    candidatesFor([])
      .then((found) => {
        titlesCache = new Map((found.items || []).map((row) => [displayId(row), row.title || '']));
        titlesCacheKey = key;
        paintTitles(titlesCache);
      })
      .catch(() => {});
  }
  wrap.revealIncoming = reveal;
  return wrap;
}

function verbRow(item, handle, verb, spec, closers, onChange, onDraftChange) {
  const row = el('div', 'link-verb-row');
  const head = el('div', 'link-verb-head');
  head.appendChild(el('span', 'link-verb-name', verb));
  const types = spec.target_types || [];
  head.appendChild(el('span', 'link-verb-type', `→ ${types.length ? types.join(', ') : 'any type'}`));
  row.appendChild(head);

  if (!spec.editable) {
    row.appendChild(el('p', 'muted', spec.reason || 'not editable'));
    return row;
  }

  const draft = getDraft(handle);
  const serverTargets = spec.targets || [];
  const chips = el('div', 'link-chips');
  row.appendChild(chips);

  // What the item will link after the draft applies: the targets on the
  // server minus pending removes plus pending adds.
  function effective() {
    const removed = new Set(draft.links.remove[verb] || []);
    const kept = serverTargets.filter((target) => !removed.has(target));
    const added = draft.links.add[verb] || [];
    return { kept, added, removed: [...removed] };
  }

  function isLinked(candidate) {
    const { kept, added } = effective();
    const id = displayId(candidate);
    return kept.concat(added).some(
      (target) => displayHalf(target) === id
        || (candidate.key && target.slice(target.lastIndexOf('@') + 1) === candidate.key),
    );
  }

  // The stored target text of a candidate the item already links, when there
  // is one: adding such a row back can only cancel a pending remove, never
  // mint an add of a link that already exists.
  function serverTargetFor(candidate) {
    const id = displayId(candidate);
    return serverTargets.find(
      (target) => displayHalf(target) === id
        || (candidate.key && target.slice(target.lastIndexOf('@') + 1) === candidate.key),
    );
  }

  // The picker never offers the item being edited: self-links make no sense
  // to pick from a list and the build cycle checks refuse the directed
  // self-cycles of the standard at save time.
  function isSelf(candidate) {
    if (candidate.handle && candidate.handle === handle) return true;
    if (candidate.key && item.key && candidate.key === item.key) return true;
    return Boolean(item.id && candidate.id === item.id);
  }

  let all = [];
  let total = 0;
  let failure = null;
  let pickable = [];
  let active = -1;

  function changed() {
    if (onDraftChange) onDraftChange();
    onChange();
  }

  function renderChips() {
    chips.textContent = '';
    const { kept, added, removed } = effective();
    if (!kept.length && !added.length && !removed.length) {
      chips.appendChild(el('span', 'muted', 'no links'));
    }
    for (const target of kept) {
      const chip = el('span', 'link-chip');
      chip.appendChild(el('span', 'link-chip-id', labelFor(target, all)));
      const off = el('button', 'link-remove', '×');
      off.type = 'button';
      off.setAttribute('title', 'remove');
      off.addEventListener('click', () => {
        draftLinkRemove(handle, verb, target);
        changed();
        renderChips();
      });
      chip.appendChild(off);
      chips.appendChild(chip);
    }
    for (const target of added) {
      const chip = el('span', 'link-chip pending add');
      chip.appendChild(el('span', 'link-chip-id', `+ ${labelFor(target, all)}`));
      const undo = el('button', 'link-undo', '↶');
      undo.type = 'button';
      undo.setAttribute('title', 'undo');
      undo.addEventListener('click', () => {
        draftLinkCancel(handle, verb, target);
        changed();
        renderChips();
      });
      chip.appendChild(undo);
      chips.appendChild(chip);
    }
    for (const target of removed) {
      const chip = el('span', 'link-chip pending remove');
      chip.appendChild(el('span', 'link-chip-id', labelFor(target, all)));
      const undo = el('button', 'link-undo', '↶');
      undo.type = 'button';
      undo.setAttribute('title', 'undo');
      undo.addEventListener('click', () => {
        draftLinkCancel(handle, verb, target);
        changed();
        renderChips();
      });
      chip.appendChild(undo);
      chips.appendChild(chip);
    }
  }

  // -- the add popup: a type-ahead over the fetched candidates.
  const wrap = el('span', 'link-add-wrap');
  const add = el('button', 'link-add-btn');
  add.type = 'button';
  add.setAttribute('title', `Add a ${verb} link`);
  const addIcon = icon('add');
  if (addIcon) add.appendChild(addIcon);
  add.appendChild(el('span', 'btn-text', 'add'));
  wrap.appendChild(add);

  const popup = el('div', 'link-popup');
  popup.hidden = true;
  const input = el('input', 'link-search');
  input.type = 'text';
  input.placeholder = 'type an id or title…';
  input.setAttribute('data-edit-key', `link-search:${verb}`);
  const list = el('div', 'link-results');
  popup.appendChild(input);
  popup.appendChild(list);
  wrap.appendChild(popup);
  head.appendChild(wrap);

  const stateKey = `${handle}::${verb}`;
  const saved = popupState.get(stateKey) || { open: false, query: '' };
  popupState.set(stateKey, saved);
  input.value = saved.query;

  function close() {
    saved.open = false;
    popup.hidden = true;
  }
  closers.push(close);

  function paintActive() {
    let at = 0;
    for (const option of list.querySelectorAll('.link-option')) {
      const tokens = (option.className || '').split(/\s+/).filter((t) => t && t !== 'active');
      if (tokens.includes('dim')) {
        option.className = tokens.join(' ');
        continue;
      }
      if (at === active) {
        tokens.push('active');
        if (option.scrollIntoView) option.scrollIntoView({ block: 'nearest' });
      }
      option.className = tokens.join(' ');
      at += 1;
    }
  }

  function fill() {
    list.textContent = '';
    pickable = [];
    active = -1;
    const want = saved.query.trim().toLowerCase();
    if (!want) return;
    if (failure) {
      list.appendChild(el('p', 'banner bad', `candidates failed: ${failure}`));
      return;
    }
    const pool = all.filter((candidate) => !isSelf(candidate) && matchesFilter(candidate, want));
    pool.sort((a, b) => (b.board === item.board) - (a.board === item.board));
    const shown = pool.slice(0, MAX_RESULTS);
    for (const candidate of shown) {
      const linked = isLinked(candidate);
      const option = el('div', `link-option${linked ? ' dim' : ''}`);
      const main = el('div', 'link-opt-main');
      main.appendChild(el('div', 'link-opt-id', displayId(candidate)));
      main.appendChild(el('div', 'link-opt-title', candidate.title || ''));
      option.appendChild(main);
      option.appendChild(el('span', 'link-opt-board', linked ? 'linked' : candidate.board || ''));
      if (!linked) {
        pickable.push(candidate);
        option.addEventListener('click', () => choose(candidate));
      }
      list.appendChild(option);
    }
    if (!shown.length) list.appendChild(el('p', 'muted', `no ${verb} targets match`));
    // Count what is pickable, not what was fetched: the self row is in the
    // fetched page and the server total, and is offered by neither.
    const selfRows = all.filter(isSelf).length;
    const offered = all.length - selfRows;
    const pickableTotal = total - selfRows;
    if (offered < pickableTotal) {
      list.appendChild(el('p', 'muted',
        `showing the first ${offered} of ${pickableTotal} targets -- the filter searches only these`));
    }
    paintActive();
  }

  function choose(row) {
    const server = serverTargetFor(row);
    // The add button is offered for a server link precisely when it is
    // pending-removed, so for a server row "pick" cancels that removal.
    if (server) draftLinkCancel(handle, verb, server);
    else draftLinkAdd(handle, verb, row.handle || row.id);
    if (onDraftChange) onDraftChange();
    saved.open = false;
    saved.query = '';
    input.value = '';
    popup.hidden = true;
    renderChips();
    onChange();
    add.focus();
  }

  add.addEventListener('click', () => {
    const wasOpen = saved.open;
    for (const closeOther of closers) closeOther();
    if (wasOpen) return;
    saved.open = true;
    saved.query = '';
    input.value = '';
    popup.hidden = false;
    fill();
    input.focus();
  });
  popup.addEventListener('click', (event) => {
    if (event && event.stopPropagation) event.stopPropagation();
  });
  input.addEventListener('input', () => {
    saved.query = input.value;
    fill();
  });
  input.addEventListener('keydown', (event) => {
    const key = event && event.key;
    if (key === 'Escape') {
      if (event.preventDefault) event.preventDefault();
      close();
      add.focus();
      return;
    }
    if (!pickable.length) return;
    if (key === 'ArrowDown') {
      if (event.preventDefault) event.preventDefault();
      active = (active + 1) % pickable.length;
      paintActive();
    } else if (key === 'ArrowUp') {
      if (event.preventDefault) event.preventDefault();
      active = (active - 1 + pickable.length) % pickable.length;
      paintActive();
    } else if (key === 'Enter') {
      if (event.preventDefault) event.preventDefault();
      const candidate = pickable[active < 0 ? 0 : active];
      if (candidate) choose(candidate);
    }
  });

  candidatesFor(spec.target_types)
    .then((found) => {
      all = found.items || [];
      total = found.total ?? all.length;
      renderChips(); // the added chips resolve a handle back to its id
      if (saved.open) fill();
    })
    .catch((err) => {
      failure = err.message;
      if (saved.open) fill();
    });

  renderChips();
  if (saved.open) {
    popup.hidden = false;
    fill();
  }
  return row;
}

export function createLinksSection(item, handle, onChange, onDraftChange) {
  // Popup state survives a revision re-render of the SAME item (the author's
  // search stays in front of them) and nothing more: opening a different item
  // drops every other item's open popup/query, so navigating away and back
  // starts the add popups closed and empty.
  const prefix = `${handle}::`;
  for (const key of popupState.keys()) {
    if (!key.startsWith(prefix)) popupState.delete(key);
  }
  const verbs = Object.entries((item.edit && item.edit.links) || {});
  const section = el('div', 'links-edit');
  section.appendChild(el('h3', null, 'Links'));
  const closers = [];
  if (verbs.length) {
    section.appendChild(el('h4', 'link-group-head', 'Outgoing'));
    for (const [verb, spec] of verbs) {
      section.appendChild(verbRow(item, handle, verb, spec, closers, onChange, onDraftChange));
    }
  }
  section.appendChild(el('h4', 'link-group-head', 'Incoming'));
  const incoming = incomingRows(item);
  section.appendChild(incoming);
  // sidepanel.js calls this when the Links pane is shown, so the incoming
  // titles fetch never runs for an item whose Links tab is never opened.
  section.revealLinks = () => {
    if (incoming.revealIncoming) incoming.revealIncoming();
  };
  return section;
}
