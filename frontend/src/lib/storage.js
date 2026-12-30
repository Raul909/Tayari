/**
 * JSON kept in this browser's localStorage.
 *
 * Every access is guarded because reading or writing can throw: private mode, a
 * full quota, a browser that blocks storage, or the static build, which has no
 * `window`. Storage here only ever remembers a convenience, so a failure means
 * "nothing saved", never an error on screen.
 */

export function readStored(key, fallback = null) {
  try {
    const raw = window.localStorage.getItem(key);
    return raw === null ? fallback : JSON.parse(raw);
  } catch {
    return fallback;
  }
}

/** A stored list, or `fallback` when there is none. */
export function readStoredList(key, fallback = []) {
  const value = readStored(key);
  return Array.isArray(value) ? value : fallback;
}

/** A stored object, or an empty one when there is none. */
export function readStoredObject(key) {
  const value = readStored(key);
  return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
}

export function writeStored(key, value) {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* not saved: see above */
  }
}

export function removeStored(key) {
  try {
    window.localStorage.removeItem(key);
  } catch {
    /* nothing was saved either */
  }
}
