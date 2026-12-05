// Which inherited fields the author has opened with "override" in this page
// session, per item handle (design D6). Clicking override writes no value, so
// this is not part of the draft; it only keeps the inputs open across a
// re-render before anything is typed. Discard and a successful Save clear the
// item's set so the fields fold back into the "Inherited:" line.
const open = new Map();

export function isOverrideOpen(handle, name) {
  const names = open.get(handle);
  return Boolean(names && names.has(name));
}

export function keepOverrideOpen(handle, name) {
  let names = open.get(handle);
  if (!names) {
    names = new Set();
    open.set(handle, names);
  }
  names.add(name);
}

export function clearOpenOverrides(handle) {
  open.delete(handle);
}
