import { EXAMPLE_PLACES } from '../../../src/lib/hazard-meta.js';
import { html, page, searchForm } from '../html.js';
import { areaLink, placeName } from '../places.js';

/** /lite: choose a place. */
export function homePage({ request }) {
  const { city, latitude, longitude } = request.cf || {};
  const title = 'What threatens where you are?';

  return page(
    title,
    html`<h1>${title}</h1>
<p>Tayari checks nine hazards (floods, earthquakes, tsunami, volcanoes, storms, heat, wildfire, drought and landslides) against live data, then tells you what to do. Free, no account needed.</p>
${searchForm()}
${city && latitude && longitude && html`<p><a href="/lite/near">Use my approximate location (${city})</a><br><small>Worked out from your network, so it may be the nearest city rather than your town.</small></p>`}
<h2>Or try</h2>
<ul>${EXAMPLE_PLACES.map((place) => html`<li><a href="${areaLink(place)}">${placeName(place)}</a></li>`)}</ul>`,
    { cache: 'public, max-age=300' }
  );
}
