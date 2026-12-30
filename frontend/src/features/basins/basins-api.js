/** The eight calibrated river basins (backend/app/routers/forecasts.py and chat.py). */

import { apiJson } from '@/lib/http';
import { queryString } from '@/lib/text';

/** Every basin with its current risk. */
export const fetchBasins = () => apiJson('/api/basins');

/** One basin in full: { basin, discharge, risk, impact, advisory }. */
export function fetchForecast(basinId, { role, language }) {
  return apiJson(`/api/forecasts/${basinId}?${queryString({ role, language })}`);
}

/** Ask about a basin's advisory. Answers { reply, messages_remaining }. */
export function askAboutBasin(basinId, { message, role, language, earlier, userId }) {
  return apiJson(`/api/chat/${basinId}`, {
    method: 'POST',
    body: { message, role, language, session_messages: earlier, user_id: userId ?? null },
  });
}
