'use client';

import { useEffect, useMemo, useState } from 'react';
import Icon from '@/components/Icon';
import { apiFetch } from '@/lib/http';
import { samePlace } from '@/lib/places';
import { disableNotifications, enableNotifications, notifyWanted, pushSupported, syncNotificationPlaces } from '@/lib/push';

const SEEN_KEY = 'tayari.places.seen';
const RANK = { LOW: 0, MODERATE: 1, HIGH: 2, EXTREME: 3 };
const WORD = { LOW: 'Low', MODERATE: 'Moderate', HIGH: 'High', EXTREME: 'Extreme' };

const idOf = (p) => `${Math.round(p.latitude * 1e4) / 1e4},${Math.round(p.longitude * 1e4) / 1e4}`;

function readSeen() {
  try {
    return JSON.parse(window.localStorage.getItem(SEEN_KEY) || '{}') || {};
  } catch {
    return {};
  }
}
function writeSeen(seen) {
  try {
    window.localStorage.setItem(SEEN_KEY, JSON.stringify(seen));
  } catch {
    /* storage blocked */
  }
}

/** Mark a place's current level as seen (called when the person opens it). */
export function markPlaceSeen(place, level) {
  if (!place || !level) return;
  const seen = readSeen();
  seen[idOf(place)] = level;
  writeSeen(seen);
  window.dispatchEvent(new Event('tayari:seen'));
}

/**
 * The places someone follows, each with its current level, a mark on any
 * place whose level has risen since they last opened it, and the switch for
 * notifications when that happens while the app is closed.
 */
export default function SavedPlacesBar({ places, current, onSelect, notify }) {
  const [status, setStatus] = useState({});
  const [seen, setSeen] = useState({});
  const [notifying, setNotifying] = useState(false);
  const [busy, setBusy] = useState(false);
  const key = useMemo(() => places.map(idOf).join('|'), [places]);

  useEffect(() => {
    // localStorage is the external store here.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSeen(readSeen());
    setNotifying(pushSupported() && notifyWanted() && Notification.permission === 'granted');
    const refresh = () => setSeen(readSeen());
    window.addEventListener('tayari:seen', refresh);
    return () => window.removeEventListener('tayari:seen', refresh);
  }, []);

  // Current levels for every saved place, in one request.
  useEffect(() => {
    if (!places.length) return undefined;
    let cancelled = false;
    apiFetch('/api/places/status', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        places: places.map((p) => ({
          latitude: p.latitude,
          longitude: p.longitude,
          name: p.name || null,
          country: p.country || null,
          country_code: p.country_code ? String(p.country_code).slice(0, 2) : null,
        })),
      }),
    })
      .then((r) => (r.ok ? r.json() : []))
      .then((rows) => {
        if (cancelled) return;
        const next = {};
        rows.forEach((row) => {
          next[row.id] = row;
        });
        setStatus(next);
        // First sighting of a place sets its baseline; no "risen" mark.
        const s = readSeen();
        let changed = false;
        rows.forEach((row) => {
          if (row.level && !s[row.id]) {
            s[row.id] = row.level;
            changed = true;
          }
        });
        if (changed) {
          writeSeen(s);
          setSeen(s);
        }
      })
      .catch(() => {});
    syncNotificationPlaces(places).catch(() => {});
    return () => {
      cancelled = true;
    };
    // `key` changes exactly when the set of places does.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  async function toggleNotify() {
    setBusy(true);
    try {
      if (notifying) {
        await disableNotifications();
        setNotifying(false);
        notify({ type: 'success', title: 'Notifications off', message: 'You will no longer be alerted about your places.' });
      } else {
        await enableNotifications(places);
        setNotifying(true);
        notify({ type: 'success', title: 'Notifications on', message: 'You will be alerted when the risk rises at your places.' });
      }
    } catch (e) {
      notify({ type: 'error', title: 'Could not change notifications', message: e.message });
    } finally {
      setBusy(false);
    }
  }

  if (!places.length) return null;

  return (
    <section className="saved-places" aria-label="Your places">
      <div className="saved-places-head">
        <span className="saved-places-label">Your places</span>
        {pushSupported() && (
          <button type="button" className="link-button saved-places-notify" onClick={toggleNotify} disabled={busy} aria-pressed={notifying}>
            <Icon name="notifications" size={16} />
            {notifying ? 'Notifications on' : 'Notify me when risk rises'}
          </button>
        )}
      </div>
      <ul>
        {places.map((p) => {
          const st = status[idOf(p)];
          const level = st?.level;
          const before = seen[idOf(p)];
          const rose = level && before && RANK[level] > RANK[before];
          return (
            <li key={p.id || idOf(p)}>
              <button
                type="button"
                className={`saved-place ${samePlace(p, current) ? 'is-current' : ''}`}
                aria-current={samePlace(p, current) ? 'true' : undefined}
                onClick={() => {
                  if (level) markPlaceSeen(p, level);
                  onSelect(p);
                }}
              >
                <span>{p.name}</span>
                {level && (
                  <span className={`level level--${level.toLowerCase()}`}>
                    <span className="level-mark" aria-hidden="true" />
                    {WORD[level]}
                  </span>
                )}
                {rose && <span className="saved-place-rose">risen</span>}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
