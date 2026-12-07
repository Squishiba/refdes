// The shared candidate machinery for every picker that offers project items
// (in-prog-logs/editor-format-toolbar-design-20261029.md §C, slice 2): the
// link pickers (links.js) and the bar's `[[ID]]` reference picker
// (formatbar.js). One fetch through the same /api/items filter the list pane
// uses (one query language, one snapshot), one page size, one label shape,
// one display-id rule.
//
// The display rule is the surrogate-keys rule (docs/design/keys.md): rows
// carry the bare display id (`id`, falling back to the handle) and pickers
// show/speak that alone -- never the `@key` composite half.

import { api } from './api.js';

// The picker asks the list API for its full page (MAX_LIMIT in
// serve/filters.py) rather than the default 500. When even a full page is
// capped the notice says so, and says the filter searches only the fetched
// rows: the list API has no offset, so nothing a picker does can reach rows
// past the cap, and a notice promising a filter remedy would hide valid
// targets with false hope.
export const PICKER_LIMIT = 5000;

export function displayHalf(target) {
  const at = target.lastIndexOf('@');
  return at > 0 ? target.slice(0, at) : target;
}

export function displayId(row) {
  return String(row.id || row.handle);
}

export function rowLabel(row) {
  return `${displayId(row)} — ${row.title || ''}`;
}

export function matchesFilter(row, want) {
  return rowLabel(row).toLowerCase().includes(want);
}

// One answer to "what does this item link once the draft applies", shared by
// the editor's chips, the rail's summary line and the tab badge, so the
// three can never disagree again. Per verb it returns {kept, added,
// removed}, in the payload's own shapes: the base is
// item.edit.links[verb].targets -- the RAW stored text (bare id, or a
// DISPLAY-ID@key composite), the very list the editor removes from, so a
// pending remove always matches its target exactly (a renamed target's
// stored label differs from its resolved id); a verb with no edit entry has
// nothing that can be pending, so its base is links.outgoing[verb], the
// resolved bare ids. A draft remove is that same raw text; an add is a
// candidate HANDLE (a surrogate key), never shown or routed.
export function effectiveLinks(item, draft) {
  const outgoing = (item.links && item.links.outgoing) || {};
  const specs = (item.edit && item.edit.links) || {};
  const added = (draft && draft.links && draft.links.add) || {};
  const removed = (draft && draft.links && draft.links.remove) || {};
  const verbs = new Set([
    ...Object.keys(specs), ...Object.keys(outgoing), ...Object.keys(added), ...Object.keys(removed),
  ]);
  const out = {};
  for (const verb of verbs) {
    const spec = specs[verb];
    const base = (spec && spec.targets ? spec.targets : outgoing[verb] || []).slice();
    const off = new Set(removed[verb] || []);
    const kept = base.filter((target) => !off.has(target));
    out[verb] = {
      kept,
      added: (added[verb] || []).filter((target) => !kept.includes(target)),
      removed: (removed[verb] || []).slice(),
    };
  }
  return out;
}

// The display id to show/route for one effective target, resolved against
// the candidate rows (handle, then the key after @, then the display id);
// failing that, the display half of a composite target, or of a bare
// display id (display ids contain -<digits>, surrogate keys never do,
// model.py's Item comment). A bare surrogate handle with no row is not
// displayable at all: null, so the caller never shows or routes to the key.
export function linkLabel(target, rows) {
  for (const row of rows || []) {
    if (row.handle && row.handle === target) return displayId(row);
    if (row.key && target.slice(target.lastIndexOf('@') + 1) === row.key) return displayId(row);
    if (displayId(row) === displayHalf(target)) return displayId(row);
  }
  const half = displayHalf(target);
  return target.includes('@') || /-\d/.test(half) ? half : null;
}

// An empty declared list is not an empty candidate list: it is how the
// schema spells "unrestricted" -- model.Project.accepts_type says so in its
// docstring, build.resolve_links skips the type check for it, and the
// editor gate serves it as "any declared type" (the standard verb
// `log.blocked_by: []` is the live case). A picker asks for exactly what
// the server accepts: the declared types when there are any, the whole
// project when the list is empty.
export async function candidatesFor(types) {
  const base = `/api/items?limit=${PICKER_LIMIT}`;
  const queries = types && types.length
    ? types.map((type) => `${base}&type=${encodeURIComponent(type)}`)
    : [base];
  const out = [];
  let total = 0;
  for (const query of queries) {
    const payload = await api(query);
    const found = payload.items || [];
    total += payload.total ?? found.length;
    out.push(...found);
  }
  out.sort((a, b) => displayId(a).localeCompare(displayId(b)));
  return { items: out, total };
}
