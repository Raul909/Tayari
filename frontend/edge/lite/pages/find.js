import { queryString } from '../../../src/lib/text.js';
import { callApi, failurePage } from '../api.js';
import { html, page, redirect, searchForm } from '../html.js';
import { areaLink } from '../places.js';

const MIN_QUERY_LENGTH = 2;

/** /lite/find?q=…: the places that match a name. */
export async function findPage(visit) {
  const name = (visit.url.searchParams.get('q') || '').trim();
  if (name.length < MIN_QUERY_LENGTH) {
    return page('Find a place', html`<h1>Find a place</h1><p>Type at least two letters.</p>${searchForm(name)}`);
  }

  const result = await callApi(visit, `/api/places/search?${queryString({ q: name, count: 8 })}`);
  if (!result.ok) return failurePage('Find a place', result, `/lite/find?${queryString({ q: name })}`);
  if (!result.data.length) {
    return page(
      'No places found',
      html`<h1>No places found</h1><p>Nothing matched “${name}”. Check the spelling, or try a larger town nearby.</p>${searchForm(name)}`
    );
  }
  return page(
    'Choose your place',
    html`<h1>Choose your place</h1><ul>${result.data.map(placeItem)}</ul>${searchForm(name)}`
  );
}

function placeItem(place) {
  const region = [place.admin1, place.country].filter(Boolean).join(', ');
  return html`<li><a href="${areaLink(place)}">${place.name}</a>${region && html` <small>${region}</small>`}</li>`;
}

/** /lite/near: the place Cloudflare worked out from the visitor's network. */
export function nearPage({ request }) {
  const { latitude, longitude, city, country } = request.cf || {};
  if (!latitude || !longitude) return redirect(request, '/lite');
  const place = {
    latitude: Number(latitude).toFixed(4),
    longitude: Number(longitude).toFixed(4),
    name: city,
    country,
    country_code: country?.toLowerCase(),
  };
  return redirect(request, areaLink(place));
}
