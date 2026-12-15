// The New Item form: docs/design/browser-editor.md, Slice 3 -- creation.
// The id shown here is what the server's pure planner says WOULD be minted,
// refreshed as the type, board/workspace, or explicit override change -- nothing is
// reserved until Create is pressed, and the service re-plans under the save
// lock, so a preview can never burn a number. The destination arrives as a
// suggestion and stays a plain editable path (suggest plus override). Field
// controls are the same ones editor.js uses (controls.js); the schema comes
// from /api/create/schema, so nothing here re-implements a project fact --
// and the client never mints a key or writes a DISPLAY-ID@key composite.

import { api } from './api.js';
import { fieldControlNode } from './controls.js';
import { el } from './dom.js';
import { createReviewPanel } from './review.js';

function row(label, node) {
  const wrap = el('div', 'create-row');
  wrap.appendChild(el('label', null, label));
  wrap.appendChild(node);
  return wrap;
}

export function createForm(initial = {}) {
  const block = el('section', 'detail-block create-block');
  block.appendChild(el('h2', null, 'New item'));
  block.appendChild(el('p', 'muted', 'Loading the schema…'));

  api('/api/create/schema')
    .then(build)
    .catch((err) => {
      block.textContent = '';
      block.appendChild(el('p', 'banner bad', `Could not load the create schema: ${err.message}`));
    });
  return block;

  function build(schema) {
    block.textContent = '';
    const byName = {};
    for (const one of schema.types) byName[one.name] = one;

    const messages = el('div', 'edit-messages');
    block.appendChild(messages);

    if (initial.amends) {
      block.appendChild(el(
        'p',
        'amends-note',
        `This entry amends ${initial.amends}. A sealed entry is never edited — the correction is this new entry, and the sealed one keeps its bytes.`,
      ));
    }

    const typeSelect = el('select', 'create-type');
    for (const one of schema.types) {
      const option = el('option', null, `${one.label || one.name} (${one.prefix})`);
      option.value = one.name;
      typeSelect.appendChild(option);
    }
    if (initial.type && byName[initial.type]) typeSelect.value = initial.type;

    // The placeholder means "ask the file", so its value is '' -- an option
    // with no value attribute reports its text, and the `if (select.value)`
    // guards below read "(file default)" as a chosen board and stamp it on
    // the item, which the registry gate then refuses. The registry options
    // carry their keys explicitly for the same reason.
    const scopeOption = (label, value) => {
      const option = el('option', null, label);
      option.value = value;
      return option;
    };

    let boardSelect = null;
    if ((schema.boards || []).length) {
      boardSelect = el('select', 'create-board');
      boardSelect.appendChild(scopeOption('(file default)', ''));
      for (const board of schema.boards) boardSelect.appendChild(scopeOption(board, board));
      if (initial.board) boardSelect.value = initial.board;
    }

    let workspaceSelect = null;
    if ((schema.workspaces || []).length) {
      workspaceSelect = el('select', 'create-workspace');
      workspaceSelect.appendChild(scopeOption('(file default)', ''));
      for (const workspace of schema.workspaces) {
        workspaceSelect.appendChild(scopeOption(workspace, workspace));
      }
      if (initial.workspace) workspaceSelect.value = initial.workspace;
    }

    const idInput = el('input', 'create-id');
    idInput.placeholder = 'next free';
    const idPreview = el('span', 'badge id-preview');

    const destInput = el('input', 'create-destination');
    let destDirty = false;
    destInput.addEventListener('input', () => {
      destDirty = true;
      refreshPreview();
    });

    const fieldsBox = el('div', 'create-fields');

    const create = el('button', 'btn create-save', 'Create');

    if (boardSelect) block.appendChild(row('Board', boardSelect));
    if (workspaceSelect) block.appendChild(row('Workspace', workspaceSelect));
    block.appendChild(row('Type', typeSelect));
    const idRow = row('ID', idInput);
    idRow.appendChild(idPreview);
    block.appendChild(idRow);
    block.appendChild(row('Destination', destInput));
    block.appendChild(fieldsBox);
    block.appendChild(create);
    const reviewOptions = {
      boards: schema.boards || [],
      workspaces: schema.workspaces || [],
      initialBoard: initial.board || '',
      initialWorkspace: initial.workspace || '',
    };
    // Dot-assigned, not `onImported:` in the literal: the served-JS CSP lint
    // reads a whitespace-preceded ` on...:` as an inline event handler.
    reviewOptions.onImported = (res) => {
      if (res && res.id) location.hash = `#/items/${encodeURIComponent(res.id)}`;
    };
    block.appendChild(createReviewPanel(reviewOptions));

    function currentSpec() {
      return byName[typeSelect.value];
    }

    function renderFields() {
      fieldsBox.textContent = '';
      const spec = currentSpec();
      if (!spec) return;
      for (const [name, fspec] of Object.entries(spec.fields)) {
        if (!fspec.creatable) continue;
        const controlSpec =
          fspec.type === 'enum' && fspec.choices
            ? { control: 'select', choices: fspec.choices }
            : { control: 'text' };
        const control = fieldControlNode(controlSpec, fspec.default ?? '', () => {});
        control.dataset.field = name;
        fieldsBox.appendChild(row(fspec.required ? `${name} *` : name, control));
      }
    }

    // Requests overlap (one per keystroke), and network completions arrive in
    // any order: each refresh takes the next sequence number and its
    // continuation -- success AND failure -- writes only while it is still
    // the newest, so a late answer for superseded input can never stamp a
    // stale "would be" id, a stale destination suggestion, or a stale failure
    // badge over the answer of the newest request.
    let previewSeq = 0;

    async function refreshPreview() {
      const seq = ++previewSeq;
      const params = new URLSearchParams({ type: typeSelect.value });
      if (boardSelect && boardSelect.value) params.set('board', boardSelect.value);
      if (workspaceSelect && workspaceSelect.value) params.set('workspace', workspaceSelect.value);
      if (idInput.value.trim()) params.set('id', idInput.value.trim());
      try {
        const prev = await api(`/api/create/preview?${params.toString()}`);
        if (seq !== previewSeq) return;
        if (prev.id) {
          idPreview.textContent = `would be ${prev.id}`;
          idPreview.className = 'badge id-preview';
        } else {
          idPreview.textContent = prev.reason || 'no id';
          idPreview.className = 'badge bad';
        }
        if (!destDirty && prev.destination) {
          destInput.value = prev.destination;
          destInput.placeholder = prev.destination;
        }
      } catch (err) {
        if (seq !== previewSeq) return;
        idPreview.textContent = `preview failed: ${err.message}`;
        idPreview.className = 'badge bad';
      }
    }

    typeSelect.addEventListener('change', () => {
      renderFields();
      refreshPreview();
    });
    if (boardSelect) boardSelect.addEventListener('change', refreshPreview);
    if (workspaceSelect) workspaceSelect.addEventListener('change', refreshPreview);
    idInput.addEventListener('input', refreshPreview);

    create.addEventListener('click', async () => {
      const fields = {};
      for (const control of fieldsBox.querySelectorAll('[data-field]')) {
        if (control.value === '') continue; // a missing required field is the gate's to report
        fields[control.dataset.field] = control.value;
      }
      if (boardSelect && boardSelect.value) fields.board = boardSelect.value;
      if (workspaceSelect && workspaceSelect.value) fields.workspace = workspaceSelect.value;
      const body = { type: typeSelect.value, fields };
      if (idInput.value.trim()) body.id = idInput.value.trim();
      if (destInput.value.trim()) body.destination = destInput.value.trim();
      if (initial.amends) body.amends = initial.amends;

      create.disabled = true;
      messages.textContent = 'Creating…';
      messages.className = 'edit-messages muted';
      try {
        const made = await api('/api/items/create', { method: 'POST', body });
        messages.textContent = `Created ${made.id} in ${made.path}.`;
        messages.className = 'edit-messages good';
        location.hash = `#/items/${encodeURIComponent(made.id)}`;
      } catch (err) {
        create.disabled = false;
        const payload = err.payload || {};
        messages.textContent = payload.reason || payload.error || err.message;
        messages.className = 'edit-messages bad';
      }
    });

    renderFields();
    refreshPreview();
  }
}
