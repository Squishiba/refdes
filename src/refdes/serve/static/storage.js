// One guarded access to localStorage, shared by the modules that persist a
// personal editor choice. Reading the property can throw in a locked-down
// browser and writing can throw on a full quota; callers get null and keep
// working for the visit without persistence.
export function browserStorage() {
  try {
    return globalThis.localStorage || null;
  } catch (_) {
    return null;
  }
}
