/**
 * Tayari Lite: the whole warning service as plain HTML, for any phone.
 *
 * The main site is a JavaScript application with a WebGL map. That is right for
 * most people and useless for some of the people Tayari exists for: a Nokia on
 * Symbian, a KaiOS feature phone, Opera Mini squeezing pages through a proxy, a
 * ten-year-old Android stuck on its first browser, anyone paying for every
 * kilobyte. A warning that only reaches modern phones is missing the people
 * least able to recover from a disaster.
 *
 * So these pages are rendered at the edge as HTML 4-era markup: links, GET
 * forms, one small style block, no script anywhere. Each is a few kilobytes and
 * works with JavaScript off, images off and CSS ignored. The data comes through
 * the same edge gateway as the main site, with the same cache, so the lite pages
 * stay up when the API is down exactly as the full site does.
 *
 * Old browsers are sent here automatically (src/features/shell/gate-script.js),
 * and every lite page links to the full version.
 */

import { failurePage } from './api.js';
import { html, page } from './html.js';
import { areaPage } from './pages/area.js';
import { feedbackPage, thanksPage } from './pages/feedback.js';
import { findPage, nearPage } from './pages/find.js';
import { hazardPage } from './pages/hazard.js';
import { homePage } from './pages/home.js';

const PAGES = {
  '/lite': homePage,
  '/lite/find': findPage,
  '/lite/near': nearPage,
  '/lite/area': areaPage,
  '/lite/hazard': hazardPage,
  '/lite/feedback': feedbackPage,
  '/lite/thanks': thanksPage,
};

function notFoundPage() {
  return page('Not found', html`<h1>Page not found</h1><p><a href="/lite">Go to Tayari</a></p>`, { status: 404 });
}

/** Answer a /lite request. */
export async function lite(request, context) {
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    return new Response('Method not allowed', { status: 405 });
  }
  const url = new URL(request.url);
  const show = PAGES[url.pathname.replace(/\/+$/, '')] || notFoundPage;
  try {
    return await show({ request, context, url });
  } catch {
    return failurePage('Tayari', { status: 503 }, url.pathname + url.search);
  }
}
