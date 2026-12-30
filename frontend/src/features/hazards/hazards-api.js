/** The multi-hazard API: profiles, advisories, the hazard list and live events. */

import { apiJson, apiRequest } from '@/lib/http';
import { placeQuery } from '@/lib/place';
import { queryString } from '@/lib/text';
import { readStored, writeStored } from '@/lib/storage';

/**
 * Where an answer came from, when it was not a live one: { kind, savedAt }.
 *
 * The service worker marks copies it served from this device (public/sw.js);
 * the API marks its own stored fallbacks (backend app/services/snapshots.py).
 * Screens say so instead of presenting old data as new.
 */
function sourceOf(response) {
  const device = response.headers.get('x-tayari-offline');
  if (device !== null) return { kind: 'device', savedAt: device || null };
  const server = response.headers.get('x-tayari-snapshot');
  return server ? { kind: 'server', savedAt: server } : null;
}

// The last profile, kept in localStorage as well as by the service worker,
// because older browsers have no service worker and a reload while offline
// should still show something.
const PROFILE_KEY = 'tayari.profile';

const profileKey = (place) => `${Number(place.latitude).toFixed(3)},${Number(place.longitude).toFixed(3)}`;

function rememberProfile(place, data) {
  writeStored(PROFILE_KEY, { key: profileKey(place), savedAt: new Date().toISOString(), data });
}

/** The profile saved on this device for a place, or null. */
function rememberedProfile(place) {
  const saved = readStored(PROFILE_KEY);
  if (saved?.key !== profileKey(place)) return null;
  return { ...saved.data, source: { kind: 'device', savedAt: saved.savedAt } };
}

/**
 * The full multi-hazard profile for a coordinate.
 *
 * `source` is null for a live answer. Offline, or when the network fails
 * outright, the copy saved on this device for the same place is returned
 * instead, so the screen still has something true to show.
 */
export async function fetchHazardProfile(place) {
  try {
    const response = await apiRequest(`/api/hazards?${queryString(placeQuery(place))}`);
    const data = await response.json();
    const source = sourceOf(response);
    if (!source) rememberProfile(place, data);
    return { ...data, source };
  } catch (error) {
    const saved = rememberedProfile(place);
    if (saved) return saved;
    throw error;
  }
}

/** An advisory for one hazard, in one language, for one kind of reader. */
export function fetchHazardAdvisory(hazard, place, { role, language, signal }) {
  const query = queryString(placeQuery(place, { role, language }));
  return apiJson(`/api/hazards/${hazard}/advisory?${query}`, { signal });
}

/** The hazards Tayari watches, with their descriptions and data sources. */
export async function fetchHazardTypes() {
  const { hazards } = await apiJson('/api/hazards/types');
  return hazards || [];
}

/** This week's significant earthquakes and erupting volcanoes, worldwide. */
export function fetchLiveEvents() {
  return apiJson(`/api/hazards/events/live?${queryString({ min_magnitude: 4.5, days: 7 })}`);
}
