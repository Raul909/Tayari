/**
 * The risk level each place had when someone last opened it, so a later rise
 * can be marked. Kept on this device as { [place id]: level }.
 */

import { placeId } from '@/lib/place';
import { readStoredObject, writeStored } from '@/lib/storage';

const KEY = 'tayari.places.seen';
const CHANGED = 'tayari:seen';

export function readSeenLevels() {
  return readStoredObject(KEY);
}

function save(levels) {
  writeStored(KEY, levels);
  window.dispatchEvent(new Event(CHANGED));
}

/** Call when someone opens a place and sees its level. */
export function markPlaceSeen(place, level) {
  if (level) save({ ...readSeenLevels(), [placeId(place)]: level });
}

/** First sighting of a place sets its baseline, so it is not marked as risen. */
export function setFirstSeenLevels(rows) {
  const seen = readSeenLevels();
  const added = rows.filter(({ id, level }) => level && !seen[id]);
  if (added.length) save({ ...seen, ...Object.fromEntries(added.map(({ id, level }) => [id, level])) });
}

/** Calls `onChange` whenever a level is marked. Returns an unsubscribe function. */
export function onSeenLevelsChange(onChange) {
  window.addEventListener(CHANGED, onChange);
  return () => window.removeEventListener(CHANGED, onChange);
}
