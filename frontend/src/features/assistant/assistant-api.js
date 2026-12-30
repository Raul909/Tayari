/**
 * Asking about a place (backend/app/routers/assistant.py).
 *
 * `callApi` comes from `useApi`, which signs the request in when someone is.
 */

import { placeBody } from '@/lib/place';

const ENDPOINT = '/api/assistant';
const MEMORY = '/api/assistant/memory';

const onlyWords = ({ role, content }) => ({ role, content });

/** The answer to `message`: { reply, ... }. `earlier` is what was said before it. */
export function ask(callApi, { place, message, earlier }) {
  const { name, ...where } = placeBody(place);
  return callApi(ENDPOINT, {
    method: 'POST',
    body: { ...where, place_name: name, message, session_messages: earlier.map(onlyWords) },
  });
}

/** Everything the account's assistant remembers, for every place. */
export const fetchMemory = (callApi) => callApi(MEMORY);

export const forgetMemory = (callApi) => callApi(MEMORY, { method: 'DELETE' });

/** Hand a conversation held as a guest over to the account. */
export function importMemory(callApi, place, turns) {
  return callApi(`${MEMORY}/import`, {
    method: 'POST',
    body: { messages: turns.map(onlyWords), latitude: place.latitude, longitude: place.longitude },
  });
}
