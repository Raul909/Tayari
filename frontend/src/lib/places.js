'use client';

/**
 * Saved places — the handful of locations someone checks again and again.
 *
 * Guests keep them on this device. Signed-in users keep them in their account
 * (GET/POST/DELETE /api/user/places), which is what lets the server refresh
 * those places every half hour and have a recent copy ready when a feed is
 * down. Places saved as a guest move into the account the first time the
 * person signs in on this device.
 */

import { useCallback, useEffect, useState } from 'react';
import { useAuth } from '@/lib/auth';

const LOCAL_KEY = 'tayari.places';
const CACHE_KEY = 'tayari.places.account';
const MAX_LOCAL = 25;

function read(key) {
  try {
    const list = JSON.parse(window.localStorage.getItem(key) || '[]');
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function write(key, list) {
  try {
    if (list === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, JSON.stringify(list));
  } catch {
    /* storage blocked */
  }
}

const round = (n) => Math.round(Number(n) * 10000) / 10000;

/** True when two places are the same spot (to ~11 m). */
export function samePlace(a, b) {
  return a && b && round(a.latitude) === round(b.latitude) && round(a.longitude) === round(b.longitude);
}

export function useSavedPlaces() {
  const { user, authed } = useAuth();
  const [places, setPlaces] = useState([]);

  useEffect(() => {
    if (!user) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setPlaces(read(LOCAL_KEY));
      return;
    }
    // Show the last known list at once (it works offline), then refresh it.
    setPlaces(read(CACHE_KEY));
    let cancelled = false;
    (async () => {
      const local = read(LOCAL_KEY);
      for (const place of local) {
        await authed('/api/user/places', { method: 'POST', body: toBody(place) }).catch(() => {});
      }
      if (local.length) write(LOCAL_KEY, null);
      try {
        const list = await authed('/api/user/places');
        if (!cancelled) {
          setPlaces(list);
          write(CACHE_KEY, list);
        }
      } catch {
        /* offline: keep the cached list */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [user, authed]);

  const save = useCallback(
    async (place) => {
      if (!place) return;
      if (!user) {
        const list = read(LOCAL_KEY).filter((p) => !samePlace(p, place));
        const next = [...list, { ...toBody(place), id: `local-${Date.now()}` }].slice(-MAX_LOCAL);
        write(LOCAL_KEY, next);
        setPlaces(next);
        return;
      }
      const row = await authed('/api/user/places', { method: 'POST', body: toBody(place) });
      setPlaces((prev) => {
        const next = [...prev.filter((p) => p.id !== row.id), row];
        write(CACHE_KEY, next);
        return next;
      });
    },
    [user, authed]
  );

  const remove = useCallback(
    async (place) => {
      const match = places.find((p) => samePlace(p, place));
      if (!match) return;
      if (!user) {
        const next = read(LOCAL_KEY).filter((p) => !samePlace(p, place));
        write(LOCAL_KEY, next);
        setPlaces(next);
        return;
      }
      await authed(`/api/user/places/${match.id}`, { method: 'DELETE' });
      setPlaces((prev) => {
        const next = prev.filter((p) => p.id !== match.id);
        write(CACHE_KEY, next);
        return next;
      });
    },
    [places, user, authed]
  );

  return { places, save, remove, isSaved: (place) => places.some((p) => samePlace(p, place)) };
}

function toBody(place) {
  return {
    name: place.name || `${round(place.latitude)}, ${round(place.longitude)}`,
    latitude: round(place.latitude),
    longitude: round(place.longitude),
    country: place.country || null,
    country_code: place.country_code ? String(place.country_code).slice(0, 2) : null,
  };
}
