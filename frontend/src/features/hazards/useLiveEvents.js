import { useEffect, useState } from 'react';
import { fetchLiveEvents } from './hazards-api';

/**
 * This week's earthquakes and erupting volcanoes, worldwide:
 * { earthquakes, volcanoes, unavailable, generated_at }, or null without them.
 */
export function useLiveEvents() {
  const [events, setEvents] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetchLiveEvents()
      .then((data) => !cancelled && setEvents(data))
      .catch(() => {
        /* the screens that show them do without */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return events;
}
