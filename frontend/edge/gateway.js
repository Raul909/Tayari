/**
 * Tayari's edge gateway: the API, served from Cloudflare in front of the origin.
 *
 * The origin is Tayari's API on its own Coolify server, next to its own
 * Postgres. It is always on, but it is one machine shared with other apps, and
 * traffic to a warning service is the opposite of even: it arrives all at once,
 * from one place, when something happens there. So the gateway's job is to make
 * sure most requests never reach the origin at all, and that the ones that must
 * can survive it being slow, restarting or briefly unreachable.
 *
 *   fresh   inside s-maxage: answered from the edge, the origin never hears of it.
 *   stale   inside stale-while-revalidate: answered from the edge at once, and
 *           refreshed in the background so the next reader gets new data.
 *   error   the origin is down or slower than BACKUP_WAIT_MS, and we hold a
 *           copy inside stale-if-error: that copy is served, marked as stale.
 *
 * Anything the origin does not mark `public` (accounts, alert history) passes
 * straight through.
 *
 * Being on the same origin as the web app has a second payoff on bad networks:
 * no CORS preflight, so a POST costs one round trip instead of two, and browsers
 * too old to speak CORS can still use the API.
 */

import { findAnswer, forgetAnswer, keepAnswer, sharedPath } from './answer-store.js';
import { askOrigin, readOrigin } from './origin.js';
import { withHeaders } from './response.js';

// How long to wait for the origin when a copy is on hand. Long enough for a
// normal answer on a slow upstream, short enough that a reader holding a usable
// copy is not kept waiting on a struggling server.
const BACKUP_WAIT_MS = 6000;

// Writes that change the shared list of community reports.
const REPORT_WRITE = /^\/api\/reports(\/|$)/;

/**
 * Serve one API request. `context` is the Pages Functions context: its
 * `waitUntil` lets background work outlive the response.
 */
export function handle(request, context) {
  const isSharedRead = request.method === 'GET' && !request.headers.has('authorization');
  return isSharedRead ? readShared(request, context) : passThrough(request, context);
}

/** Writes and signed-in reads: always the origin, once, and never stored. */
async function passThrough(request, context) {
  const url = new URL(request.url);
  try {
    const response = await askOrigin(request, context, url.pathname + url.search);
    if (response.ok && REPORT_WRITE.test(url.pathname)) {
      // Drop the shared list, so whoever just posted sees their report on the
      // refresh that follows.
      context.waitUntil(forgetAnswer(new Request(new URL('/api/reports', url))));
    }
    return withHeaders(response, { 'x-tayari-edge': 'BYPASS' });
  } catch {
    return unavailable('The Tayari server is not responding. Please try again in a minute.');
  }
}

/** Reads that are the same for everyone: from the edge when it can, else the origin. */
async function readShared(request, context) {
  const url = new URL(request.url);
  const path = sharedPath(url);
  const key = new Request(new URL(path, url));

  const fetchNew = async () => {
    const response = await readOrigin(request, context, path);
    context.waitUntil(keepAnswer(key, response).catch(() => {}));
    return response;
  };

  const answer = await findAnswer(key);
  if (answer?.isFresh) return answer.respond('HIT');
  if (answer?.isUsable) {
    context.waitUntil(fetchNew().catch(() => {}));
    return answer.respond('STALE');
  }
  if (answer?.isBackup) return newOrBackup(fetchNew(), answer, context);

  try {
    return withHeaders(await fetchNew(), { 'x-tayari-edge': 'MISS' });
  } catch {
    return unavailable(
      'The Tayari server is unreachable and there is no recent copy of this answer. Please try again in a minute.'
    );
  }
}

/**
 * The copy is too old to serve without asking, but if the origin is down or slow
 * it beats a spinner. The request still finishes in the background, to refill
 * the store.
 */
async function newOrBackup(request, answer, context) {
  const settled = request.catch(() => null);
  const timer = new Promise((resolve) => setTimeout(() => resolve(null), BACKUP_WAIT_MS));
  const response = await Promise.race([settled, timer]);
  if (response && response.status < 500) return withHeaders(response, { 'x-tayari-edge': 'REVALIDATED' });
  context.waitUntil(settled);
  return answer.respond('STALE-IF-ERROR');
}

function unavailable(message) {
  return Response.json(
    { detail: message },
    { status: 503, headers: { 'cache-control': 'no-store', 'retry-after': '30', 'x-tayari-edge': 'ERROR' } }
  );
}
