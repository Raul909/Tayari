import { useEffect, useState } from 'react';
import { placeId } from '@/lib/place';
import { fetchHazardAdvisory } from './hazards-api';

const NOTHING = { subject: null, data: null, loading: false, failed: false };

/**
 * The advisory for one hazard at one place, written again whenever the hazard,
 * place, role or language changes. Pass no hazard to ask for nothing.
 *
 * `data` is the API's answer: { advisory, sms_text, speech, ... }. While a new
 * role or language is being written the previous text stays up; advice for a
 * different hazard or place never does.
 */
export function useHazardAdvisory({ hazard, place, role, language }) {
  const [state, setState] = useState(NOTHING);
  const subject = hazard && place ? `${hazard}@${placeId(place)}` : null;

  useEffect(() => {
    if (!subject) return undefined;
    const controller = new AbortController();
    const update = (change) => {
      if (!controller.signal.aborted) setState((previous) => ({ ...previous, ...change }));
    };

    // eslint-disable-next-line react-hooks/set-state-in-effect
    setState((previous) => ({
      subject,
      data: previous.subject === subject ? previous.data : null,
      loading: true,
      failed: false,
    }));
    fetchHazardAdvisory(hazard, place, { role, language, signal: controller.signal })
      .then((data) => update({ data, loading: false }))
      .catch(() => update({ failed: true, loading: false }));

    return () => controller.abort();
    // `subject` stands for the hazard and the place: a new object for the same
    // place is no reason to ask again.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subject, role, language]);

  return state.subject === subject ? state : NOTHING;
}
