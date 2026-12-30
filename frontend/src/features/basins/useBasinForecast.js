import { useEffect, useState } from 'react';
import { useToast } from '@/components/Toast';
import { fetchForecast } from './basins-api';

/**
 * The full forecast for a basin, with its advisory written for `role` in
 * `language`. Asked for again when any of them changes; the previous forecast
 * stays up until the new one arrives.
 */
export function useBasinForecast(basin, { role, language }) {
  const { notify } = useToast();
  const [forecast, setForecast] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!basin) return undefined;
    let cancelled = false;
    async function load() {
      setLoading(true);
      try {
        const answer = await fetchForecast(basin.id, { role, language });
        if (!cancelled) setForecast(answer);
      } catch {
        if (cancelled) return;
        notify({
          type: 'error',
          title: 'Forecast unavailable',
          message: `Could not load the forecast for ${basin.name}.`,
        });
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [basin, role, language, notify]);

  return { forecast, loading };
}
