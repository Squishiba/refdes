// The Boards panel: manage the project's `boards:` registry from the editor.
// The server is the authority on everything: GET /api/boards answers the
// config-ordered list (each entry carries its own label, path and item count)
// and every successful POST answers with the full new list, which this panel
// re-renders verbatim. Nothing here sorts, counts, orders or validates with
// any authority -- the client-side name check only stops an obviously empty
// request; the server's 422 `error` text is the verdict, shown verbatim.
//
// After a successful op the panel also fires the shell's existing
// `refdes:rebuilt` window event (the same one app.js's poller fires): that
// listener invalidates the scope-groups cache and re-renders the route, so
// the sidebar's board scope follows the registry change immediately.
//
// DOM rule (dom.js): createElement/textContent only. Server error text and
// board labels are untrusted project content and never become markup.

import { api as sharedApi } from './api.js';
import { el as domEl } from './dom.js';

export function createBoardsPanel(options = {}) {
  const { api: apiFn = sharedApi, el = domEl } = options;

  const panel = el('section', 'detail-block boards-panel');
  panel.appendChild(el('h2', null, 'Boards'));

  const meta = el('p', 'boards-meta muted', 'Loading the board registry…');
  panel.appendChild(meta);

  const status = el('p', 'boards-status muted', '');
  status.setAttribute('role', 'status');
  panel.appendChild(status);

  // --- the add form (top): name required, label/path optional -------------
  const addForm = el('div', 'boards-add');
  addForm.appendChild(el('h3', null, 'Add a board'));
  const addName = el('input', 'boards-add-name');
  addName.placeholder = 'name';
  addName.setAttribute('aria-label', 'New board name');
  const addLabel = el('input', 'boards-add-label');
  addLabel.placeholder = 'label (optional)';
  addLabel.setAttribute('aria-label', 'New board label');
  const addPath = el('input', 'boards-add-path');
  addPath.placeholder = 'path (optional)';
  addPath.setAttribute('aria-label', 'New board path');
  addForm.appendChild(addName);
  addForm.appendChild(addLabel);
  addForm.appendChild(addPath);
  const addBtn = el('button', 'boards-add-btn', 'Add board');
  addBtn.type = 'button';
  addForm.appendChild(addBtn);
  panel.appendChild(addForm);

  const list = el('div', 'boards-list');
  panel.appendChild(list);

  let data = null; // the last full GET/POST payload's boards array
  let busy = false; // one op at a time: a second click can never queue behind the first
  let editing = null; // board name whose rename form is open
  let confirming = null; // board name whose remove confirm is open
  let refusal = null; // { name, count, message } after a 409 not_empty refusal

  function setStatus(text, kind) {
    status.textContent = text;
    status.className = `boards-status ${kind}`;
  }

  // The shell's rebuild channel (app.js listens for it and re-renders the
  // sidebar scope with a fresh groups request). Node harnesses without a
  // window dispatch nothing; the panel itself has already re-rendered.
  function signalRebuilt() {
    if (typeof globalThis.window === 'undefined'
      || typeof globalThis.window.dispatchEvent !== 'function') return;
    const Ctor = typeof globalThis.CustomEvent === 'function' ? globalThis.CustomEvent : null;
    if (!Ctor) return;
    globalThis.window.dispatchEvent(new Ctor('refdes:rebuilt', { detail: { boards: true } }));
  }

  function boardsOf(payload) {
    if (Array.isArray(payload)) return payload;
    return (payload && payload.boards) || [];
  }

  function paint() {
    list.textContent = '';
    const boards = data || [];
    if (!boards.length) {
      list.appendChild(el('p', 'boards-empty muted', 'This project has no boards: every item lives in the flat items/ tree.'));
      return;
    }
    for (let i = 0; i < boards.length; i += 1) {
      list.appendChild(boardRow(boards[i], i, boards.length));
    }
  }

  function boardRow(board, index, total) {
    const row = el('div', 'boards-row');
    row.dataset.board = board.name;

    const title = board.label && board.label !== board.name
      ? `${board.label} (${board.name})`
      : board.name;
    row.appendChild(el('span', 'boards-name', title));
    row.appendChild(el('span', 'boards-path', board.path || ''));
    row.appendChild(el('span', 'boards-count', `${board.item_count} items`));

    const controls = el('div', 'boards-controls');
    const up = el('button', 'boards-up', '\u2191');
    up.type = 'button';
    up.setAttribute('aria-label', `Move ${board.name} up`);
    up.disabled = index === 0 || busy;
    up.addEventListener('click', () => move(index, -1));
    const down = el('button', 'boards-down', '\u2193');
    down.type = 'button';
    down.setAttribute('aria-label', `Move ${board.name} down`);
    down.disabled = index === total - 1 || busy;
    down.addEventListener('click', () => move(index, 1));
    const rename = el('button', 'boards-rename', 'Rename');
    rename.type = 'button';
    rename.disabled = busy;
    rename.addEventListener('click', () => {
      editing = editing === board.name ? null : board.name;
      paint();
    });
    const remove = el('button', 'boards-remove', 'Remove');
    remove.type = 'button';
    remove.disabled = busy;
    remove.addEventListener('click', () => {
      confirming = board.name;
      refusal = null;
      paint();
    });
    controls.appendChild(up);
    controls.appendChild(down);
    controls.appendChild(rename);
    controls.appendChild(remove);
    row.appendChild(controls);

    if (editing === board.name) row.appendChild(renameForm(board));
    if (confirming === board.name) row.appendChild(confirmBox(board));
    return row;
  }

  function renameForm(board) {
    const form = el('div', 'boards-rename-form');
    const nameInput = el('input', 'boards-rename-name');
    nameInput.value = board.name;
    nameInput.setAttribute('aria-label', 'New name');
    const pathInput = el('input', 'boards-rename-path');
    pathInput.value = board.path || '';
    pathInput.placeholder = 'path';
    pathInput.setAttribute('aria-label', 'New path');
    form.appendChild(el('label', null, 'name'));
    form.appendChild(nameInput);
    form.appendChild(el('label', null, 'path'));
    form.appendChild(pathInput);
    const save = el('button', 'boards-save', 'Save');
    save.type = 'button';
    const cancel = el('button', 'boards-cancel', 'Cancel');
    cancel.type = 'button';
    cancel.addEventListener('click', () => {
      editing = null;
      paint();
    });
    save.addEventListener('click', async () => {
      const body = { op: 'rename', name: board.name };
      const newName = nameInput.value.trim();
      const newPath = pathInput.value.trim();
      if (newName && newName !== board.name) body.new_name = newName;
      if (newPath !== (board.path || '')) body.path = newPath;
      if (!Object.prototype.hasOwnProperty.call(body, 'new_name')
        && !Object.prototype.hasOwnProperty.call(body, 'path')) {
        editing = null; // nothing changed: close the form, send nothing
        paint();
        return;
      }
      await runOp(body, () => {
        editing = null;
        refusal = null;
      });
    });
    form.appendChild(save);
    form.appendChild(cancel);
    return form;
  }

  function confirmBox(board) {
    const box = el('div', 'boards-confirm');
    box.appendChild(el('p', 'boards-confirm-text',
      `Remove board ${board.name} from the project? Its registry entry is deleted.`));
    if (refusal && refusal.name === board.name && typeof refusal.count === 'number') {
      box.appendChild(el('p', 'boards-confirm-count',
        `${refusal.count} items live on this board: ${refusal.message}`));
    }
    const yes = el('button', 'boards-confirm-remove', 'Remove');
    yes.type = 'button';
    yes.addEventListener('click', () => removeBoard(board.name, false));
    box.appendChild(yes);
    if (refusal && refusal.name === board.name && typeof refusal.count === 'number') {
      const force = el('button', 'boards-force', 'Remove anyway');
      force.type = 'button';
      force.addEventListener('click', () => removeBoard(board.name, true));
      box.appendChild(force);
    }
    const no = el('button', 'boards-confirm-cancel', 'Cancel');
    no.type = 'button';
    no.addEventListener('click', () => {
      confirming = null;
      refusal = null;
      paint();
    });
    box.appendChild(no);
    return box;
  }

  // One request at a time (the review panel's rule): every op runs through
  // here; the success tail re-renders from the server's returned list, fires
  // the shell's rebuild signal, and runs the op's own `then` cleanup (which
  // must not touch nodes a re-render replaced -- it only sets state).
  async function runOp(body, then) {
    if (busy) return;
    busy = true;
    paint();
    setStatus(textFor(body), 'muted');
    try {
      const res = await apiFn('/api/boards', { method: 'POST', body });
      data = boardsOf(res);
      if (then) then();
      paint();
      setStatus(doneFor(body), 'good');
      signalRebuilt();
    } catch (err) {
      const payload = err.payload || {};
      if (body.op === 'remove' && err.status === 409 && payload.kind === 'not_empty') {
        refusal = {
          name: body.name,
          count: typeof payload.item_count === 'number' ? payload.item_count : null,
          message: payload.error || err.message,
        };
        paint();
        setStatus(payload.error || err.message, 'bad');
      } else {
        setStatus(payload.error || err.message, 'bad');
      }
    } finally {
      busy = false;
    }
  }

  function textFor(body) {
    if (body.op === 'add') return `Adding board ${body.name}…`;
    if (body.op === 'remove') return `Removing ${body.name}…`;
    if (body.op === 'rename') return `Renaming ${body.name}…`;
    return 'Reordering boards…';
  }

  function doneFor(body) {
    if (body.op === 'add') return `Added board ${body.name}.`;
    if (body.op === 'remove') return `Removed board ${body.name}.`;
    if (body.op === 'rename') return body.new_name ? `Renamed ${body.name} to ${body.new_name}.` : `Updated board ${body.name}.`;
    return 'Board order saved.';
  }

  function move(index, delta) {
    const order = (data || []).map((board) => board.name);
    const to = index + delta;
    if (index < 0 || to < 0 || index >= order.length || to >= order.length) return;
    const next = order.slice();
    const [moved] = next.splice(index, 1);
    next.splice(to, 0, moved);
    runOp({ op: 'reorder', order: next });
  }

  function removeBoard(name, force) {
    runOp({ op: 'remove', name, force }, () => {
      confirming = null;
      refusal = null;
    });
  }

  addBtn.addEventListener('click', () => {
    const name = addName.value.trim();
    if (!name) {
      setStatus('A board needs a name.', 'bad');
      return;
    }
    const body = { op: 'add', name };
    if (addLabel.value.trim()) body.label = addLabel.value.trim();
    if (addPath.value.trim()) body.path = addPath.value.trim();
    runOp(body, () => {
      addName.value = '';
      addLabel.value = '';
      addPath.value = '';
    });
  });

  apiFn('/api/boards')
    .then((payload) => {
      data = boardsOf(payload);
      if (payload && payload.project_file) {
        const parts = [payload.project_file];
        if (payload.item_layout) parts.push(`layout: ${payload.item_layout}`);
        if (Array.isArray(payload.workspaces) && payload.workspaces.length) {
          parts.push(`workspaces: ${payload.workspaces.join(', ')}`);
        }
        meta.textContent = parts.join(' · ');
        meta.className = 'boards-meta';
      }
      paint();
    })
    .catch((err) => {
      meta.textContent = `Could not load the boards: ${err.message}`;
      meta.className = 'boards-meta bad';
    });

  return panel;
}
