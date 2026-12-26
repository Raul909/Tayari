// The edge gateway while the API is being replaced. Run: npm test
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
