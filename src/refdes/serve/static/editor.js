// The edit form: docs/design/browser-editor.md, "Editing fields", "Editing and
// previewing bodies", and the concurrency decision "draft, refuse, diff -- never
// merge". Controls come from what the server says is editable (`item.edit`), so
// nothing here re-implements the schema: an enum's choices, a field's required
// flag, and every read-only reason arrive from Python. A draft lives in the
// browser (drafts.js) and is sent as one save per dirty part, each carrying the
// file revision the form opened on. A conflict offers keep-mine, keep-theirs,
// or copy-by-hand -- and never a merge.

import { api } from './api.js';
import {
  getDraft, setDraftField, setDraftBody, addDraftPin, dropAppliedOp, clearDraft, isDirty,
  stampRevision,
} from './drafts.js';
import { createLinksSection } from './links.js';
import { createImagePicker } from './images.js';
import { createSourcePicker } from './sourcepicker.js';
import { createLiveCalc } from './live-calc.js';
import { createFormatBar, applyEdit, blockInsertPlan } from './formatbar.js';
import { createFontSetting } from './fontsetting.js';
import { mountHighlight } from './highlight.js';
import { fieldControlNode, applyControl } from './controls.js';
import { el } from './dom.js';
import { icon } from './icons.js';
import { clearOpenOverrides } from './overrides.js';

function coerce(spec, raw) {
  if (!spec) return raw;
  if (spec.value_type === 'number') {
    const n = Number(raw);
    return Number.isNaN(n) ? raw : n;
  }
  if (spec.value_type === 'boolean') return raw === 'true';
  return raw;
}

export function createEditor(item, handle, onSaved, onDiscarded) {
  const edit = item.edit || { editable: false, fields: {}, body: {} };
  const draft = getDraft(handle);
  // A dirty draft's stamped revision (drafts.js stampRevision) rides ahead:
  // a rebuild re-render keeps the form on the revision it OPENED on, so an
  // external writer meets a 409, not a last-write-wins save. A clean form
  // has no stamp and adopts the newest file revision.
  let revision = draft.revision || edit.file_revision || item.revision;
  // A split file (file-splitting §4): every save carries the revision of
  // EVERY chunk, threaded forward from each response's `chunk_revisions`.
  // null for an ordinary file, whose requests stay byte-identical.
  let chunkRevisions = null;
  if (edit.split) {
    chunkRevisions = {};
    for (const chunk of edit.split.chunks || []) chunkRevisions[chunk.path] = chunk.revision;
  }
  const specs = {};

  // One Save bar (design D7): the item view mounts it as the item pane's last
  // child so it can stick to the bottom while anything is unsaved. It is built
  // here so the form keeps one draft, one revision and one conflict screen;
  // item.js re-parents this node (a real appendChild moves it out of `block`),
  // which is why the editor-only harnesses still find it under `node`.
  const block = el('section', 'detail-block edit-block');

  if (!edit.editable) {
    // Nothing to save: say why instead of offering a button that cannot work.
    // The server refuses independently; this only stops the false affordance.
    block.appendChild(el('p', 'muted', edit.reason || 'This item is read only.'));
    return {
      node: block, saveBar: null, fieldControl: () => null, bodyControl: () => null,
      imagePicker: null, sourcePicker: createSourcePicker(item, handle, null),
      liveCalcPanel: null, fontBar: null, linksSection: null,
    };
  }

  // The live inline-calc layer (live-calc.js, design §3.1-§3.8), built only
  // for an editable form: it reads the form's own revision through the
  // accessor below (§3.6 guard 2 -- never app.js's unassigned openRevision,
  // which is never assigned), stays quiet while a save round-trip is in
  // flight (§3.1), and sends the draft field bag with every request -- a
  // field edit schedules one too (fieldsChanged, §3.2/§6.4).
  let saving = false;
  const liveCalc = createLiveCalc(handle, {
    getRevision: () => revision,
    // Guard 3's recovery signal (round 7) is for baselines that came from
    // the VIEW (the ff1 boot race). A baseline from a persisted
    // draft.revision (dropAppliedOp after a partial save + 409: the form
    // INTENTIONALLY trails the model while the conflict is resolved) must
    // not fire it -- the re-render keeps the same draft-backed baseline,
    // destroys the conflict box and re-fires the drop forever. The draft
    // object is live (drafts.js hands out the shared object), so this
    // tracks dropAppliedOp/clearDraft as they happen.
    revisionFromDraft: () => !!draft.revision,
    isSaving: () => saving,
    getFields: () => draft.fields,
  });
  const fontSetting = createFontSetting();

  // The image and source pickers (built below the textarea by item.js). The
  // bar's Image/Source buttons focus these very panels -- a second image UI
  // is a non-goal (design §C) -- so they are built before the bar and shared.
  const imagePicker = createImagePicker(item, handle, insertIntoBody);
  const sourcePicker = createSourcePicker(item, handle, edit.body && edit.body.editable ? acceptSource : null);

  // The formatting bar shares the same textarea, draft and save window as
  // typing and the live-calc panel. It is mounted by item.js immediately
  // above the textarea, via the node stashed on the control in bodyControl.
  const formatBar = createFormatBar({
    isSaving: () => saving,
    focusPanel: (which) => {
      const panel = which === 'images' ? imagePicker : sourcePicker;
      if (!panel) return;
      if (panel.scrollIntoView) panel.scrollIntoView({ block: 'start' });
      const target = panel.querySelector('button, input, a, select, textarea');
      if (target) target.focus();
      else {
        panel.tabIndex = -1; // panels fetch lazily: focus the container itself
        panel.focus();
      }
    },
  });

  const bar = el('div', 'edit-bar savebar');
  bar.hidden = true;
  const status = el('span', 'edit-status muted');
  const save = el('button', 'btn save primary');
  save.setAttribute('title', 'Save');
  const saveIcon = icon('save');
  if (saveIcon) save.appendChild(saveIcon);
  save.appendChild(el('span', 'btn-text', 'Save'));
  const discard = el('button', 'btn discard');
  discard.setAttribute('title', 'Discard draft');
  const discardIcon = icon('discard');
  if (discardIcon) discard.appendChild(discardIcon);
  discard.appendChild(el('span', 'btn-text', 'Discard'));
  bar.appendChild(status);
  bar.appendChild(discard);
  bar.appendChild(save);
  block.appendChild(bar);

  const messages = el('div', 'edit-messages');
  block.appendChild(messages);

  // The link pickers are built here but mounted by item.js between the field
  // table and the body, so a relation is picked without scrolling past the
  // whole body (they used to sit at the bottom of this Edit block). Their
  // adds and removes are still draft ops, so the one Save button, the one
  // revision, and the one conflict screen cover them exactly like a field
  // edit (Slice 2). The fourth argument lets a link op stamp the opening
  // revision too (the link ops bypass this module's write closures;
  // drafts.js stampRevision).
  const linksSection = createLinksSection(
    item, handle, refreshStatus, () => stampRevision(handle, revision),
  );
  const conflictBox = el('div', 'conflict');
  conflictBox.hidden = true;
  block.appendChild(conflictBox);

  function linkOpCount() {
    let count = 0;
    for (const side of ['add', 'remove']) {
      for (const targets of Object.values(draft.links[side])) count += targets.length;
    }
    return count;
  }

  // What the Save bar says is unsaved (design D7): the draft is the only
  // source, so the line always agrees with what Save will post.
  function unsavedParts() {
    const parts = [];
    const fields = Object.keys(draft.fields).length;
    if (fields) parts.push(`${fields} field${fields === 1 ? '' : 's'}`);
    if (draft.body !== null) parts.push('body');
    const links = linkOpCount();
    if (links) parts.push(`${links} link change${links === 1 ? '' : 's'}`);
    return parts;
  }

  function refreshStatus() {
    // Visibility follows drafts.js's own dirty rule, so the bar can never be
    // hidden over a draft that will be posted; unsavedParts only labels it.
    const dirty = isDirty(draft);
    const parts = unsavedParts();
    bar.hidden = !dirty;
    status.textContent = dirty ? `Unsaved: ${parts.join(', ')}` : '';
    status.className = dirty ? 'edit-status warn' : 'edit-status muted';
    save.disabled = !dirty;
    discard.disabled = !dirty;
  }

  function note(text, kind) {
    messages.textContent = text || '';
    messages.className = `edit-messages ${kind || 'muted'}`.trim();
  }

  // ------------------------------------------------------------- controls

  // The body textarea of the current render, kept here so an insertion helper
  // (the image picker) can put text into the same control the author types
  // into -- there is one body control, one draft, one save.
  let bodyArea = null;

  // Insert text into the body draft at the caret (or at the end when the caret
  // is nowhere), as its own paragraph unless the caret is already at a
  // paragraph boundary. It is a draft op like any keystroke: `setDraftBody`
  // through the commit the textarea already carries, so nothing is posted until
  // Save and the ordinary revision check, delta gate, and conflict screen
  // cover it.
  function insertIntoBody(text) {
    const area = bodyArea;
    if (!area) return;
    const plan = blockInsertPlan(area, text);
    applyEdit(
      area,
      plan.start,
      plan.end,
      plan.chunk,
      plan.caret,
      plan.caret,
      { isSaving: () => saving },
    );
  }

  // Source lines belong inside an existing calc fence. A caret inside one
  // chooses the next line boundary; otherwise the last calc fence gets it.
  // The server has already composed `proposal.line`: this code only places it.
  function insertSourceLine(proposal) {
    const area = bodyArea;
    if (!area) throw new Error('This item has no editable body.');
    const body = area.value;
    const fence = new RegExp('^\\x60{3}(calc[^\\n]*)?[ \\t]*\\r?$', 'gm');
    const blocks = [];
    let opened = null;
    let match;
    while ((match = fence.exec(body)) !== null) {
      if (opened === null && match[1]) {
        opened = match.index + match[0].length;
      } else if (opened !== null && !match[1]) {
        blocks.push({ start: opened, end: match.index });
        opened = null;
      }
    }
    if (!blocks.length) throw new Error('Add a ```calc``` fence to this body before picking a source value.');
    const caret = area.selectionStart;
    const active = blocks.find((block) => caret > block.start && caret < block.end);
    const chosen = active || blocks[blocks.length - 1];
    const nextLine = active ? body.indexOf('\n', caret) : -1;
    const at = nextLine >= 0 && nextLine < chosen.end ? nextLine + 1 : chosen.end;
    const prefix = at > 0 && body[at - 1] !== '\n' ? '\n' : '';
    const inserted = prefix + proposal.line + '\n';
    const after = at + inserted.length;
    if (!applyEdit(area, at, at, inserted, after, after, { isSaving: () => saving })) return;
    addDraftPin(handle, {
      path: proposal.path, key: proposal.key, unit: proposal.unit, name: proposal.name,
      ...(proposal.reader === 'pdf' ? {
        page: proposal.page, row: proposal.row, token: proposal.token, sha256: proposal.sha256,
      } : {}),
    });
    stampRevision(handle, revision); // the pin's body op rides the opening revision
    refreshStatus();
    area.focus();
  }

  async function acceptSource(proposal) {
    insertSourceLine(proposal);
    // Save uses the existing set_body route, revision and conflict handling.
    // The pin lives in the same persisted draft as the new line for retries.
    return saveAll();
  }

  function fieldControl(name, value, existing) {
    const spec = (edit.fields || {})[name];
    if (!spec || !spec.editable) return null;
    specs[name] = spec;
    const shown = name in draft.fields ? draft.fields[name] : (value ?? '');
    // controls.js owns the enum/text control; the draft owns the value.
    // `existing` is a control node carried over from the previous render of
    // this same field: applyControl re-binds it to this editor instance and
    // updates its value in place, so the node survives the rebuild and the
    // caret can be restored into it (update.js). A field that is no longer
    // editable returns null above, and its old control is simply dropped.
    const writeDraft = (node) => {
      setDraftField(handle, name, node.value);
      // The first dirty write of a form records the revision it opened on
      // (drafts.js stampRevision): the save must ride that revision, so a
      // rebuild re-render of the dirty form cannot adopt an external
      // writer's newest one and turn Save into last-write-wins.
      stampRevision(handle, revision);
      note('');
      refreshStatus();
      // A field is a calc input (design §3.2/§6.4): the panel re-reads the
      // draft bag on the same debounced request the body keystrokes use.
      liveCalc.fieldsChanged();
    };
    const node = applyControl(existing, spec, shown, writeDraft)
      || fieldControlNode(spec, shown, writeDraft);
    node.setAttribute('data-edit-key', `field:${name}`);
    return node;
  }

  function bodyControl(value, existing) {
    if (!edit.body || !edit.body.editable) return null;
    // Same in-place rule as a field: adopt the carried-over textarea when the
    // previous render had one, re-bind its listener to this editor instance,
    // and write the value only when it differs from what is already there.
    const area = existing && existing.tagName === 'TEXTAREA'
      ? existing
      : el('textarea', 'body-edit');
    area.rows = 12;
    area.setAttribute('data-edit-key', 'body');
    if (area._refdesCommit) area.removeEventListener('input', area._refdesCommit);
    const shown = draft.body !== null ? draft.body : (value || '');
    if (area.value !== shown) area.value = shown;
    const writeBody = () => {
      setDraftBody(handle, area.value);
      stampRevision(handle, revision); // the opening revision rides the save
      note('');
      refreshStatus();
    };
    area._refdesCommit = writeBody;
    area.addEventListener('input', writeBody);
    bodyArea = area;
    area._refdesFormatBar = formatBar.node;
    fontSetting.applyTo(area);
    // Bind once per textarea and re-arm here (design §3.8): a re-render
    // carries the node over, so the new editor instance takes it from the
    // previous controller and the live-calc layer re-arms against this form.
    liveCalc.attach(area);
    formatBar.attach(area);
    // D11: a highlighted copy of this same textarea sits behind it. The draft,
    // the save path and the value are untouched; the layer only paints. A
    // carried-over textarea keeps its layer, so a re-render does not rebuild.
    mountHighlight(area);
    return area;
  }

  // ---------------------------------------------------------------- save

  function pendingOps() {
    const ops = [];
    for (const [name, value] of Object.entries(draft.fields)) {
      ops.push({ op: 'set_field', field: name, value: coerce(specs[name], value) });
    }
    if (draft.body !== null) ops.push({ op: 'set_body', text: draft.body, ...(draft.pins.length ? { pin: draft.pins } : {}) });
    for (const [verb, targets] of Object.entries(draft.links.add)) {
      for (const target of targets) ops.push({ op: 'add_link', verb, target });
    }
    for (const [verb, targets] of Object.entries(draft.links.remove)) {
      for (const target of targets) ops.push({ op: 'remove_link', verb, target });
    }
    return ops;
  }

  async function postAll(ops, atRevision) {
    let rev = atRevision;
    for (const one of ops) {
      const payload = await api(`/api/item/${encodeURIComponent(handle)}/edit`, {
        method: 'POST',
        body: Object.assign(
          {}, one, { expected_revision: rev },
          chunkRevisions ? { expected_revisions: chunkRevisions } : {},
        ),
      });
      rev = payload.revision;
      if (chunkRevisions && payload.chunk_revisions) chunkRevisions = payload.chunk_revisions;
      revision = rev;
      // The drop and the mirror refresh are one step in drafts.js: memory
      // and sessionStorage must never disagree about which ops are pending.
      dropAppliedOp(handle, one, rev);
    }
    return rev;
  }

  async function saveAll(ops, atRevision) {
    save.disabled = true;
    saving = true; // the live-calc layer asks no questions and applies nothing in this window
    note('Saving…', 'muted');
    try {
      await postAll(ops || pendingOps(), atRevision || revision);
      clearDraft(handle);
      clearOpenOverrides(handle);
      note('Saved.', 'good');
      refreshStatus();
      onSaved();
      return true;
    } catch (err) {
      save.disabled = false;
      refreshStatus();
      if (err.status === 409) showConflict(err.payload || {}, ops, atRevision || revision);
      else if (err.status === 422) showBlocked(err.payload || {});
      else note(`The save failed: ${err.message}`, 'bad');
      return false;
    } finally {
      saving = false;
    }
  }

  save.addEventListener('click', () => saveAll());

  discard.addEventListener('click', () => {
    clearDraft(handle);
    clearOpenOverrides(handle);
    note('Draft discarded.', 'muted');
    refreshStatus();
    onDiscarded();
  });

  // ------------------------------------------------------------- failure

  function showBlocked(payload) {
    note('');
    messages.appendChild(el('p', 'banner bad', payload.reason || payload.message || 'The save was refused.'));
    for (const d of payload.diagnostics || []) {
      const where = d.file ? ` (${d.file}${d.line ? ':' + d.line : ''})` : '';
      messages.appendChild(el('p', `diag diag-${d.level}`, `${d.level.toUpperCase()} ${d.message}${where}`));
    }
  }

  function showConflict(payload, ops, atRevision) {
    conflictBox.textContent = '';
    conflictBox.hidden = false;
    conflictBox.appendChild(el('h3', null, 'The file changed on disk'));
    conflictBox.appendChild(el('p', 'muted', payload.message || ''));
    conflictBox.appendChild(el('p', 'muted', 'Your draft against what is there now:'));
    conflictBox.appendChild(el('pre', 'conflict-diff', payload.diff || '(no diff available)'));

    const mine = el('textarea', 'conflict-draft');
    mine.readOnly = true;
    mine.rows = 6;
    mine.value = describeDraft(ops);
    conflictBox.appendChild(mine);

    const actions = el('div', 'conflict-actions');
    const keepMine = el('button', 'btn', 'Keep mine');
    const keepTheirs = el('button', 'btn', 'Keep theirs');
    const copyOut = el('button', 'btn', 'Copy my draft');
    keepMine.addEventListener('click', async () => {
      conflictBox.hidden = true;
      if (chunkRevisions) {
        // A split file's conflict names ONE chunk; "keep mine" re-reads the
        // whole chunk map so the retry is checked against every chunk.
        try {
          const fresh = await api(`/api/item/${encodeURIComponent(handle)}`);
          const split = fresh.edit && fresh.edit.split;
          if (split) {
            chunkRevisions = {};
            for (const chunk of split.chunks || []) chunkRevisions[chunk.path] = chunk.revision;
            saveAll(ops, fresh.edit.logical_revision);
            return;
          }
        } catch (err) {
          note(`Could not re-read the split file: ${err.message}`, 'bad');
          return;
        }
      }
      saveAll(ops, payload.current_revision);
    });
    keepTheirs.addEventListener('click', () => {
      clearDraft(handle);
      clearOpenOverrides(handle);
      conflictBox.hidden = true;
      onDiscarded();
    });
    copyOut.addEventListener('click', () => {
      mine.select();
      try { document.execCommand('copy'); } catch (_) { /* select is enough to copy by hand */ }
    });
    actions.appendChild(keepMine);
    actions.appendChild(keepTheirs);
    actions.appendChild(copyOut);
    conflictBox.appendChild(actions);
  }

  function describeDraft(ops) {
    return (ops || pendingOps())
      .map((one) => {
        if (one.op === 'set_field') return `${one.field}: ${one.value}`;
        if (one.op === 'set_body') return `body:\n${one.text}`;
        return `${one.op} ${one.verb} -> ${one.target}`;
      })
      .join('\n\n');
  }

  refreshStatus();
  return {
    node: block,
    // The sticky Save bar (design D7); item.js appends it to the item pane
    // after the rest of the view so it sticks to the pane's bottom.
    saveBar: bar,
    fieldControl,
    bodyControl,
    // The form's own revision (advanced by each save response): the same
    // string the save sends as expected_revision. Exported for the
    // createLiveCalc wiring above (the §3.6 revision guard); no consumer
    // outside this module's wiring.
    getRevision: () => revision,
    // Built above (the image one needs the insert callback, and the bar's
    // focus buttons need both) and placed by item.js in the Body section,
    // under the textarea it writes into.
    imagePicker,
    sourcePicker,
    // The link pickers, mounted by item.js between the field table and the
    // body. null when the type declares no editable link verbs.
    linksSection,
    // The live calc results column, mounted by item.js beside the body (W6/D10).
    liveCalcPanel: liveCalc.node,
    fontBar: fontSetting.node,
  };
}
