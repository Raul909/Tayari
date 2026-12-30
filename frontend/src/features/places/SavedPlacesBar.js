import { useEffect, useState } from 'react';
import Icon from '@/components/Icon';
import RiskLevel from '@/components/RiskLevel';
import { useToast } from '@/components/Toast';
import { isHigherRisk } from '@/lib/hazard-meta';
import { placeId, samePlace } from '@/lib/place';
import {
  disableNotifications,
  enableNotifications,
  notificationsOn,
  notificationsSupported,
  syncNotificationPlaces,
} from './notifications';
import { fetchPlaceLevels } from './places-api';
import { markPlaceSeen, onSeenLevelsChange, readSeenLevels, setFirstSeenLevels } from './seen-levels';

/**
 * The places someone follows, each with its current level, a mark on any
 * place whose level has risen since they last opened it, and the switch for
 * notifications when that happens while the app is closed.
 */
export default function SavedPlacesBar({ places, current, onSelect }) {
  const levels = usePlaceLevels(places);
  const seenLevels = useSeenLevels();
  if (!places.length) return null;

  return (
    <section className="saved-places" aria-label="Your places">
      <div className="saved-places-head">
        <span className="saved-places-label">Your places</span>
        {notificationsSupported() && <NotificationSwitch places={places} />}
      </div>
      <ul>
        {places.map((place) => {
          const id = placeId(place);
          const level = levels[id];
          const seen = seenLevels[id];
          const isCurrent = samePlace(place, current);
          return (
            <li key={id}>
              <button
                type="button"
                className={`saved-place ${isCurrent ? 'is-current' : ''}`}
                aria-current={isCurrent ? 'true' : undefined}
                onClick={() => {
                  markPlaceSeen(place, level);
                  onSelect(place);
                }}
              >
                <span>{place.name}</span>
                {level && <RiskLevel level={level} />}
                {level && seen && isHigherRisk(level, seen) && (
                  <span className="saved-place-rose">risen</span>
                )}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function NotificationSwitch({ places }) {
  const { notify } = useToast();
  const [on, setOn] = useState(notificationsOn);
  const [busy, setBusy] = useState(false);

  async function toggle() {
    setBusy(true);
    try {
      if (on) await disableNotifications();
      else await enableNotifications(places);
      setOn(!on);
      notify(
        on
          ? {
              type: 'success',
              title: 'Notifications off',
              message: 'You will no longer be alerted about your places.',
            }
          : {
              type: 'success',
              title: 'Notifications on',
              message: 'You will be alerted when the risk rises at your places.',
            }
      );
    } catch (error) {
      notify({ type: 'error', title: 'Could not change notifications', message: error.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <button
      type="button"
      className="link-button saved-places-notify"
      onClick={toggle}
      disabled={busy}
      aria-pressed={on}
    >
      <Icon name="notifications" size={16} />
      {on ? 'Notifications on' : 'Notify me when risk rises'}
    </button>
  );
}

/** The current level of every saved place, asked for in one request: { [place id]: level }. */
function usePlaceLevels(places) {
  const [levels, setLevels] = useState({});
  // Changes exactly when the set of places does, unlike the list object itself.
  const placeIds = places.map(placeId).join('|');

  useEffect(() => {
    if (!places.length) return undefined;
    let cancelled = false;
    fetchPlaceLevels(places)
      .then((rows) => {
        if (cancelled) return;
        setLevels(Object.fromEntries(rows.map(({ id, level }) => [id, level])));
        setFirstSeenLevels(rows);
      })
      .catch(() => {
        /* offline: the places are listed without their levels */
      });
    syncNotificationPlaces(places).catch(() => {});
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [placeIds]);

  return levels;
}

function useSeenLevels() {
  const [levels, setLevels] = useState(readSeenLevels);
  useEffect(() => onSeenLevelsChange(() => setLevels(readSeenLevels())), []);
  return levels;
}
