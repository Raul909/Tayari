/**
 * The edge's copies of the API's answers.
 *
 * The origin decides every route's lifetimes in its Cache-Control header
 * (backend/app/main.py `_CACHE_POLICY`). A copy is kept for the longest of them,
 * with the lifetimes written beside it so a later reader knows how old is too old.
 */

import { withHeaders } from './response.js';

const HAZARD_PATH = /^\/api\/hazards(\/[a-z_]+\/advisory)?$/;

const STORED_AT = 'x-edge-stored-at';
const CLIENT_CACHE_CONTROL = 'x-edge-client-cache-control';
const FRESH = 'x-edge-fresh';
const REVALIDATE = 'x-edge-swr';
const IF_ERROR = 'x-edge-sie';

/** The path and query with equivalent requests written the same way, so they share one copy. */
export function sharedPath(url) {
  const isHazard = HAZARD_PATH.test(url.pathname);
  const params = [...url.searchParams]
    .filter(([, value]) => value !== '')
    .map(([name, value]) => [name, sharedValue(name, value, isHazard)])
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
  const query = new URLSearchParams(params).toString();
  return url.pathname + (query && `?${query}`);
}

function sharedValue(name, value, isHazard) {
  if (name === 'country_code') return value.toLowerCase();
  // Coordinates to 4 decimals (~11 m), the precision the API itself keys its
  // caches on. A GPS fix and a search result for the same street then share one
  // copy instead of each costing a full assessment.
  if (isHazard && (name === 'lat' || name === 'lon') && Number.isFinite(Number(value))) {
    return Number(value).toFixed(4);
  }
  return value;
}

/** The lifetimes in a Cache-Control header, in seconds; null when the answer is not for sharing. */
function sharedLifetimes(header) {
  const directives = (header || '').toLowerCase();
  if (!directives.includes('public') || /no-store|private/.test(directives)) return null;
  const seconds = (name) => Number(directives.match(new RegExp(`${name}=(\\d+)`))?.[1] || 0);
  const fresh = seconds('s-maxage');
  if (!fresh) return null;
  return { fresh, revalidate: seconds('stale-while-revalidate'), ifError: seconds('stale-if-error') };
}

/** Keep a copy of an answer, if the origin says it may be shared. The answer itself stays readable. */
export async function keepAnswer(key, response) {
  const lifetimes = response.status === 200 && sharedLifetimes(response.headers.get('cache-control'));
  if (!lifetimes) return;
  const { fresh, revalidate, ifError } = lifetimes;
  await caches.default.put(
    key,
    withHeaders(response.clone(), {
      'cache-control': `public, max-age=${fresh + Math.max(revalidate, ifError)}`,
      [CLIENT_CACHE_CONTROL]: response.headers.get('cache-control'),
      [STORED_AT]: String(Date.now()),
      [FRESH]: String(fresh),
      [REVALIDATE]: String(revalidate),
      [IF_ERROR]: String(ifError),
      'set-cookie': null,
      // The origin varies on Origin; the key is already normalised, and a Vary
      // the cache would honour could split one answer into many copies.
      vary: null,
    })
  );
}

/**
 * The stored answer for a key, or null.
 *
 *   isFresh        young enough to use without asking the origin
 *   isUsable       may be used while a new one is fetched
 *   isBackup       may be used only if the origin does not answer
 *   respond(state) the answer, with `state` in its x-tayari-edge header
 */
export async function findAnswer(key) {
  const stored = await caches.default.match(key);
  if (!stored) return null;

  const seconds = (name) => Number(stored.headers.get(name));
  const age = Math.floor((Date.now() - seconds(STORED_AT)) / 1000);
  const staleness = age - seconds(FRESH);
  return {
    isFresh: staleness <= 0,
    isUsable: staleness <= seconds(REVALIDATE),
    isBackup: staleness <= seconds(IF_ERROR),
    respond: (state) =>
      withHeaders(stored, {
        'cache-control': stored.headers.get(CLIENT_CACHE_CONTROL) || 'no-cache',
        [CLIENT_CACHE_CONTROL]: null,
        [STORED_AT]: null,
        [FRESH]: null,
        [REVALIDATE]: null,
        [IF_ERROR]: null,
        age: String(age),
        'x-tayari-edge': state,
      }),
  };
}

export function forgetAnswer(key) {
  return caches.default.delete(key);
}
