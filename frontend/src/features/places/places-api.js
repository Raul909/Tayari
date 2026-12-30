/** Finding places and what the API knows about them. */

import { apiJson } from '@/lib/http';
import { placeBody } from '@/lib/place';
import { queryString } from '@/lib/text';

/** Search for a place by name. */
export function searchPlaces(name, count = 6) {
  return apiJson(`/api/places/search?${queryString({ q: name, count })}`);
}

/** The current risk level of each place: [{ id, level }]. */
export function fetchPlaceLevels(places) {
  return apiJson('/api/places/status', { method: 'POST', body: { places: places.map(placeBody) } });
}

/** The nearest ground that is safe from a flood or a tsunami. */
export function fetchHighGround({ latitude, longitude }, hazard) {
  const query = queryString({
    lat: Number(latitude).toFixed(4),
    lon: Number(longitude).toFixed(4),
    hazard,
  });
  return apiJson(`/api/places/high-ground?${query}`);
}

/**
 * Turn a coordinate into a place name: { name, admin1, country, country_code },
 * or null.
 *
 * Runs in the browser, not on the server, because BigDataCloud's free endpoint
 * is licensed for client-side use only and answers any server-side caller with
 * HTTP 402. That distinction is invisible in local development, where a laptop
 * looks like a client, and only shows up in production.
 *
 * Purely cosmetic: every hazard score comes from the coordinates, so a failure
 * here costs a label and nothing else.
 */
export async function reverseGeocode({ latitude, longitude }) {
  try {
    const query = queryString({ latitude, longitude, localityLanguage: 'en' });
    const response = await fetch(`https://api.bigdatacloud.net/data/reverse-geocode-client?${query}`);
    if (!response.ok) return null;
    const data = await response.json();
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
