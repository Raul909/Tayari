import { useCallback, useState } from 'react';
import { useToast } from '@/components/Toast';
import { useLatestRequest } from '@/hooks/useLatestRequest';
import { minutesSince } from '@/lib/time';
import { saveLastPlace } from '@/features/places/last-place';
import { reverseGeocode } from '@/features/places/places-api';
import { fetchHazardProfile } from './hazards-api';

/**
 * The place being looked at and its hazard profile.
 *
 *   place       what was chosen, with its name filled in once known
 *   profile     the assessment, or null while there is none for this place
 *   minutesOld  its age when it arrived. A fresh answer is seconds old; one the
 *               edge gateway kept from before an outage can be hours old, and
 *               the reader needs to know that before acting on it.
 *   choose      look at another place
 *   retry       ask again about the same one
 */
export function useHazardProfile() {
  const [place, setPlace] = useState(null);
  const [assessment, setAssessment] = useState({ profile: null, minutesOld: 0 });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const startRequest = useLatestRequest();
  const { notify } = useToast();

  const assess = useCallback(
    async (target) => {
      const isLatest = startRequest();
      setLoading(true);
      setError(null);
      try {
        // The name is only a label, so it is looked up alongside the assessment
        // and can neither delay it nor fail it.
        const [profile, found] = await Promise.all([
          fetchHazardProfile(target),
          target.name ? null : reverseGeocode(target),
        ]);
        if (!isLatest()) return;
        const named = {
          ...target,
          ...profile.location,
          ...found,
          name: target.name || found?.name || profile.location?.name,
        };
        setPlace(named);
        setAssessment({ profile, minutesOld: minutesSince(profile.generated_at) });
        saveLastPlace(named);
      } catch (failure) {
        if (!isLatest()) return;
        const message =
          failure.status === 502
            ? 'The hazard data feeds are not responding. Please try again in a moment.'
            : 'Could not assess this location. Please check your connection and try again.';
        setError(message);
        notify({ type: 'error', title: 'Assessment failed', message });
      } finally {
        if (isLatest()) setLoading(false);
      }
    },
    [notify, startRequest]
  );

  const choose = useCallback(
    (target) => {
      saveLastPlace(target);
      setPlace(target);
      setAssessment({ profile: null, minutesOld: 0 });
      assess(target);
    },
    [assess]
  );

  return { place, ...assessment, loading, error, choose, retry: () => assess(place) };
}
