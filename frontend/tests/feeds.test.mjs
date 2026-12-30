// The data feeds: what is asked of the services, and what stands in when they refuse. Run: npm test
import assert from 'node:assert/strict';
import test from 'node:test';

import { handleFeed } from '../edge/feeds.js';

const HOUR = 3600;

/** The edge in front of a service that `service.answer` stands in for, and a clock that can be moved. */
function edge(t) {
  const copies = new Map();
  const service = { asked: [], answer: () => Response.json({ rain: 1 }) };
  t.mock.timers.enable({ apis: ['Date'], now: Date.now() });
  globalThis.caches = {
    default: {
      match: async (key) => copies.get(key.url)?.clone(),
      put: async (key, response) => copies.set(key.url, response),
    },
  };
  globalThis.fetch = async (url) => {
    service.asked.push(url);
    return service.answer();
  };
  const read = async (path, init) => {
    const background = [];
    const request = new Request(`https://tayari.pages.dev/feeds/${path}`, init);
    const response = await handleFeed(request, { waitUntil: (work) => background.push(work) });
    await Promise.all(background);
    return { status: response.status, from: response.headers.get('x-tayari-edge'), body: await response.json() };
  };
  return { service, read, wait: (seconds) => t.mock.timers.tick(seconds * 1000) };
}

const refuse = () => Response.json({ error: true, reason: 'Minutely API request limit exceeded.' }, { status: 429 });

test('a feed is asked with the query it was given', async (t) => {
  const { service, read } = edge(t);
  assert.deepEqual(await read('weather?latitude=1.5&longitude=36'), { status: 200, from: 'MISS', body: { rain: 1 } });
  assert.deepEqual(service.asked, ['https://api.open-meteo.com/v1/forecast?latitude=1.5&longitude=36']);
});

test('the same question is not asked twice while the answer is fresh', async (t) => {
  const { service, read, wait } = edge(t);
  await read('weather?latitude=1&longitude=36');
  assert.equal((await read('weather?longitude=36&latitude=1')).from, 'HIT');
  wait(HOUR);
  assert.equal((await read('weather?latitude=1&longitude=36')).from, 'MISS');
  assert.equal(service.asked.length, 2);
});

test('a recent copy stands in when the service refuses, an old one does not', async (t) => {
  const { service, read, wait } = edge(t);
  await read('weather?latitude=1');
  service.answer = refuse;
  wait(2 * HOUR);
  assert.deepEqual(await read('weather?latitude=1'), { status: 200, from: 'STALE-IF-ERROR', body: { rain: 1 } });
  wait(2 * HOUR);
  assert.equal((await read('weather?latitude=1')).status, 429);
});

test('a refusal is passed on and never kept', async (t) => {
  const { service, read } = edge(t);
  service.answer = refuse;
  assert.equal((await read('flood?latitude=1')).status, 429);
  service.answer = () => Response.json({ rain: 2 });
  assert.equal((await read('flood?latitude=1')).status, 200);
});

test('a service that does not answer is a 502', async (t) => {
  const { service, read } = edge(t);
  service.answer = () => {
    throw new TypeError('network');
  };
  assert.equal((await read('elevation?latitude=1')).status, 502);
});

test('nothing else can be reached through it', async (t) => {
  const { service, read } = edge(t);
  for (const path of ['', 'constructor', 'weather/../x', 'https://example.com']) assert.equal((await read(path)).status, 404);
  assert.equal((await read('weather', { method: 'POST' })).status, 404);
  assert.equal(service.asked.length, 0);
});
