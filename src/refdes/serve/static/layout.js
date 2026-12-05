// The left column's collapse rail (W2a, design D1). The column is ~310 px
// with the filters above the item list; ☰ shrinks it to a 42 px rail. The
// choice is personal, not project data, so it lives in the browser's
// localStorage under one key and is applied before the first paint.
import { browserStorage } from './storage.js';

const RAIL_KEY = 'refdes.editor.leftrail';

export function readRail(storage = browserStorage()) {
  try {
    return Boolean(storage) && storage.getItem(RAIL_KEY) === '1';
  } catch (_) {
    return false;
  }
}

export function writeRail(on, storage = browserStorage()) {
  try {
    if (storage) storage.setItem(RAIL_KEY, on ? '1' : '0');
  } catch (_) {
    // Private mode or a full quota: the rail still works for this visit.
  }
}

export function applyRail(column, button, on) {
  if (!column) return;
  if (column.classList) {
    if (on) column.classList.add('rail');
    else column.classList.remove('rail');
  }
  if (button) {
    const label = on ? 'Expand the item list' : 'Collapse the item list';
    button.setAttribute('title', label);
    button.setAttribute('aria-label', label);
    button.setAttribute('aria-expanded', on ? 'false' : 'true');
  }
}

export function initRail(column, button, storage = browserStorage()) {
  if (!column) return () => false;
  let on = readRail(storage);
  applyRail(column, button, on);
  if (button) {
    button.addEventListener('click', () => {
      on = !on;
      writeRail(on, storage);
      applyRail(column, button, on);
    });
  }
  return () => on;
}
