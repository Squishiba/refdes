// The tick pane's save model: the REQUEST and RESPONSE logic of the pane's
// Save (docs/design/thread-workbench-w5b-plan.md, §4 W5b.4 + §6 Q3/Q6/Q8,
// all RATIFIED 2026-11-06). The module is PURE by design and imports NOTHING:
// no DOM, no network, no storage, no token -- the permission seam owns the
// token header and the caller (the 4c-2b glue) owns the round trip; every
// rule here runs headless under test (tests/test_tick_save.py) over plain
// data. Task ids are user data: ids like `__proto__` are ordinary keys
// (Map/Set semantics, never a bare object index), and every message this
// module produces is a plain string -- server text arrives control-stripped
// and capped, so the glue's textContent render is inert by construction.
//
// buildSaveRequest({ref, revision, pendingTicks, notes})
//   -> {ok: true, path, body}  the captured W5b.2 request: path names the
//      ref as ONE percent-encoded segment, body is {ticks, expected_revision}
//      with the tick pairs COPIED (the built request is a snapshot). A tick
//      is [taskId, state], [taskId, {state, note}] or [taskId, {note}] (a
//      note-only response to a review point: the row keeps its state); the
//      optional notes mapping ({taskId: noteText}) attaches a note to a tick
//      that does not carry its own, and names the note-only ticks.
//   -> {ok: false, reason}     a local refusal, reason a plain string:
//      nothing the route would 400 on ever leaves the pane.
// planSaveResponse({status, body}) -> {kind, message, ...} with kinds
//   saved / conflict / refused / invalid / forbidden / error; the caller
//   keeps the draft on every kind but "saved".
// conflictChoices({revision, pendingTicks, current, notes})
//   -> {keepTheirs, keepMine, copyOut}  Q3(a)'s ratified three, and nothing
//      that merges: keep-mine re-stamps MY pairs on the current revision,
//      and MY drafted notes for rows the current tip still has.
// describeConflict({pendingTicks, current})
//   -> [{taskId, mine, theirs, differs}]  the current tip's list against
//      the ticks, current order first, vanished pending rows appended.

const STATES = ['open', 'done', 'dropped'];
const MESSAGE_CAP = 300;

// The seam's token 403 and the read-only 403 share one pane line, because
// the author's fix is the same act: relaunch the server, writable and fresh.
const FORBIDDEN_GENERIC =
  "the server refused the save: it was started read-only (--no-write) or this page's launch token is stale - relaunch refdes serve to fix either";

function isNonEmptyString(value) {
  return typeof value === 'string' && value !== '';
}

function isPlain(value) {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function textOf(value) {
  return typeof value === 'string' ? value : '';
}

function cleanServerText(value) {
  // Server text becomes a pane message: C0 and DEL control characters are
  // stripped (a refusal may echo an author's task text, and a pane line is
  // plain text, not a scroll of NULs), then the result is capped at 300.
  let out = '';
  for (const ch of String(value)) {
    const code = ch.codePointAt(0);
    if (code < 0x20 || code === 0x7f) continue;
    out += ch;
  }
  return out.slice(0, MESSAGE_CAP);
}

function stateOf(spec) {
  // the state a pending entry names: the plain string of W5b.2, or the
  // `state` key of the note-carrying mapping form
  if (typeof spec === 'string') return spec;
  if (isPlain(spec) && typeof spec.state === 'string') return spec.state;
  return null;
}

function pendingPairs(pendingTicks) {
  // The [taskId, state] pairs, shape-filtered, in the caller's order. A
  // mapping entry contributes its state (the note is not a state: the
  // conflict compares states, and the notes ride separately).
  const pairs = [];
  if (Array.isArray(pendingTicks)) {
    for (const entry of pendingTicks) {
      if (Array.isArray(entry) && entry.length === 2 && typeof entry[0] === 'string') {
        const state = stateOf(entry[1]);
        if (state !== null) pairs.push([entry[0], state]);
      }
    }
  }
  return pairs;
}

function currentRows(current) {
  // The current tip's rows as the caller has them (the 409 carries no
  // structured list, only disk text): plain data, shape-filtered.
  const rows = isPlain(current) && Array.isArray(current.rows) ? current.rows : [];
  const out = [];
  for (const row of rows) {
    if (isPlain(row) && typeof row.taskId === 'string') out.push(row);
  }
  return out;
}

function noteById(notes) {
  // the optional {taskId: noteText} mapping as a Map: task ids are user
  // data (`__proto__` is an ordinary key), so a bare object index is never
  // the read. Undefined/null (the common call from a note-free pane) is an
  // empty Map; a non-object is a local refusal.
  if (notes === undefined || notes === null) return { ok: true, map: new Map() };
  if (!isPlain(notes)) return { ok: false, reason: 'notes is a task id to note text mapping' };
  const map = new Map();
  for (const id of Object.keys(notes)) {
    if (typeof notes[id] !== 'string') return { ok: false, reason: 'a pending note is plain text' };
    map.set(id, notes[id]);
  }
  return { ok: true, map };
}

function tickOut(id, state, note) {
  // the wire pair for one row: the plain [id, state] pair of W5b.2 whenever
  // no note rides along (the shape the route has always taken), the mapping
  // form only when a note does (the route forwards the pair verbatim).
  if (note === null) return [id, state === null ? '' : state];
  const spec = {};
  if (state !== null) spec.state = state;
  spec.note = note;
  return [id, spec];
}

export function buildSaveRequest(input) {
  const source = input || {};
  if (!isNonEmptyString(source.ref)) {
    return { ok: false, reason: 'the save needs the ref of the item this pane is for' };
  }
  if (!isNonEmptyString(source.revision)) {
    return { ok: false, reason: 'the save needs the revision the list was rendered at: reload the list before saving' };
  }
  const notes = noteById(source.notes);
  if (!notes.ok) return { ok: false, reason: notes.reason };
  const pending = Array.isArray(source.pendingTicks) ? source.pendingTicks : null;
  if (pending === null) {
    return { ok: false, reason: 'ticks is required: a list of [task id, wanted state] pairs' };
  }
  if (pending.length === 0 && notes.map.size === 0) {
    return { ok: false, reason: 'there is nothing to save: no ticks are pending' };
  }
  const ticks = [];
  const ticked = new Set();
  for (const entry of pending) {
    if (!Array.isArray(entry) || entry.length !== 2) {
      return { ok: false, reason: 'every pending tick is an id-and-state pair' };
    }
    if (!isNonEmptyString(entry[0])) {
      return { ok: false, reason: 'every pending tick names a task by a non-empty id' };
    }
    let state = null;
    let note = null;
    const spec = entry[1];
    if (typeof spec === 'string') {
      if (STATES.indexOf(spec) === -1) {
        return { ok: false, reason: 'a pending tick names a state outside open, done, dropped' };
      }
      state = spec;
    } else if (isPlain(spec)) {
      const hasState = spec.state !== undefined && spec.state !== null;
      const hasNote = spec.note !== undefined && spec.note !== null;
      if (!hasState && !hasNote) {
        return { ok: false, reason: 'a pending tick names a state and/or a note' };
      }
      if (hasState) {
        if (typeof spec.state !== 'string' || STATES.indexOf(spec.state) === -1) {
          return { ok: false, reason: 'a pending tick names a state outside open, done, dropped' };
        }
        state = spec.state;
      }
      if (hasNote) {
        if (typeof spec.note !== 'string') {
          return { ok: false, reason: 'a pending note is plain text' };
        }
        note = spec.note;
      }
    } else {
      return { ok: false, reason: 'a pending tick names a state outside open, done, dropped' };
    }
    if (note === null && notes.map.has(entry[0])) note = notes.map.get(entry[0]);
    ticked.add(entry[0]);
    ticks.push(tickOut(entry[0], state, note));
  }
  for (const id of notes.map.keys()) {
    // a drafted note on a row the author never ticked: a note-only answer
    // to the review point, appended after the ticks in drafting order
    if (!ticked.has(id)) ticks.push(tickOut(id, null, notes.map.get(id)));
  }
  return {
    ok: true,
    path: '/api/item/' + encodeURIComponent(source.ref) + '/continue',
    body: { ticks: ticks, expected_revision: source.revision },
  };
}

export function planSaveResponse(response) {
  const source = response || {};
  const status = Number(source.status);
  const body = source.body;
  const serverError = isPlain(body) ? textOf(body.error) : textOf(body);

  if (status === 200 && isPlain(body) && body.kind === 'applied') {
    // The draft is cleared by the caller on this kind alone; the landing
    // spot (new revision, new entry id and handle, path) rides along.
    return {
      kind: 'saved',
      message: cleanServerText(textOf(body.message) || 'the server accepted the save'),
      revision: body.revision,
      id: body.id,
      handle: body.handle,
      path: body.path,
    };
  }
  if (status === 409 && isPlain(body) && body.kind === 'conflict') {
    // The 409 carries the CURRENT state verbatim (raw disk text, no rows):
    // nothing is merged here, and the pane's rows come from data it rendered.
    return {
      kind: 'conflict',
      message: cleanServerText(textOf(body.message) || 'the file changed since this draft was made'),
      expectedRevision: body.expected_revision,
      currentRevision: body.current_revision,
      currentText: body.current_text === undefined ? null : body.current_text,
      diff: textOf(body.diff),
    };
  }
  if (status === 422 && isPlain(body) && (body.kind === 'refused' || body.kind === 'invalid')) {
    // The fold's refusal and the gate's blocking diagnostics: the server's
    // own text is the message; the caller keeps the draft.
    return {
      kind: body.kind,
      message: cleanServerText(textOf(body.message) || textOf(body.reason) || 'the server would not take the save'),
    };
  }
  if (status === 400) {
    // The route's malformed-body gate: a shape the pane must never produce,
    // so it reads as invalid with the route's own text.
    return {
      kind: 'invalid',
      message: cleanServerText(serverError || 'the request was malformed: it should never have been sent'),
    };
  }
  if (status === 403) {
    // The read-only 403 is JSON naming --no-write (its own text); the seam's
    // token 403 is text/plain, and an empty one has nothing to read: both
    // get the one safe line naming every cause the author can act on. Only
    // the JSON error is echoed -- a text/plain body never reaches the pane.
    const jsonError = isPlain(body) ? textOf(body.error) : '';
    return { kind: 'forbidden', message: cleanServerText(jsonError) || FORBIDDEN_GENERIC };
  }
  if (status === 0) {
    // The caller caught the round trip refuse to start and hands {status:0,
    // body:{error}}: a transient, not a refusal -- and there is no status to
    // name, because there was no answer.
    const base = 'the save did not reach the server';
    return { kind: 'error', message: cleanServerText(serverError ? base + ': ' + serverError : base + ' (no answer at all)') };
  }
  // Anything unnamed (405, 415, 500, a 200 with a junk body, no status):
  // one generic safe line naming the status, never the raw body, whose
  // text/plain or HTML shapes the pane must never paint.
  const named = Number.isInteger(status) && status > 0 ? ' status ' + status : '';
  return {
    kind: 'error',
    message: 'the server answered the save with an answer the pane does not recognize' + named,
  };
}

export function conflictChoices(input) {
  const source = input || {};
  const current = isPlain(source.current) ? source.current : {};
  // A current with no usable revision cannot be re-stamped against: the
  // empty string rides into keepMine, and buildSaveRequest refuses to post
  // it -- the closed chain needs no special case here.
  const revision = isNonEmptyString(current.revision) ? current.revision : '';
  const tipIds = new Set();
  for (const row of currentRows(current)) tipIds.add(row.taskId);
  const pairs = pendingPairs(source.pendingTicks);
  const notes = noteById(source.notes);
  const ticks = [];
  const dropped = [];
  for (const pair of pairs) {
    // MY order, MY states, only rows that still exist: no merge, ever (Q3).
    if (tipIds.has(pair[0])) ticks.push([pair[0], pair[1]]);
    else dropped.push(pair[0]);
  }
  const keepNotes = Object.create(null);
  if (notes.ok) {
    for (const id of notes.map.keys()) {
      // a drafted note keeps its row only: an answer to a row the file no
      // longer has is dropped with the tick, never invented back
      if (tipIds.has(id)) keepNotes[id] = notes.map.get(id);
    }
  }
  const at = isNonEmptyString(source.revision) ? source.revision : '(unknown)';
  const nowAt = isNonEmptyString(current.revision) ? current.revision : '(unknown)';
  const lines = ['Tick draft made at ' + at + ', the file is now at ' + nowAt + ':'];
  for (const pair of pairs) lines.push(pair[0] + ': ' + String(pair[1]));
  if (notes.ok) {
    for (const id of notes.map.keys()) lines.push(id + ' (note): ' + notes.map.get(id));
  }
  return {
    keepTheirs: { discard: true },
    keepMine: { revision: revision, ticks: ticks, dropped: dropped, notes: keepNotes },
    copyOut: { text: lines.join('\n') },
  };
}

export function describeConflict(input) {
  const source = input || {};
  const current = isPlain(source.current) ? source.current : {};
  const wanted = new Map();
  for (const pair of pendingPairs(source.pendingTicks)) wanted.set(pair[0], pair[1]);
  const tipIds = new Set();
  const rows = [];
  for (const row of currentRows(current)) {
    tipIds.add(row.taskId);
    const mine = wanted.has(row.taskId) ? wanted.get(row.taskId) : null;
    const theirs = typeof row.state === 'string' ? row.state : null;
    rows.push({ taskId: row.taskId, mine: mine, theirs: theirs, differs: mine !== null && mine !== theirs });
  }
  for (const pair of pendingPairs(source.pendingTicks)) {
    // A tick whose row vanished is APPENDED (theirs null), never silently
    // dropped: the author sees exactly which of their ticks have no target.
    if (!tipIds.has(pair[0])) {
      rows.push({ taskId: pair[0], mine: pair[1], theirs: null, differs: true });
    }
  }
  return rows;
}
