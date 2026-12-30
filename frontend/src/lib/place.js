/**
 * What a place is, everywhere in Tayari: a coordinate, plus whatever names are
 * known for it.
 *
 *   { latitude, longitude, name?, admin1?, country?, country_code? }
 *
 * Plain functions with relative imports, because the edge pages use them too.
 */

/** Four decimals, about 11 m: the precision the API keys its caches on. */
const round = (degrees) => Math.round(Number(degrees) * 1e4) / 1e4;

/** The same spot always has the same id. Matches the API's place status ids. */
export function placeId(place) {
  return `${round(place.latitude)},${round(place.longitude)}`;
}

export function samePlace(a, b) {
  return Boolean(a && b) && placeId(a) === placeId(b);
}

/** A place as query parameters, with any `extra` ones the endpoint takes. */
export function placeQuery(place, extra = {}) {
  return {
    lat: place.latitude,
    lon: place.longitude,
    ...extra,
    name: place.name,
    country: place.country,
    country_code: place.country_code,
  };
}

/** The place in a link's `?lat=&lon=&name=`, or null when it does not hold one. */
export function placeFromQuery(params) {
  if (!params.has('lat') || !params.has('lon')) return null;
  const latitude = Number(params.get('lat'));
  const longitude = Number(params.get('lon'));
  // Written so that NaN fails too.
  if (!(Math.abs(latitude) <= 90 && Math.abs(longitude) <= 180)) return null;
  return {
    latitude,
    longitude,
    name: params.get('name') || undefined,
    country: params.get('country') || undefined,
    country_code: params.get('country_code')?.toLowerCase() || undefined,
  };
}

/** A place as the JSON body the API expects. */
export function placeBody(place) {
  return {
    latitude: place.latitude,
    longitude: place.longitude,
    name: place.name || null,
    country: place.country || null,
    country_code: place.country_code ? String(place.country_code).slice(0, 2) : null,
  };
}

/** The body for a place being saved: rounded, and never without a name. */
export function savedPlaceBody(place) {
  const latitude = round(place.latitude);
  const longitude = round(place.longitude);
  return { ...placeBody(place), latitude, longitude, name: place.name || `${latitude}, ${longitude}` };
}

function formatCoords(latitude, longitude) {
  const ns = latitude >= 0 ? 'N' : 'S';
  const ew = longitude >= 0 ? 'E' : 'W';
  return `${Math.abs(latitude).toFixed(3)}°${ns}, ${Math.abs(longitude).toFixed(3)}°${ew}`;
}

/** A human label for a place, falling back to coordinates. */
export function placeLabel(place) {
  if (!place) return 'Unknown location';
  // A set, because geocoders often repeat the city as its own region
  // ("Kathmandu, Kathmandu, Nepal"), which reads as a bug.
  const names = new Set([place.name, place.admin1, place.country].filter(Boolean));
  return names.size ? [...names].join(', ') : formatCoords(place.latitude, place.longitude);
}
