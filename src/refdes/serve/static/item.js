// The item view: fields, body, links both directions, coverage, checks, and
// diagnostics — everything rendered from what /api/item/<ref> returns. The
// client interprets nothing: no field is hidden or reordered by a guess about
// the schema, and editability comes from the server's `edit` block, not from a
// name the script recognises. Editable scalars get a control, the body gets a
// textarea, and everything read-only says why (editor.js owns the draft).
// Alongside, the real rendered preview page in an iframe.

import { api } from './api.js';
import { createEditor } from './editor.js';
import { createLogicalFileView } from './logical-file.js';
import { getDraft } from './drafts.js';
import { isOverrideOpen, keepOverrideOpen } from './overrides.js';
import { homeNavisToggle } from './navis-panel.js';
import { captureFocus, collectControls, restoreFocus, captureScroll, restoreScroll } from './update.js';
import { createSidePanel, homeSidePanel, isRailed, RAIL_EVENT, EDIT_LINKS_EVENT } from './sidepanel.js';
import { candidatesFor, effectiveLinks, linkLabel } from './pickers.js';
import { el } from './dom.js';

const STAGES = ['open', 'addressed', 'claimed', 'satisfied', 'verified'];


function section(title) {
  const s = el('section', 'detail-block');
  s.appendChild(el('h2', null, title));
  return s;
}

// The fields area (design D6): fields set on the item keep their controls in
// a two-column grid; fields whose value is only inherited are folded into one
// text line with an "override" that turns them back into controls. Inherited
// read-only fields (a list, for example) keep the read-only treatment in the
// grid instead. `inherited_fields` is the server's own provenance flag -- the
// same one the old "inherited" badge read -- so nothing here guesses.
function fieldArea(item, handle, editor, controls) {
  const editInfo = (item.edit && item.edit.fields) || {};
  const inherited = new Set(item.inherited_fields || []);
  // An inherited field stays an input when the author has typed into it (the
  // draft records that) or has opened it with "override" (overrides.js keeps
  // that across re-renders, before any value is entered).
  const overridden = new Set(Object.keys(getDraft(handle).fields));

  function cell(name, value) {
    const info = editInfo[name];
    const box = el('div', 'field-cell');
    box.appendChild(el('label', 'field-name', name));
    const body = el('div', 'field-value');
    // A control from the previous render is updated in place (editor.js), not
    // rebuilt: that is what keeps focus and the caret alive across a rebuild.
    const control = editor.fieldControl(name, value, controls && controls.get(`field:${name}`));
    if (control) {
      body.appendChild(control);
    } else {
      body.appendChild(el('span', 'field-readonly',
        Array.isArray(value) ? value.join(', ') : String(value ?? '')));
      body.appendChild(el('span', 'badge readonly',
        info && !info.editable ? info.reason : 'read only'));
    }
    box.appendChild(body);
    return box;
  }

  function inheritedLine(names) {
    const line = el('div', 'inherited-line');
    line.appendChild(el('span', 'inherited-label', 'Inherited: '));
    names.forEach(([name, value], at) => {
      if (at) line.appendChild(el('span', 'inherited-sep', ' · '));
      line.appendChild(el('span', 'inherited-name', `${name} `));
      line.appendChild(el('b', 'inherited-value',
        Array.isArray(value) ? value.join(', ') : String(value ?? '')));
    });
    line.appendChild(el('span', 'inherited-dash', ' — '));
    const override = el('button', 'field-override', 'override');
    override.type = 'button';
    override.setAttribute('title', 'Set these fields on the item instead of inheriting them');
    override.addEventListener('click', () => {
      for (const [name] of names) {
        overridden.add(name);
        keepOverrideOpen(handle, name);
      }
      render();
      focusField(names[0][0]);
    });
    line.appendChild(override);
    return line;
  }

  function focusField(name) {
    const key = `field:${name}`;
    for (const node of wrap.querySelectorAll('[data-edit-key]')) {
      if (node.getAttribute('data-edit-key') === key) {
        node.focus();
        return;
      }
    }
  }

  function render() {
    wrap.textContent = '';
    const grid = el('div', 'field-grid');
    const fold = [];
    for (const [name, value] of Object.entries(item.fields || {})) {
      const info = editInfo[name];
      const editable = Boolean(info && info.editable);
      if (inherited.has(name) && editable && !overridden.has(name) && !isOverrideOpen(handle, name)) {
        fold.push([name, value]);
      } else {
        grid.appendChild(cell(name, value));
      }
    }
    wrap.appendChild(grid);
    if (fold.length) wrap.appendChild(inheritedLine(fold));
  }

  const wrap = el('div', 'fields');
  render();
  return wrap;
}

function linkList(links) {
  const wrap = el('div', 'links');
  const verbs = Object.entries(links || {});
  if (!verbs.length) return Object.assign(wrap, { textContent: 'none' });
  for (const [verb, targets] of verbs) {
    const line = el('div', 'link-line');
    line.appendChild(el('span', 'link-verb', verb));
    line.appendChild(el('span', null, targets.join(', ')));
    wrap.appendChild(line);
  }
  return wrap;
}

// D8: while the side panel is a rail, ONE line under the header's metadata
// summarises the outgoing links: verbs with targets list their ids (each
// opens that item through the same #/items/<id> route the list rows use);
// verbs the item may use (its editable verbs) with nothing on them group as
// `a, b: none`; "edit links" opens the panel on Links. The line is one row:
// the stylesheet clips the verb groups with an ellipsis and keeps "edit
// links" in place, so a long list never reflows the header. It counts and
// labels links with the badge's and the chips' one arithmetic
// (effectiveLinks/linkLabel), and never shows a key: an unresolved add
// reads `…` until its rows land.
function linkSummary(container, item, handle) {
  const line = el('div', 'link-summary');
  const editable = Boolean(item.edit && item.edit.editable);
  const may = Object.keys((item.edit && item.edit.links) || {});
  // Candidate rows, fetched only when a composite kept target or a pending
  // add needs resolving. The generation guard: a fetch that lands after the
  // pane re-rendered or switched must not paint into the new pane.
  let rows = [];
  let rowsFetched = false;
  let generation = 0;
  function paint() {
    const gen = ++generation;
    line.textContent = '';
    const groups = el('div', 'link-sum-groups');
    const draft = handle ? getDraft(handle) : null;
    const perVerb = effectiveLinks(item, draft);
    const outgoing = (item.links && item.links.outgoing) || {};
    const empty = [];
    const shown = [];
    let needsRows = false;
    for (const verb of Object.keys(perVerb)) {
      const { kept, added } = perVerb[verb];
      const targets = [...kept.map((t) => ({ t })), ...added.map((t) => ({ t, add: true }))];
      if (!targets.length) {
        // a verb the item may edit, or one the (read-only) item reports with
        // nothing on it, reads as `verb: none`
        if (may.includes(verb) || Object.prototype.hasOwnProperty.call(outgoing, verb)) {
          empty.push(verb);
        }
        continue;
      }
      needsRows = needsRows || added.length > 0 || kept.some((target) => target.includes('@'));
      const group = el('span', 'link-sum-group');
      group.appendChild(el('span', 'link-sum-verb', `${verb} `));
      targets.forEach((entry, at) => {
        if (at) group.appendChild(el('span', 'link-sum-sep', ', '));
        const id = linkLabel(entry.t, rows);
        if (id === null) {
          // an add the rows have not resolved yet: a plain placeholder, and
          // under no circumstance the key it is waiting to shed
          group.appendChild(el('span', 'link-sum-pending', '…'));
          return;
        }
        const link = el('a', 'link-sum-id', id);
        link.href = `#/items/${encodeURIComponent(id)}`;
        link.title = `open ${id}`;
        group.appendChild(link);
      });
      shown.push(group);
    }
    if (empty.length) shown.push(el('span', 'link-sum-none', `${empty.join(', ')}: none`));
    shown.forEach((piece, at) => {
      if (at) groups.appendChild(el('span', 'link-sum-sep', ' · '));
      groups.appendChild(piece);
    });
    line.appendChild(groups);
    if (shown.length) line.appendChild(el('span', 'link-sum-sep', ' · '));
    const edit = el('button', 'link-sum-edit', editable && may.length ? 'edit links' : 'show links');
    edit.type = 'button';
    edit.setAttribute('title', 'Open the side panel on the Links tab');
    edit.addEventListener('click', (event) => {
      if (event && event.preventDefault) event.preventDefault();
      container.dispatchEvent(new CustomEvent(EDIT_LINKS_EVENT, { detail: {} }));
    });
    line.appendChild(edit);
    line.title = line.textContent;
    if (needsRows && !rowsFetched) {
      rowsFetched = true;
      candidatesFor([]).then((found) => {
        if (gen !== generation) {
          // the pane moved on (a newer paint is live); painting these rows
          // into it is forbidden -- refetch for the paint that IS live
          rowsFetched = false;
          paint();
          return;
        }
        rows = found.items || [];
        paint();
      }).catch(() => { rowsFetched = false; });
    }
  }
  paint();
  line.paint = paint;
  return line;
}

function coverageBlock(coverage) {
  const block = section('Coverage');
  if (!coverage) {
    block.appendChild(el('p', 'muted', 'This item is not coverable.'));
    return block;
  }
  const strip = el('div', 'stage-strip');
  STAGES.forEach((stage) => {
    const chip = el('span', `stage-chip stage-${stage}` + (coverage.stage === stage ? ' active' : ''), stage);
    strip.appendChild(chip);
  });
  block.appendChild(strip);
  for (const key of ['addressed_by', 'claimed_by', 'satisfied_by', 'verified_by']) {
    if (coverage[key] && coverage[key].length) {
      const line = el('div', 'coverage-line');
      line.appendChild(el('span', 'link-verb', key));
      line.appendChild(el('span', null, coverage[key].join(', ')));
      block.appendChild(line);
    }
  }
  return block;
}

function diagnosticsBlock(diagnostics) {
  const block = section('Diagnostics');
  if (!diagnostics.length) {
    block.appendChild(el('p', 'muted', 'No diagnostics attributed to this item.'));
    return block;
  }
  const list = el('ul', 'diagnostics');
  for (const d of diagnostics) {
    const li = el('li', `diag diag-${d.level}`);
    li.textContent = `${d.level.toUpperCase()} ${d.message}${d.file ? ` (${d.file}${d.line ? ':' + d.line : ''})` : ''}`;
    list.appendChild(li);
  }
  block.appendChild(list);
  return block;
}

function checksBlock(checks) {
  const block = section('Checks');
  if (!checks.length) {
    block.appendChild(el('p', 'muted', 'This item declares no checks.'));
    return block;
  }
  const list = el('ul', 'checks');
  for (const c of checks) {
    const verdict = c.ok === true ? 'pass' : c.ok === false ? 'fail' : 'unknown';
    const li = el('li', `check check-${verdict}`);
    li.textContent = `${c.value_name} vs ${c.against}: ${verdict}${c.actual ? ` (actual ${c.actual})` : ''}${c.detail ? ` — ${c.detail}` : ''}`;
    list.appendChild(li);
  }
  block.appendChild(list);
  return block;
}

// Live inline-calc teardown (§3.8): every path that clears a pane holding
// the item view destroys the mounted panel's controller FIRST (one helper,
// every clear): a pending 400 ms timer, an in-flight request and the
// textarea listeners die with the view that owned them -- on a switch to a
// different item and on a failed fetch exactly as on the normal swap, and
// on the shell's own clears (app.js: the create form, the empty-selection
// pane) exactly as here.
export function destroyLiveCalc(container) {
  for (const node of container.querySelectorAll('.live-calc')) {
    if (node._refdesLiveCalc) node._refdesLiveCalc.destroy();
  }
  // D11's styled-source layer owns textarea listeners and observers too: tear
  // it down with the view (a re-render re-mounts it on the carried textarea).
  for (const node of container.querySelectorAll('.hl-layer')) {
    if (node._refdesHighlight) node._refdesHighlight.detach();
  }
}

export async function renderItem(container, handle) {
  // A revision-triggered re-render of the item already on screen keeps the
  // old view up while the fresh one is fetched (keystrokes during the fetch
  // still land in the draft), then rebuilds with the old controls carried
  // over: focus and the caret are captured just before the swap and restored
  // into the same logical field afterwards (update.js). A first render, or a
  // different item, still shows the loading line.
  if (container.dataset.renderedHandle !== handle || !container.firstChild) {
    destroyLiveCalc(container);
    homeNavisToggle(); // safety: the toggle lives on the mount root, not in the pane
    container.textContent = '';
    container.appendChild(el('p', 'muted', 'Loading item…'));
  }
  let item;
  try {
    item = await api(`/api/item/${encodeURIComponent(handle)}`);
  } catch (err) {
    destroyLiveCalc(container);
    homeNavisToggle(); // the pane becomes a banner: Navis stays on the mount root
    homeSidePanel(container); // and no side panel to reserve space for
    container.textContent = '';
    container.dataset.renderedHandle = '';
    container.appendChild(el('p', 'banner bad', `Could not load the item: ${err.message}`));
    return;
  }
  const focus = captureFocus(container);
  const controls = collectControls(container);
  const scroll = captureScroll(container);
  destroyLiveCalc(container);
  homeNavisToggle(); // the rebuild clears the pane: the toggle is not in it
  container.textContent = '';

  // D5's compact header: the title, then ONE metadata line carrying
  // everything the old header said -- type, board, workspace, import/seal
  // state, source file:line -- plus the stage and check the list rows already
  // show. The Navis toggle is NOT re-parented in here: it stays mounted on
  // the body (style.css floats it fixed over the pane) so it follows you
  // when you scroll; itemheader.css reserves header clearance for it.
  const head = el('section', 'detail-block item-header');
  const headRow = el('div', 'item-header-row');
  headRow.appendChild(el('h2', 'item-heading', `${item.id || item.handle} — ${item.title}`));
  head.appendChild(headRow);

  const meta = el('div', 'item-meta item-meta-line');
  const chip = (text, kind) => {
    if (text) meta.appendChild(Object.assign(el('span', `item-chip ${kind || ''}`.trim()), { textContent: text }));
  };
  let wroteText = false;
  const metaText = (text, kind) => {
    if (!text) return;
    if (wroteText) meta.appendChild(el('span', 'item-meta-sep', '·'));
    const node = Object.assign(el('span', `item-meta-text ${kind || ''}`.trim()), { textContent: text });
    meta.appendChild(node);
    wroteText = true;
  };
  chip(item.type, 'type');
  chip(item.board, 'board');
  chip(item.workspace, 'workspace');
  if (item.external) chip(`imported${item.origin ? ` from ${item.origin}` : ''}`, 'muted-chip');
  if (item.sealed) chip('sealed — read only', 'bad');
  else if (item.append_only) chip('append-only, not yet sealed', 'warn');
  if (item.coverage && item.coverage.stage) metaText(`stage: ${item.coverage.stage}`, `stage-${item.coverage.stage}`);
  const check = item.check || 'none';
  metaText(`check: ${check}`, check === 'fail' ? 'bad' : check === 'pass' ? 'ok' : check === 'unknown' ? 'warn' : '');
  metaText(`${item.source_file}:${item.source_line}`, 'item-source muted');
  head.appendChild(meta);
  const summary = linkSummary(container, item, handle);
  summary.hidden = !isRailed(container);
  head.appendChild(summary);
  // one listener per pane answers the panel's rail events for the CURRENT
  // summary node (a re-render replaces the node, not the listener)
  container._refdesLinkSummary = summary;
  if (!container._refdesRailBound) {
    container._refdesRailBound = true;
    container.addEventListener(RAIL_EVENT, (event) => {
      const line = container._refdesLinkSummary;
      const collapsed = Boolean(event && event.detail && event.detail.collapsed);
      if (!line) return;
      // a draft change repaints too: the rail's line must tell the same story
      // as the badge it sits next to -- but only while it is visible, an
      // expanded panel hides the line the moment a paint puts anything in it
      if (collapsed && line.paint) line.paint();
      line.hidden = !collapsed;
    });
  }
  if (item.sealed && item.append_only && item.id) {
    // "Amend this sealed log": the correction is a NEW entry carrying an
    // amends: composite; the sealed entry's bytes are never touched.
    const amend = el('a', 'btn amend-log', 'Amend this sealed log');
    amend.href = `#/new?type=${encodeURIComponent(item.type)}&amends=${encodeURIComponent(item.id)}`;
    head.appendChild(amend);
  }
  container.appendChild(head);

  const rerender = () => renderItem(container, handle);
  const editor = createEditor(item, handle, rerender, rerender);

  container.appendChild(fieldArea(item, handle, editor, controls));

  const body = section('Body');
  const bodyArea = editor.bodyControl(item.body, controls.get('body'));
  if (bodyArea) {
    // The formatting bar and font control sit above the textarea they affect
    // (formatbar.js §B, fontsetting.js §D), and precede it in DOM order.
    if (bodyArea._refdesFormatBar) body.appendChild(bodyArea._refdesFormatBar);
    if (editor.fontBar) body.appendChild(editor.fontBar);
    // D10: wrap the textarea in a box with a strip, divider and results column.
    const liveCalc = editor.liveCalcPanel ? editor.liveCalcPanel._refdesLiveCalc : null;
    if (editor.liveCalcPanel && liveCalc && liveCalc.bindLayout) {
      const box = el('div', 'body-box');
      const boxHead = el('div', 'body-box-head');
      boxHead.appendChild(el('span', 'body-box-tab', 'markdown'));
      boxHead.appendChild(liveCalc.head);
      box.appendChild(boxHead);
      const cols = el('div', 'body-box-cols');
      const source = el('div', 'body-box-source');
      // editor.js mounts D11's highlight layer around the textarea; append
      // that wrapper (the textarea itself when no layer was built).
      source.appendChild(bodyArea._refdesLayer || bodyArea);
      cols.appendChild(source);
      cols.appendChild(liveCalc.divider);
      const column = el('div', 'body-box-calc');
      column.appendChild(liveCalc.empty);
      column.appendChild(editor.liveCalcPanel);
      cols.appendChild(column);
      box.appendChild(cols);
      if (liveCalc.grip) box.appendChild(liveCalc.grip);
      body.appendChild(box);
      if (liveCalc.notes) body.appendChild(liveCalc.notes);
      liveCalc.bindLayout({ box, source, column, area: bodyArea });
    } else {
      body.appendChild(bodyArea._refdesLayer || bodyArea);
    }
    // The image picker inserts into that textarea, so it belongs beside it
    // rather than in the Edit block below (editor.js builds it; the draft it
    // writes is the same one a field edit uses).
    if (editor.imagePicker) body.appendChild(editor.imagePicker);
    if (editor.sourcePicker) body.appendChild(editor.sourcePicker);
  } else {
    body.appendChild(el('pre', 'body-text', item.body || '(empty)'));
    const info = item.edit && item.edit.body;
    if (info && !info.editable) body.appendChild(el('p', 'badge readonly', info.reason));
    if (editor.sourcePicker) body.appendChild(editor.sourcePicker);
  }
  container.appendChild(body);
  // A split file's one textarea over the whole logical file (file-splitting
  // §7.3): only present when the server sent `edit.split`.
  const logical = createLogicalFileView(item, handle, rerender);
  if (logical) container.appendChild(logical.node);
  container.appendChild(editor.node);

  // D8/D9: everything that used to sit below the body moves into the side
  // panel's tabs. An editable item's Links tab is the W5 editor (outgoing
  // rows and incoming links); a read-only item keeps the plain outgoing and
  // incoming lists, since it has no editable verbs. The link lists, coverage,
  // checks and diagnostics are the same blocks. The preview iframe is built
  // lazily by the factory when its tab is first shown, so a hidden panel never
  // loads the preview page. The live calc column stays beside the textarea (W6).
  const links = section('Links');
  links.appendChild(el('h3', null, 'Outgoing'));
  links.appendChild(linkList(item.links.outgoing));
  links.appendChild(el('h3', null, 'Incoming'));
  links.appendChild(linkList(item.links.incoming));

  // W1 of the thread workbench: the item's own preview page, opened beside the
  // editor (a new tab, the same convention as the shell's "Rendered site" nav
  // link). It reloads itself on rebuild (preview.js).
  const open = el('a', 'btn open-preview', 'Open preview');
  open.href = `/preview/${encodeURIComponent(item.page)}`;
  open.target = '_blank';
  open.rel = 'noopener';
  const panel = createSidePanel(container, item, {
    handle,
    links: editor.linksSection ? [editor.linksSection] : [links],
    checks: [checksBlock(item.checks), diagnosticsBlock(item.diagnostics)],
    coverage: [coverageBlock(item.coverage)],
    openPreview: open,
    makePreview: () => {
      const frame = el('iframe', 'preview-frame');
      frame.src = `/preview/${encodeURIComponent(item.page)}`;
      frame.setAttribute('title', 'Rendered preview of this item');
      return frame;
    },
  });
  container.appendChild(panel);

  // D7: the one Save bar is the item pane's last child so the stylesheet can
  // stick it to the bottom of the scrolling pane while it is visible. It is
  // built inside editor.node (which is where the editor-only harnesses reach
  // it); appending it here moves the same node, keeping the one draft and the
  // one conflict screen. A read-only form has no bar (saveBar is null).
  if (editor.saveBar) container.appendChild(editor.saveBar);

  container.dataset.renderedHandle = handle;
  restoreScroll(container, scroll);
  restoreFocus(container, focus);
}
