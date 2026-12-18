// The logical-file view of a SPLIT file (docs/design/file-splitting.md §4,
// §7.3; owner decision 3): one logical file = one textarea. The server hands
// the item a `edit.split` block -- the logical path, the chunk map
// ({path, part, revision, start_line}) and `logical_text`, the chunks'
// entry regions concatenated in part order with every tool-inserted manifest
// region (and, for list files, the copied preamble) already hidden. The save
// sends the whole new text as `set_logical_text` with `expected_revisions`
// covering EVERY chunk; the server re-cuts at entry boundaries, and a moved
// chunk comes back as that chunk's 409 with a diff -- never a merge.
//
// Chunk tabs do not split the text: each one jumps the ONE textarea to where
// that chunk starts, and the tab holding the caret is marked current.

import { api } from './api.js';
import { el } from './dom.js';

// The 0-based line the caret (character offset) sits on.
export function lineAt(text, offset) {
  let line = 0;
  for (let i = 0; i < offset && i < text.length; i += 1) if (text[i] === '\n') line += 1;
  return line;
}

// The character offset where 0-based `line` starts in `text`.
export function offsetOfLine(text, line) {
  let seen = 0;
  for (let i = 0; i < text.length; i += 1) {
    if (seen === line) return i;
    if (text[i] === '\n') seen += 1;
  }
  return text.length;
}

// The chunk whose region holds 0-based `line` (chunks in part order).
export function chunkAtLine(chunks, line) {
  let found = chunks[0] || null;
  for (const chunk of chunks) if (chunk.start_line <= line) found = chunk;
  return found;
}

export function revisionMap(chunks) {
  const out = {};
  for (const chunk of chunks) out[chunk.path] = chunk.revision;
  return out;
}

export function createLogicalFileView(item, handle, onSaved) {
  const split = item.edit && item.edit.split;
  if (!split) return null;
  const chunks = split.chunks || [];
  const original = split.logical_text || '';
  const revisions = revisionMap(chunks);
  const logicalRevision = item.edit.logical_revision || item.edit.file_revision;

  const block = el('section', 'detail-block logical-file');
  block.appendChild(el('h2', null, 'Logical file'));
  block.appendChild(el(
    'p', 'muted',
    `${split.file} is split into ${chunks.length} chunk file(s). ` +
    'Edit it here as one file; the save re-cuts it at entry boundaries.',
  ));

  const tabs = el('div', 'logical-tabs');
  tabs.setAttribute('role', 'tablist');
  const area = el('textarea', 'logical-text');
  area.value = original;
  area.rows = 24;
  area.spellcheck = false;
  area.setAttribute('aria-label', `Logical text of ${split.file}`);

  const tabFor = {};
  for (const chunk of chunks) {
    const tab = el('button', 'btn logical-tab', `Part ${chunk.part} · ${chunk.path}`);
    tab.type = 'button';
    tab.setAttribute('role', 'tab');
    tab.dataset.path = chunk.path;
    tab.addEventListener('click', () => {
      const at = offsetOfLine(area.value, chunk.start_line);
      area.focus();
      area.setSelectionRange(at, at);
      // Jump the scroll to the chunk too (rows of the textarea's own lines).
      const lineHeight = area.scrollHeight && area.value
        ? area.scrollHeight / Math.max(1, lineAt(area.value, area.value.length) + 1) : 0;
      area.scrollTop = lineHeight * chunk.start_line;
      markCurrent();
    });
    tabFor[chunk.path] = tab;
    tabs.appendChild(tab);
  }

  // Tab marking follows the ORIGINAL chunk starts: until a save lands, the
  // server's chunk boundaries are the ones on disk.
  function markCurrent() {
    const line = lineAt(area.value, area.selectionStart || 0);
    const current = chunkAtLine(chunks, line);
    for (const chunk of chunks) {
      const tab = tabFor[chunk.path];
      const on = current && current.path === chunk.path;
      tab.className = on ? 'btn logical-tab current' : 'btn logical-tab';
      tab.setAttribute('aria-selected', on ? 'true' : 'false');
    }
  }

  const bar = el('div', 'logical-bar');
  const status = el('span', 'logical-status muted');
  const save = el('button', 'btn primary logical-save', 'Save file');
  save.type = 'button';
  save.disabled = true;
  const revert = el('button', 'btn logical-revert', 'Revert');
  revert.type = 'button';
  revert.disabled = true;
  bar.appendChild(status);
  bar.appendChild(revert);
  bar.appendChild(save);
  const messages = el('div', 'logical-messages');

  function dirty() { return area.value !== original; }
  function refresh() {
    save.disabled = !dirty();
    revert.disabled = !dirty();
    status.textContent = dirty() ? 'Unsaved changes to the logical file.' : '';
  }
  area.addEventListener('input', () => { refresh(); markCurrent(); });
  area.addEventListener('click', markCurrent);
  area.addEventListener('keyup', markCurrent);
  revert.addEventListener('click', () => {
    area.value = original;
    messages.textContent = '';
    refresh();
  });

  async function doSave() {
    messages.textContent = '';
    save.disabled = true;
    status.textContent = 'Saving…';
    try {
      await api(`/api/item/${encodeURIComponent(handle)}/edit`, {
        method: 'POST',
        body: {
          op: 'set_logical_text',
          text: area.value,
          expected_revision: logicalRevision,
          expected_revisions: revisions,
        },
      });
      status.textContent = 'Saved.';
      onSaved();
    } catch (err) {
      refresh();
      const payload = err.payload || {};
      if (err.status === 409) {
        messages.appendChild(el('h3', null, `${payload.path || 'A chunk'} changed on disk`));
        messages.appendChild(el('p', 'muted', payload.message || ''));
        messages.appendChild(el('pre', 'conflict-diff', payload.diff || '(no diff available)'));
        messages.appendChild(el(
          'p', 'muted',
          'Nothing was saved and nothing was merged. Copy your text out, ' +
          'reload the item, and re-apply it.',
        ));
      } else {
        messages.appendChild(el('p', 'banner bad', payload.reason || payload.message || err.message));
        for (const d of payload.diagnostics || []) {
          const where = d.file ? ` (${d.file}${d.line ? ':' + d.line : ''})` : '';
          messages.appendChild(el('p', `diag diag-${d.level}`, `${d.level.toUpperCase()} ${d.message}${where}`));
        }
      }
    }
  }
  save.addEventListener('click', doSave);

  block.appendChild(tabs);
  block.appendChild(area);
  block.appendChild(bar);
  block.appendChild(messages);
  markCurrent();
  refresh();
  return { node: block, area, tabs, save, messages, doSave };
}
