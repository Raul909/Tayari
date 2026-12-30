// The edge gateway: what it stores, and what it does when the API is away. Run: npm test
import assert from 'node:assert/strict';
import test from 'node:test';

import { handle } from '../edge/gateway.js';

function origin(...answers) {
  const asked = [];
  globalThis.caches = { default: { match: async () => undefined, put: async () => {}, delete: async () => {} } };
  globalThis.fetch = async (request) => {
    asked.push(request.method);
    const [status, type] = answers[Math.min(asked.length, answers.length) - 1];
    return new Response('x', { status, headers: { 'content-type': type } });
  };
  return asked;
}
const ask = (init) => handle(new Request('https://tayari.pages.dev/api/speech/a/0.mp3', init), { waitUntil() {}, env: {} });

test('a request that lands while the API is replaced is asked again', async () => {
  const asked = origin([502, 'text/plain'], [200, 'audio/mpeg']);
  assert.equal((await ask()).status, 200);
  assert.equal(asked.length, 2);
});

test("the API's own 502 is final", async () => {
  const asked = origin([502, 'application/json']);
  assert.equal((await ask()).status, 502);
  assert.equal(asked.length, 1);
});

test('a write is never sent twice', async () => {
  const asked = origin([502, 'text/plain'], [200, 'application/json']);
  assert.equal((await ask({ method: 'POST' })).status, 502);
  assert.equal(asked.length, 1);
});

/** A gateway in front of an API that `api.answer` stands in for, and a clock that can be moved. */
function edge(t) {
  const copies = new Map();
  const api = { asked: [], answer: () => Response.json({}) };
  t.mock.timers.enable({ apis: ['Date'], now: Date.now() });
  globalThis.caches = {
    default: {
      match: async (key) => copies.get(key.url)?.clone(),
      put: async (key, response) => copies.set(key.url, response),
      delete: async (key) => copies.delete(key.url),
    },
  };
  globalThis.fetch = async (request) => {
    api.asked.push(new URL(request.url).pathname + new URL(request.url).search);
    return api.answer();
  };
  const visit = async (path, init) => {
    const background = [];
    const request = new Request(`https://tayari.pages.dev${path}`, init);
    const response = await handle(request, { waitUntil: (work) => background.push(work) });
    await Promise.all(background);
    return { status: response.status, from: response.headers.get('x-tayari-edge'), body: await response.json() };
  };
  return { api, visit, wait: (seconds) => t.mock.timers.tick(seconds * 1000) };
}

const shared = (body) => () =>
  Response.json(body, {
    headers: { 'cache-control': 'public, s-maxage=60, stale-while-revalidate=120, stale-if-error=3600' },
  });

test('an answer is reused while fresh, then refreshed behind the reader', async (t) => {
  const { api, visit, wait } = edge(t);
  api.answer = shared({ version: 1 });
  assert.equal((await visit('/api/basins')).from, 'MISS');
  assert.equal((await visit('/api/basins')).from, 'HIT');
  assert.equal(api.asked.length, 1);

  api.answer = shared({ version: 2 });
  wait(90);
  assert.deepEqual(await visit('/api/basins'), { status: 200, from: 'STALE', body: { version: 1 } });
  assert.deepEqual(await visit('/api/basins'), { status: 200, from: 'HIT', body: { version: 2 } });
});

test('an old answer is better than none when the API is down', async (t) => {
  const { api, visit, wait } = edge(t);
  api.answer = shared({ version: 1 });
  await visit('/api/basins');
  api.answer = () => Promise.reject(new Error('down'));
  wait(1000);
  assert.deepEqual(await visit('/api/basins'), { status: 200, from: 'STALE-IF-ERROR', body: { version: 1 } });
  wait(4000);
  assert.equal((await visit('/api/basins')).status, 503);
});

test('the same spot written differently shares one answer', async (t) => {
  const { api, visit } = edge(t);
  api.answer = shared({});
  await visit('/api/hazards?lat=27.71721&lon=85.324&country_code=NP&name=');
  assert.equal((await visit('/api/hazards?country_code=np&lon=85.32401&lat=27.7172')).from, 'HIT');
  assert.deepEqual(api.asked, ['/api/hazards?country_code=np&lat=27.7172&lon=85.3240']);
});

test('what belongs to one person is never stored', async (t) => {
  const { api, visit } = edge(t);
  api.answer = shared({ name: 'Asha' });
  const signedIn = { headers: { authorization: 'Bearer token' } };
  assert.equal((await visit('/api/user/places', signedIn)).from, 'BYPASS');
  assert.equal((await visit('/api/user/places', signedIn)).from, 'BYPASS');
  api.answer = () => Response.json({}, { headers: { 'cache-control': 'private, no-store' } });
  assert.equal((await visit('/api/alerts/history')).from, 'MISS');
  assert.equal((await visit('/api/alerts/history')).from, 'MISS');
});
