// The LLM Review panel: copy the project's review prompt for an LLM, paste
// the YAML the LLM returned, validate it, import it. A collapsible
// <details> mounted below the New Item form (create.js) so it is invisible
// until wanted.
//
// The DOM is built with createElement/textContent only (the dom.js rule:
// everything rendered here beyond the fixed labels is untrusted text from
// LLM output and server error payloads). The panel never parses YAML and
// never mints an id client-side: the server plans, validates and writes;
// this module only ships the text and renders the answer. Clipboard use is
// opportunistic — the prompt is always in the read-only box, so a browser
// without navigator.clipboard (or a refused permission) loses nothing.

import { api as sharedApi } from './api.js';
import { el } from './dom.js';
import { icon } from './icons.js';

function withIcon(node, iconName, label) {
  const glyph = icon(iconName);
  if (glyph) node.appendChild(glyph);
  node.appendChild(el('span', 'btn-text', label));
  return node;
}

export function createReviewPanel(options = {}) {
  // `onImported` is destructured last and bare (no `name = default` / `name:`
  // spellings): the served-JS CSP lint reads any ` on...:` / ` on...=` after
  // whitespace as an inline event handler, and a default-value destructuring
  // is that shape. Undefined here means "no callback", same as null.
  const {
    boards = [],
    workspaces = [],
    initialBoard = '',
    initialWorkspace = '',
    apiFn = sharedApi,
    onImported,
  } = options;

  const panel = el('details', 'review-panel');
  panel.appendChild(withIcon(el('summary', 'review-summary'), 'review', 'LLM Review (template & import)'));

  const scopeRow = el('div', 'review-scope');
  let boardSelect = null;
  let workspaceSelect = null;
  // Same (file default) pattern as the New Item form: the placeholder option
  // carries an explicit empty value so a browser reading an option's value as
  // its text never stamps "(file default)" on the request.
  const scopeOption = (label, value) => {
    const option = el('option', null, label);
    option.value = value;
    return option;
  };
  if (boards.length) {
    boardSelect = el('select', 'review-board');
    boardSelect.appendChild(scopeOption('(file default)', ''));
    for (const board of boards) boardSelect.appendChild(scopeOption(board, board));
    if (initialBoard) boardSelect.value = initialBoard;
    scopeRow.appendChild(row('Board', boardSelect));
  }
  if (workspaces.length) {
    workspaceSelect = el('select', 'review-workspace');
    workspaceSelect.appendChild(scopeOption('(file default)', ''));
    for (const workspace of workspaces) {
      workspaceSelect.appendChild(scopeOption(workspace, workspace));
    }
    if (initialWorkspace) workspaceSelect.value = initialWorkspace;
    scopeRow.appendChild(row('Workspace', workspaceSelect));
  }
  if (boardSelect || workspaceSelect) panel.appendChild(scopeRow);

  panel.appendChild(el('h3', null, 'Step 1 — Copy review prompt for an LLM'));
  const loadBtn = withIcon(el('button', 'btn review-btn review-load'), 'copy', 'Load / Copy LLM prompt');
  loadBtn.type = 'button';
  panel.appendChild(loadBtn);
  const promptBox = el('textarea', 'review-prompt');
  promptBox.readOnly = true;
  promptBox.rows = 8;
  panel.appendChild(promptBox);

  panel.appendChild(el('h3', null, 'Step 2 — Paste & import LLM review YAML'));
  const input = el('textarea', 'review-input');
  input.rows = 10;
  input.placeholder = 'Paste the YAML (or fenced ```yaml block) returned by the LLM...';
  panel.appendChild(input);
  const destInput = el('input', 'review-destination');
  destInput.placeholder = 'Destination (blank = project default)';
  panel.appendChild(destInput);

  const actions = el('div', 'review-actions');
  const validateBtn = withIcon(el('button', 'btn review-btn review-validate'), 'validate', 'Validate');
  validateBtn.type = 'button';
  const importBtn = withIcon(el('button', 'btn review-btn review-import'), 'import', 'Import review');
  importBtn.type = 'button';
  actions.appendChild(validateBtn);
  actions.appendChild(importBtn);
  panel.appendChild(actions);

  const messages = el('div', 'review-messages');
  messages.setAttribute('role', 'alert');
  panel.appendChild(messages);

  function show(nodes) {
    messages.textContent = '';
    for (const node of nodes) messages.appendChild(node);
  }

  function setStatus(text, kind) {
    show([el('p', `review-status ${kind}`, text)]);
  }

  function scopeParams() {
    const params = new URLSearchParams();
    if (boardSelect && boardSelect.value) params.set('board', boardSelect.value);
    if (workspaceSelect && workspaceSelect.value) params.set('workspace', workspaceSelect.value);
    return params;
  }

  // Template loads overlap freely (clicks, scope changes), and completions
  // arrive in any order: each load takes the next sequence number and only
  // the newest one's continuation writes the prompt box or the status, so a
  // late answer for a superseded scope can never show the wrong prompt.
  let templateSeq = 0;

  loadBtn.addEventListener('click', async () => {
    const seq = ++templateSeq;
    const params = scopeParams();
    const query = params.toString();
    setStatus('Loading the prompt…', 'muted');
    try {
      const res = await apiFn(`/api/review/template${query ? `?${query}` : ''}`);
      if (seq !== templateSeq) return;
      const prompt = (res && res.prompt) || '';
      promptBox.value = prompt;
      let copied = false;
      if (prompt) {
        try {
          if (globalThis.navigator && globalThis.navigator.clipboard && globalThis.navigator.clipboard.writeText) {
            await globalThis.navigator.clipboard.writeText(prompt);
            copied = true;
          }
        } catch (_) {
          copied = false; // a refused permission is fine: the box holds the text
        }
      }
      if (seq !== templateSeq) return;
      setStatus(
        copied
          ? 'Prompt loaded — copied to clipboard'
          : 'Prompt loaded — select and copy from the box',
        'good',
      );
    } catch (err) {
      if (seq !== templateSeq) return;
      setStatus(err.message, 'bad');
    }
  });

  // One request at a time: both buttons disable while a request is in
  // flight, so a double click cannot fire a second import behind the first.
  let busy = false;

  async function run(dryRun) {
    if (busy) return;
    const text = input.value;
    if (!text.trim()) {
      setStatus('Paste the LLM reply first — there is nothing to send.', 'bad');
      return;
    }
    busy = true;
    validateBtn.disabled = true;
    importBtn.disabled = true;
    const body = { text, dry_run: dryRun };
    if (boardSelect && boardSelect.value) body.board = boardSelect.value;
    if (workspaceSelect && workspaceSelect.value) body.workspace = workspaceSelect.value;
    if (destInput.value.trim()) body.destination = destInput.value.trim();
    setStatus(dryRun ? 'Validating…' : 'Importing…', 'muted');
    try {
      const res = await apiFn('/api/review/import', { method: 'POST', body });
      const where = res.destination || 'the project default';
      if (dryRun) {
        setStatus(
          `Valid: would create ${res.id} with ${res.task_count} review tasks in ${where}`,
          'good',
        );
      } else {
        const line = el('p', 'review-status good');
        line.appendChild(
          el('span', null, `Imported ${res.id} with ${res.task_count} review tasks in ${where} — `),
        );
        const link = el('a', 'review-item-link', res.id);
        link.href = `#/items/${encodeURIComponent(res.id)}`;
        line.appendChild(link);
        show([line]);
        input.value = '';
        if (onImported) onImported(res);
      }
    } catch (err) {
      const payload = err.payload || {};
      const problems = Array.isArray(payload.errors) && payload.errors.length
        ? payload.errors
        : [payload.error || err.message];
      const head = el('p', 'review-status bad', dryRun ? 'Not valid:' : 'Import failed:');
      show([
        head,
        ...problems.map((problem) => el('p', 'review-problem', String(problem))),
      ]);
    } finally {
      busy = false;
      validateBtn.disabled = false;
      importBtn.disabled = false;
    }
  }

  validateBtn.addEventListener('click', () => run(true));
  importBtn.addEventListener('click', () => run(false));

  return panel;
}

function row(label, node) {
  const wrap = el('div', 'review-row');
  wrap.appendChild(el('label', null, label));
  wrap.appendChild(node);
  return wrap;
}
