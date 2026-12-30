import { useEffect, useState } from 'react';
import { useApi, useAuth } from '@/features/account/AuthProvider';
import { ask, fetchMemory, forgetMemory, importMemory } from './assistant-api';
import { clearGuestTurns, readGuestTurns, saveGuestTurns } from './guest-conversation';

/** How much of a guest's conversation goes along with the next question. */
const EARLIER_TURNS = 8;

/** Marks which place a turn is about, the way the API does. */
function contextOf({ latitude, longitude }) {
  return `loc:${Number(latitude).toFixed(2)},${Number(longitude).toFixed(2)}`;
}

/**
 * The conversation about one place: [{ role, content, context }].
 *
 * Signed in, the server remembers it, along with what the person said about
 * themselves, so advice gets more specific over time. As a guest it lives on
 * this device, and moves into the account at the next sign-in.
 */
export function useConversation(place) {
  const { user } = useAuth();
  const callApi = useApi();
  const [turns, setTurns] = useState([]);
  const [busy, setBusy] = useState(false);
  const signedIn = Boolean(user);
  const context = contextOf(place);
  const { latitude, longitude } = place;

  useEffect(() => {
    const show = (all) => setTurns(all.filter((turn) => turn.context === context));
    if (!signedIn) {
      // Reading the device's saved conversation: an external-store sync.
       
      show(readGuestTurns());
      return undefined;
    }

    let cancelled = false;
    async function loadMemory() {
      const guestTurns = readGuestTurns();
      if (guestTurns.length) {
        await importMemory(callApi, { latitude, longitude }, guestTurns).catch(() => {});
        clearGuestTurns();
      }
      const memory = await fetchMemory(callApi);
      if (!cancelled) show(memory);
    }
    loadMemory().catch(() => {
      /* offline: start empty */
    });
    return () => {
      cancelled = true;
    };
  }, [signedIn, callApi, context, latitude, longitude]);

  /** Ask a question. Fails, with the conversation as it was, when there is no answer. */
  async function send(message) {
    const before = turns;
    const question = { role: 'user', content: message, context };
    setBusy(true);
    setTurns([...before, question]);
    try {
      // Signed in, the server already holds the history.
      const earlier = signedIn ? [] : before.slice(-EARLIER_TURNS);
      const { reply } = await ask(callApi, { place, message, earlier });
      const after = [...before, question, { role: 'assistant', content: reply, context }];
      setTurns(after);
      if (!signedIn) saveGuestTurns(context, after);
    } catch (error) {
      setTurns(before);
      throw error;
    } finally {
      setBusy(false);
    }
  }

  async function forget() {
    if (signedIn) await forgetMemory(callApi).catch(() => {});
    else saveGuestTurns(context, []);
    setTurns([]);
  }

  return { turns, busy, send, forget };
}
