/** Sending advisories by SMS (backend/app/routers/alerts.py). */

import { currentToken } from '@/features/account/session';
import { apiJson } from '@/lib/http';

/** Text an advisory to phones. Works signed out; signed in, it is sent as that account. */
export function sendHazardAlert({ hazard, place, role, language, phoneNumbers }) {
  return apiJson('/api/alerts/hazard/send', {
    method: 'POST',
    token: currentToken(),
    body: {
      hazard,
      latitude: place.latitude,
      longitude: place.longitude,
      place_name: place.name || null,
      role,
      language,
      phone_numbers: phoneNumbers,
    },
  });
}

export const fetchAlertHistory = () => apiJson('/api/alerts/history');
