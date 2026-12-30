/** Asking the origin: Tayari's API on its own server. */

import { API_ORIGIN } from '../src/lib/api-origin.js';

const FORWARDED_HEADERS = ['accept', 'accept-language', 'authorization', 'content-type', 'origin'];

// Each new version of the API replaces the running one, and for a second or two
// the server's proxy has nobody to pass a request to. Asking again after these
// waits gets the real answer.
const HANDOVER_WAITS_MS = [1000, 2000];

// How long to wait for an answer. A first assessment of a new place makes seven
// upstream calls (several seconds); the origin itself gives up at 45 s, so
// waiting a little longer than that is never wasted.
const WAIT_MS = 50000;

/** The API's address, unless the API_ORIGIN binding points elsewhere (local testing). */
function originOf(context) {
  return context.env?.API_ORIGIN || API_ORIGIN;
}

function originRequest(request, url) {
  const headers = new Headers({ 'x-tayari-edge': '1' });
  for (const name of FORWARDED_HEADERS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  // The client's real address, as Cloudflare verified it, not whatever the
  // client claimed in its own X-Forwarded-For. The API rate-limits on this.
  const address = request.headers.get('cf-connecting-ip');
  if (address) headers.set('x-forwarded-for', address);

  const hasBody = request.method !== 'GET' && request.method !== 'HEAD';
  return new Request(url, {
    method: request.method,
    headers,
    body: hasBody ? request.body : undefined,
    redirect: 'manual',
  });
}

/** Send a request to the origin once. `path` includes the query. */
export function askOrigin(request, context, path) {
  return fetch(originRequest(request, originOf(context) + path), { signal: AbortSignal.timeout(WAIT_MS) });
}

/** True for the proxy's own 502. The API's ("data feeds are unavailable") is JSON, and final. */
function isHandover(response) {
  return response.status === 502 && !/json/.test(response.headers.get('content-type') || '');
}

/** Read from the origin, asking again while the API is being replaced. Never for writes. */
export async function readOrigin(request, context, path) {
  let response = await askOrigin(request, context, path);
  for (const wait of HANDOVER_WAITS_MS) {
    if (!isHandover(response)) break;
    await new Promise((resolve) => setTimeout(resolve, wait));
    response = await askOrigin(request, context, path);
  }
  return response;
}
