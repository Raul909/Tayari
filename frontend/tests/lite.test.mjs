// The text-only pages at /lite. Run: npm test
import assert from 'node:assert/strict';
import test from 'node:test';

import { html } from '../edge/lite/html.js';
import { lite } from '../edge/lite/index.js';

const PROFILE = {
  overall_risk: 'HIGH',
  headline: 'River <rising>',
  generated_at: '2026-11-29T04:05:00Z',
  hazards: [
    { hazard: 'flood', onset: 'hours', risk_level: 'HIGH', susceptibility: 0.9, headline: 'Leave "now"' },
  ],
  screened_out: ['tsunami'],
};

async function visit(path, { status = 200, body = PROFILE } = {}) {
  globalThis.caches = { default: { match: async () => undefined, put: async () => {} } };
  globalThis.fetch = async () => Response.json(body, { status });
  const request = new Request(`https://tayari.pages.dev${path}`);
  const response = await lite(request, { waitUntil() {} });
  return { status: response.status, location: response.headers.get('location'), text: await response.text() };
}

test('values are escaped, markup is kept, and absent values leave nothing', () => {
  const item = html`<li>${'<script>'} & ${'"'}</li>`;
  assert.equal(String(html`<ul>${[item, item]}${null}${false}${0}</ul>`), `<ul>${String(item).repeat(2)}0</ul>`);
  assert.equal(String(item), '<li>&lt;script&gt; & &quot;</li>');
});

test('a place shows its hazards, with nothing from the data or the link running as markup', async () => {
  const { status, text } = await visit('/lite/area?lat=27.7&lon=85.3&name=%3Cimg%20src%3Dx%3E&country=Nepal');
  assert.equal(status, 200);
  assert.ok(text.includes('<h1>&lt;img src=x&gt;, Nepal</h1>'));
  assert.ok(text.includes('River &lt;rising&gt;'));
  assert.ok(text.includes('Checked 29 Nov 2026, 04:05 UTC.'));
  assert.ok(!/<script|<img/.test(text));
});

test('a link without a usable place goes back to the start', async () => {
  for (const query of ['', '?lat=91&lon=0', '?lat=abc&lon=0']) {
    const { status, location } = await visit(`/lite/area${query}`);
    assert.equal(status, 302);
    assert.equal(location, 'https://tayari.pages.dev/lite');
  }
});

test('when the API is busy the page says so and links to itself', async () => {
  const { status, text } = await visit('/lite/area?lat=27.7&lon=85.3', { status: 503, body: {} });
  assert.equal(status, 503);
  assert.ok(text.includes('<a href="/lite/area?lat=27.7&amp;lon=85.3">Try again</a>'));
});
