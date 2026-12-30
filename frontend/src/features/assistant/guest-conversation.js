/** A guest's conversations, kept on this device: [{ role, content, context }]. */

import { readStoredList, removeStored, writeStored } from '@/lib/storage';

const KEY = 'tayari.assistant';
const MAX_TURNS = 20;

export function readGuestTurns() {
  return readStoredList(KEY);
}

/** Replace what is kept for one place; no turns forgets it. */
export function saveGuestTurns(context, turns) {
  const elsewhere = readGuestTurns().filter((turn) => turn.context !== context);
  writeStored(KEY, [...elsewhere, ...turns].slice(-MAX_TURNS));
}

export function clearGuestTurns() {
  removeStored(KEY);
}
