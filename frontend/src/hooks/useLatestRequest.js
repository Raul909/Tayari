import { useCallback, useRef } from 'react';

/**
 * Keeps a slow old answer from replacing a newer one.
 *
 *   const startRequest = useLatestRequest();
 *   const isLatest = startRequest();
 *   const answer = await ask();
 *   if (isLatest()) show(answer);
 */
export function useLatestRequest() {
  const latest = useRef(0);
  return useCallback(() => {
    latest.current += 1;
    const id = latest.current;
    return () => id === latest.current;
  }, []);
}
