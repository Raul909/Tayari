let library = null;

/**
 * MapLibre, fetched once and shared however many times a map is shown.
 *
 * Only ever requested by a page with a map: warming it from every route cost
 * each page ~270 KB of script that nothing on it used.
 */
export function loadMapLibrary() {
  library ??= import('maplibre-gl').then((module) => module.default || module);
  return library;
}

/** Runs `callback` when the browser has nothing better to do. Returns a canceller. */
export function whenIdle(callback, timeout) {
  if ('requestIdleCallback' in window) {
    const id = window.requestIdleCallback(callback, { timeout });
    return () => window.cancelIdleCallback(id);
  }
  // Safari has no requestIdleCallback.
  const id = window.setTimeout(callback, 200);
  return () => window.clearTimeout(id);
}
