/** Places in the links between the text-only pages. */

import { placeQuery } from '../../src/lib/place.js';
import { queryString } from '../../src/lib/text.js';

export function placeName({ name, country, latitude, longitude }) {
  const names = [name, country].filter(Boolean).join(', ');
  return names || `${Number(latitude).toFixed(3)}, ${Number(longitude).toFixed(3)}`;
}

/** The page listing a place's hazards. */
export function areaLink(place) {
  return `/lite/area?${queryString(placeQuery(place))}`;
}

/** The page about one hazard at a place, with any other choices made there. */
export function hazardLink(hazard, place, choices) {
  return `/lite/hazard?${queryString({ h: hazard, ...placeQuery(place, choices) })}`;
}
