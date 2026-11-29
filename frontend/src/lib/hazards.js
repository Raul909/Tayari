/**
 * Client for the multi-hazard API, plus the presentation constants that go
 * with it.
 *
 * Labels, colours and icons are mirrored from the backend registry rather than
 * fetched, so the first paint has them without waiting on a request. The
 * backend remains the authority: `fetchHazardTypes` returns the canonical list
 * including data sources, and the sources page reads from there so what a user
 * is told about provenance can never drift from what the server actually queries.
 */

import { apiFetch } from '@/lib/http';

export { HAZARD_META, hazardMeta, ONSET_LABELS } from '@/lib/hazard-meta';

const STORAGE_KEY = 'tayari.location';

/**
 * Remember the last place the user looked at.
 *
 * Worth doing beyond convenience: this app is most useful to someone checking
 * the same place repeatedly, and on a slow connection re-entering a location
 * every visit is enough friction to stop them checking at all.
 */
export function saveLocation(location) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(location));
  } catch {
    // Private mode or a full quota — not worth failing over.
  }
}

export function loadLocation() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (typeof parsed?.latitude !== 'number' || typeof parsed?.longitude !== 'number') {
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

export function clearLocation() {
  try {
    window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* nothing to do */
  }
}

async function getJson(path, { signal } = {}) {
  const res = await apiFetch(`${path}`, { signal });
  if (!res.ok) {
    const detail = await res
      .json()
      .then((body) => body?.detail)
      .catch(() => null);
    const error = new Error(detail || `Request failed (${res.status})`);
    error.status = res.status;
    throw error;
  }
  const data = await res.json();
  // Where the answer came from, when it was not a live one. The service worker
  // marks copies it served from this device (public/sw.js); the API marks its
  // own stored fallbacks (backend app/services/snapshots.py). Screens use this
  // to say so instead of presenting old data as new.
  if (data && typeof data === 'object' && !Array.isArray(data)) {
    const device = res.headers.get('x-tayari-offline');
    const server = res.headers.get('x-tayari-snapshot');
    if (device !== null) data.__source = { kind: 'device', savedAt: device || null };
    else if (server) data.__source = { kind: 'server', savedAt: server };
  }
  return data;
}

// The last profile, kept in localStorage as well as by the service worker,
// because older browsers have no service worker and a reload while offline
// should still show something.
const PROFILE_KEY = 'tayari.profile';

function profileKey({ latitude, longitude }) {
  return `${Number(latitude).toFixed(3)},${Number(longitude).toFixed(3)}`;
}

function rememberProfile(target, data) {
  try {
    window.localStorage.setItem(
      PROFILE_KEY,
      JSON.stringify({ key: profileKey(target), savedAt: new Date().toISOString(), data })
    );
  } catch {
    /* storage full or blocked */
  }
}

/** The profile saved on this device for a place, or null. */
export function savedProfile(target) {
  try {
    const stored = JSON.parse(window.localStorage.getItem(PROFILE_KEY) || 'null');
    if (!stored || stored.key !== profileKey(target)) return null;
    return { ...stored.data, __source: { kind: 'device', savedAt: stored.savedAt } };
  } catch {
    return null;
  }
}

/**
 * Turn a coordinate into a place name.
 *
 * Runs in the browser, not on the server, because BigDataCloud's free endpoint
 * is licensed for client-side use only and answers any server-side caller with
 * HTTP 402. That distinction is invisible in local development — a laptop looks
 * like a client — and only shows up in production, which is exactly where it
 * did show up.
 *
 * Purely cosmetic: every hazard score comes from the coordinates, so a failure
 * here costs a label and nothing else.
 */
export async function reverseGeocode(latitude, longitude) {
  try {
    const res = await fetch(
      `https://api.bigdatacloud.net/data/reverse-geocode-client?latitude=${latitude}&longitude=${longitude}&localityLanguage=en`
    );
    if (!res.ok) return null;
    const data = await res.json();
    const name = data.city || data.locality || data.principalSubdivision;
    if (!name) return null;
    return {
      name,
      country: data.countryName || null,
      country_code: (data.countryCode || '').toLowerCase() || null,
      admin1: data.principalSubdivision || null,
    };
  } catch {
    return null;
  }
}

/**
 * The full multi-hazard profile for a coordinate. Offline, or when the network
 * fails outright, the copy saved on this device for the same place is returned
 * instead (marked with `__source`), so the screen still has something true to
 * show.
 */
export async function fetchHazardProfile(target, options = {}) {
  const { latitude, longitude, name, country, country_code } = target;
  const params = new URLSearchParams({ lat: latitude, lon: longitude });
  if (name) params.set('name', name);
  if (country) params.set('country', country);
  if (country_code) params.set('country_code', country_code);
  try {
    const data = await getJson(`/api/hazards?${params}`, options);
    if (!data.__source) rememberProfile(target, data);
    return data;
  } catch (error) {
    if (error?.name === 'AbortError') throw error;
    const saved = savedProfile(target);
    if (saved) return saved;
    throw error;
  }
}

/** An AI advisory for one hazard, in one language, for one kind of reader. */
export function fetchHazardAdvisory(
  hazard,
  { latitude, longitude, name, country, country_code },
  { role = 'general', language = 'en', signal } = {}
) {
  const params = new URLSearchParams({ lat: latitude, lon: longitude, role, language });
  if (name) params.set('name', name);
  if (country) params.set('country', country);
  if (country_code) params.set('country_code', country_code);
  return getJson(`/api/hazards/${hazard}/advisory?${params}`, { signal });
}

/** The hazard catalog, including the data source list shown to the user. */
export function fetchHazardTypes(options = {}) {
  return getJson('/api/hazards/types', options);
}

/** Significant earthquakes and volcanic activity worldwide, for the map. */
export function fetchLiveEvents({ minMagnitude = 4.5, days = 7 } = {}, options = {}) {
  const params = new URLSearchParams({ min_magnitude: minMagnitude, days });
  return getJson(`/api/hazards/events/live?${params}`, options);
}

/**
 * Send an SMS advisory for one hazard at one location.
 *
 * Returns 202 with a queued message — the backend assesses, writes and
 * translates the advisory in the background, because doing it inline would
 * hold the request open for the length of an LLM call.
 */
export async function sendHazardAlert({
  hazard,
  location,
  role = 'general',
  language = 'en',
  phoneNumbers,
  token,
}) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await apiFetch(`/api/alerts/hazard/send`, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      hazard,
      latitude: location.latitude,
      longitude: location.longitude,
      place_name: location.name || null,
      role,
      language,
      phone_numbers: phoneNumbers,
    }),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || `Failed to send alert (${res.status})`);
  return body;
}

/** Search for a place by name. */
export function searchPlaces(query, { count = 8, signal } = {}) {
  const params = new URLSearchParams({ q: query, count });
  return getJson(`/api/places/search?${params}`, { signal });
}

/**
 * Ask the browser where we are.
 *
 * Wrapped rather than used raw so the failure modes come back as readable
 * sentences. "User denied Geolocation" is a fine console message and a poor
 * thing to show someone trying to find out if their valley is about to flood.
 */
export function detectLocation({ timeout = 12000 } = {}) {
  return new Promise((resolve, reject) => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      reject(new Error('This browser cannot share a location. Search for your place instead.'));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) =>
        resolve({
          latitude: Number(position.coords.latitude.toFixed(4)),
          longitude: Number(position.coords.longitude.toFixed(4)),
          accuracy_m: position.coords.accuracy,
        }),
      (error) => {
        const messages = {
          1: 'Location access was blocked. Allow it in your browser settings, or search for your place instead.',
          2: 'Your location could not be determined. Search for your place instead.',
          3: 'Finding your location took too long. Search for your place instead.',
        };
        reject(new Error(messages[error.code] || 'Could not get your location.'));
      },
      { enableHighAccuracy: false, timeout, maximumAge: 5 * 60 * 1000 }
    );
  });
}

/** Format a coordinate pair for display. */
export function formatCoords(latitude, longitude) {
  const ns = latitude >= 0 ? 'N' : 'S';
  const ew = longitude >= 0 ? 'E' : 'W';
  return `${Math.abs(latitude).toFixed(3)}°${ns}, ${Math.abs(longitude).toFixed(3)}°${ew}`;
}

/** A human label for a place, falling back to coordinates. */
export function placeLabel(location) {
  if (!location) return 'Unknown location';
  const parts = [location.name, location.admin1, location.country].filter(Boolean);
  // admin1 duplicating the city name ("Kathmandu, Kathmandu, Nepal") is common
  // in geocoder output and reads as a bug.
  const unique = parts.filter((part, i) => parts.indexOf(part) === i);
  return unique.length ? unique.join(', ') : formatCoords(location.latitude, location.longitude);
}
