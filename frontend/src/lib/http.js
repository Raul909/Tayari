/**
 * How the web app reaches the API.
 *
 * In production the API is called on this site's own origin: `/api/*` is served
 * by the edge gateway (edge/gateway.js), which caches answers at Cloudflare and
 * keeps serving recent ones if the origin server is down. Same-origin also
 * means no CORS preflight, which is a whole extra round trip per POST on a slow
 * mobile network.
 *
 * The gateway must never become the reason Tayari is down, though. It runs on
 * Cloudflare's free plan, which has a daily request allowance; past it, or in
 * any other failure of the gateway itself, `apiFetch` goes straight to the
 * origin instead. A failure *of the origin* reported by the gateway (it marks
 * those with an `x-tayari-edge` header) is not retried: it is down either way.
 *
 * In development NEXT_PUBLIC_API_URL points at the local backend and the
 * fallback never applies.
 */

import { API_ORIGIN } from './api-origin.js';

export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

function gatewayFailed(response) {
  return response.status >= 429 && !response.headers.has('x-tayari-edge');
}

/** fetch() for API paths ("/api/..."), with a direct-to-origin fallback. */
async function apiFetch(path, init) {
  if (API_BASE !== '') return fetch(`${API_BASE}${path}`, init);
  try {
    const response = await fetch(path, init);
    if (!gatewayFailed(response)) return response;
  } catch (error) {
    if (error?.name === 'AbortError') throw error;
  }
  return fetch(`${API_ORIGIN}${path}`, init);
}

/** What to tell the reader about a request the API refused. */
async function errorMessage(response) {
  const body = await response.json().catch(() => null);
  // A list is the API naming each field that failed validation.
  if (Array.isArray(body?.detail)) return 'Check the details you entered.';
  // `error` is how the API's rate limiter answers.
  return body?.detail || body?.error || `Request failed (${response.status})`;
}

/**
 * Call the API and return the response, or throw an Error that carries the
 * server's own message and `status`.
 *
 * `body` is sent as JSON, unless it is a FormData. `token` signs the request in.
 */
export async function apiRequest(path, { method = 'GET', body, token, signal } = {}) {
  const headers = {};
  const isForm = typeof FormData !== 'undefined' && body instanceof FormData;
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await apiFetch(path, {
    method,
    headers,
    body: body === undefined || isForm ? body : JSON.stringify(body),
    signal,
  });
  if (!response.ok) {
    const error = new Error(await errorMessage(response));
    error.status = response.status;
    throw error;
  }
  return response;
}

/** `apiRequest`, returning the JSON answer (null for "204 No Content"). */
export async function apiJson(path, options) {
  const response = await apiRequest(path, options);
  return response.status === 204 ? null : response.json();
}

/** Absolute URL for a file the API serves, such as a report photo. */
export function assetUrl(path) {
  if (!path) return null;
  return path.startsWith('http') ? path : `${API_BASE}${path}`;
}
