/**
 * The weather, river and terrain services behind every forecast.
 *
 * They limit how often one address may ask, and a busy minute would use up the
 * API server's share: hazards would go missing just when many people look. So
 * the API asks through here. Repeat questions are answered from the edge's
 * copies, and a recent copy stands in when a service refuses or is down. Each of
 * Cloudflare's machines keeps its own, so they fill up when the site is busy.
 */

import { findAnswer, keepAnswer, sharedPath } from './answer-store.js';
import { withHeaders } from './response.js';

const HOUR = 3600;
const DAY = 24 * HOUR;

// How long a copy is as good as a new answer, and how long it may stand in for
// one. The API does not show a copy's age, so forecasts stand in only briefly.
const FEEDS = {
  weather: { url: 'https://api.open-meteo.com/v1/forecast', fresh: HOUR / 6, standIn: 3 * HOUR },
  flood: { url: 'https://flood-api.open-meteo.com/v1/flood', fresh: HOUR / 6, standIn: 3 * HOUR },
  archive: { url: 'https://archive-api.open-meteo.com/v1/archive', fresh: DAY, standIn: 7 * DAY },
  elevation: { url: 'https://api.open-meteo.com/v1/elevation', fresh: 30 * DAY, standIn: 30 * DAY },
  geocode: { url: 'https://geocoding-api.open-meteo.com/v1/search', fresh: 7 * DAY, standIn: 7 * DAY },
};

// Five years of daily weather can take a while.
const WAIT_MS = 50000;

/** Serve /feeds/<name>?<the service's own query>. `context` is the Pages Functions context. */
export async function handleFeed(request, context) {
  const url = new URL(request.url);
  const name = url.pathname.replace(/^\/feeds\//, '');
  const feed = Object.hasOwn(FEEDS, name) && FEEDS[name];
  if (!feed || request.method !== 'GET') return problem(404, 'No such feed');

  const key = new Request(new URL(sharedPath(url), url));
  const copy = await findAnswer(key);
  if (copy?.isFresh) return copy.respond('HIT');

  const response = await ask(feed, url.search);
  if (response?.ok) {
    const answer = withHeaders(response, {
      'cache-control': `public, max-age=0, s-maxage=${feed.fresh}, stale-if-error=${feed.standIn}`,
      'x-tayari-edge': 'MISS',
    });
    context.waitUntil(keepAnswer(key, answer).catch(() => {}));
    return answer;
  }
  if (copy?.isBackup) return copy.respond('STALE-IF-ERROR');
  return response ?? problem(502, 'The service did not answer');
}

function ask(feed, query) {
  return fetch(feed.url + query, {
    headers: { 'user-agent': 'Tayari (+https://tayari.pages.dev)' },
    signal: AbortSignal.timeout(WAIT_MS),
  }).catch(() => null);
}

function problem(status, detail) {
  return Response.json({ detail }, { status, headers: { 'cache-control': 'no-store' } });
}
