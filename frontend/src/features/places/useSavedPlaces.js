/**
 * Saved places: the handful of locations someone checks again and again.
 *
 * Guests keep them on this device. Signed-in people keep them in their account
 * (/api/user/places), which is what lets the server refresh those places every
 * half hour and have a recent copy ready when a feed is down. Places saved as a
 * guest move into the account the first time the person signs in on this device.
 */

import { useCallback, useEffect, useState } from 'react';
import { useApi, useAuth } from '@/features/account/AuthProvider';
import { ACCOUNT_PLACES_KEY } from '@/features/account/session';
import { samePlace, savedPlaceBody } from '@/lib/place';
import { readStoredList, removeStored, writeStored } from '@/lib/storage';

const GUEST_KEY = 'tayari.places';
const MAX_GUEST_PLACES = 25;
const ENDPOINT = '/api/user/places';

export function useSavedPlaces() {
  const { user } = useAuth();
  const callApi = useApi();
  const [places, setPlaces] = useState([]);
  const signedIn = Boolean(user);
  const storageKey = signedIn ? ACCOUNT_PLACES_KEY : GUEST_KEY;

  /** Change the list on screen and the copy on this device together. */
  const update = useCallback(
    (change) =>
      setPlaces((previous) => {
        // Another tab may have changed the stored list since this one read it.
        const next = change(readStoredList(storageKey, previous));
        writeStored(storageKey, next);
        return next;
      }),
    [storageKey]
  );

  useEffect(() => {
    // The list on this device first: it is instant and works offline.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setPlaces(readStoredList(storageKey));
    if (!signedIn) return undefined;

    let cancelled = false;
    async function syncAccount() {
      const guestPlaces = readStoredList(GUEST_KEY);
      for (const place of guestPlaces) {
        await callApi(ENDPOINT, { method: 'POST', body: savedPlaceBody(place) }).catch(() => {});
      }
      if (guestPlaces.length) removeStored(GUEST_KEY);
      const saved = await callApi(ENDPOINT);
      if (!cancelled) update(() => saved);
    }
    syncAccount().catch(() => {
      /* offline: keep the list already on screen */
    });
    return () => {
      cancelled = true;
    };
  }, [signedIn, storageKey, callApi, update]);

  const save = useCallback(
    async (place) => {
      const body = savedPlaceBody(place);
      const saved = signedIn
        ? await callApi(ENDPOINT, { method: 'POST', body })
        : { ...body, id: `local-${Date.now()}` };
      update((previous) => {
        const next = [...previous.filter((other) => !samePlace(other, saved)), saved];
        return signedIn ? next : next.slice(-MAX_GUEST_PLACES);
      });
    },
    [signedIn, callApi, update]
  );

  const remove = useCallback(
    async (place) => {
      const match = places.find((other) => samePlace(other, place));
      if (!match) return;
      if (signedIn) await callApi(`${ENDPOINT}/${match.id}`, { method: 'DELETE' });
      update((previous) => previous.filter((other) => !samePlace(other, place)));
    },
    [places, signedIn, callApi, update]
  );

  const isSaved = (place) => places.some((other) => samePlace(other, place));

  return { places, save, remove, isSaved };
}
