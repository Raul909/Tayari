/** Asking the API, and what to show when it cannot answer. */

import { plural } from '../../src/lib/text.js';
import { handle } from '../gateway.js';
import { html, page } from './html.js';

const BUSY_STATUSES = [502, 503, 504];

/**
 * Call the API through the edge gateway, without leaving this worker.
 *
 *   ok, status, data   the answer
 *   staleMinutes       the age of a copy served because the API is down, else null
 */
export async function callApi({ request, context }, path) {
  const response = await handle(new Request(new URL(path, request.url), { headers: request.headers }), context);
  const data = await response.json().catch(() => null);
  const stale = response.headers.get('x-tayari-edge') === 'STALE-IF-ERROR';
  const minutes = Math.round(Number(response.headers.get('age')) / 60);
  return {
    ok: response.ok && data !== null,
    status: response.status,
    data,
    staleMinutes: stale ? Math.max(1, minutes) : null,
  };
}

/** Says so when an answer is an old copy. */
export function staleNote({ staleMinutes }) {
  return (
    staleMinutes &&
    html`<p class="box warn">The live service is not responding, so this is the last answer Tayari saved, from about ${plural(staleMinutes, 'minute')} ago.</p>`
  );
}

/** The page shown when the API could not answer, with a link to ask again. */
export function failurePage(title, { status, data }, retryLink) {
  const busy = BUSY_STATUSES.includes(status);
  const message = busy
    ? 'The Tayari server is waking up or busy. This can take up to a minute on the first visit.'
    : data?.detail || 'Something went wrong.';
  return page(
    title,
    html`<h1>${title}</h1><p>${message}</p><p><a href="${retryLink}">Try again</a></p>`,
    { status: busy ? 503 : 200 }
  );
}
