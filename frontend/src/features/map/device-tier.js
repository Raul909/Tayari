/**
 * How much map a device can afford.
 *
 * The interactive map is a ~1.2 MB WebGL bundle plus cross-origin tiles. That is
 * a fine cost on a laptop and a punishing one for a farmer on a 2 GB Android over
 * a 2G/Save-Data connection — exactly the user this app exists for. So we grade
 * each visitor into a tier and adapt how (and whether) we load the map:
 *
 *   high   desktop / recent phones on good networks. The map loads shortly
 *          after first paint.
 *   mid    average phones / 3G. The map loads later, once the page is idle.
 *   low    low-RAM / 2G / Save-Data. The map waits for a tap, so we never
 *          spend a metered byte uninvited.
 */

const HIGH = {
  loadsByItself: true,
  idleTimeoutMs: 800,
  mapOptions: {},
};

const MID = {
  loadsByItself: true,
  idleTimeoutMs: 2000,
  mapOptions: { fadeDuration: 120, maxTileCacheSize: 40 },
};

const LOW = {
  loadsByItself: false,
  mapOptions: {
    fadeDuration: 0, // no cross-fade: far less compositing on weak GPUs
    maxTileCacheSize: 20, // cap memory on low-RAM devices
    refreshExpiredTiles: false, // no background re-fetches over metered links
  },
};

/** Grade this device and connection. Browser only. */
export function deviceTier() {
  const memoryGb = navigator.deviceMemory || Infinity; // Chromium only
  const cores = navigator.hardwareConcurrency || Infinity;
  const { saveData, effectiveType } = navigator.connection || {};

  if (saveData || effectiveType === 'slow-2g' || effectiveType === '2g') return LOW;
  if (memoryGb <= 2 || cores <= 2) return LOW;
  if (effectiveType === '3g' || memoryGb <= 4 || cores <= 4) return MID;
  return HIGH;
}
