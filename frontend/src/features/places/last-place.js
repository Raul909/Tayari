/**
 * The last place someone looked at, kept on this device.
 *
 * Worth doing beyond convenience: this app is most useful to someone checking
 * the same place repeatedly, and on a slow connection re-entering a location
 * every visit is enough friction to stop them checking at all.
 */

import { readStored, writeStored } from '@/lib/storage';

const KEY = 'tayari.location';

export function saveLastPlace(place) {
  writeStored(KEY, place);
}

export function loadLastPlace() {
  const place = readStored(KEY);
  const isPlace = typeof place?.latitude === 'number' && typeof place?.longitude === 'number';
  return isPlace ? place : null;
}
