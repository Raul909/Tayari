/**
 * The signed-in session kept on this device: { token, user }.
 *
 * Stored so the app knows who you are the moment it opens, including offline,
 * which is when a remembered list of places matters most.
 */

import { readStored, removeStored, writeStored } from '@/lib/storage';

const SESSION_KEY = 'tayari.session';

/** The account's saved places, kept by `useSavedPlaces`. */
export const ACCOUNT_PLACES_KEY = 'tayari.places.account';

export function readSession() {
  const session = readStored(SESSION_KEY);
  return session?.token && session?.user ? session : null;
}

export function saveSession(session) {
  writeStored(SESSION_KEY, session);
}

/** Signed out: nothing of the account stays on a shared phone. */
export function clearSession() {
  removeStored(SESSION_KEY);
  removeStored(ACCOUNT_PLACES_KEY);
}

/** The stored token, for code outside React. */
export function currentToken() {
  return readSession()?.token || null;
}
