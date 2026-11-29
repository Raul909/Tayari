'use client';

import { useEffect, useRef, useState } from 'react';
import Icon from '@/components/Icon';
import { useAuth } from '@/lib/auth';

const GUEST_KEY = 'tayari.assistant';
const MAX_GUEST_TURNS = 20;

function readGuest() {
  try {
    const turns = JSON.parse(window.localStorage.getItem(GUEST_KEY) || '[]');
    return Array.isArray(turns) ? turns : [];
  } catch {
    return [];
  }
}

function writeGuest(turns) {
  try {
    if (turns === null) window.localStorage.removeItem(GUEST_KEY);
    else window.localStorage.setItem(GUEST_KEY, JSON.stringify(turns.slice(-MAX_GUEST_TURNS)));
  } catch {
    /* storage blocked */
  }
}

const contextOf = (loc) => `loc:${Number(loc.latitude).toFixed(2)},${Number(loc.longitude).toFixed(2)}`;

/**
 * Questions about this place, answered from its live assessment
 * (POST /api/assistant).
 *
 * Signed in, the server remembers the conversation and what the person said
 * about themselves, so advice gets more specific over time. As a guest the
 * conversation lives on this device and moves into the account at sign-up.
 */
export default function AssistantPanel({ location, hazard = null, onSignIn }) {
  const { user, authed } = useAuth();
  const [turns, setTurns] = useState([]);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const listRef = useRef(null);
  const here = contextOf(location);

  // Load the conversation for this place: the account's memory, or the
  // device's. A guest conversation is handed to the account on sign-in.
  useEffect(() => {
    let cancelled = false;
    if (!user) {
      // Reading the device's saved conversation: an external-store sync.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setTurns(readGuest().filter((t) => t.context === here));
      return;
    }
    (async () => {
      const guest = readGuest();
      if (guest.length) {
        await authed('/api/assistant/memory/import', {
          method: 'POST',
          body: {
            messages: guest.slice(-20).map(({ role, content }) => ({ role, content })),
            latitude: location.latitude,
            longitude: location.longitude,
          },
        }).catch(() => {});
        writeGuest(null);
      }
      try {
        const memory = await authed('/api/assistant/memory');
        if (!cancelled) setTurns(memory.filter((t) => t.context === here));
      } catch {
        /* offline: start empty */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [user, authed, here, location.latitude, location.longitude]);

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [turns, busy]);

  async function ask(e) {
    e.preventDefault();
    const message = draft.trim();
    if (!message || busy) return;
    setBusy(true);
    setError(null);
    const question = { role: 'user', content: message, context: here };
    setTurns((prev) => [...prev, question]);
    setDraft('');
    try {
      const recent = turns.slice(-8).map(({ role, content }) => ({ role, content }));
      const data = await authed('/api/assistant', {
        method: 'POST',
        body: {
          latitude: location.latitude,
          longitude: location.longitude,
          place_name: location.name || null,
          country: location.country || null,
          country_code: location.country_code ? String(location.country_code).slice(0, 2) : null,
          hazard: hazard || null,
          message,
          // Signed in, the server already holds the history.
          session_messages: user ? [] : recent,
        },
      });
      const answer = { role: 'assistant', content: data.reply, context: here, kind: data.generated_by };
      setTurns((prev) => {
        const next = [...prev, answer];
        if (!user) writeGuest([...readGuest().filter((t) => t.context !== here), ...next]);
        return next;
      });
    } catch (err) {
      setTurns((prev) => prev.slice(0, -1));
      setDraft(message);
      setError(
        typeof navigator !== 'undefined' && navigator.onLine === false
          ? 'You are offline. Questions need a connection.'
          : err.message || 'Could not get an answer. Try again.'
      );
    } finally {
      setBusy(false);
    }
  }

  async function forget() {
    if (user) await authed('/api/assistant/memory', { method: 'DELETE' }).catch(() => {});
    else writeGuest(readGuest().filter((t) => t.context !== here));
    setTurns([]);
  }

  const place = location.name || 'this place';

  return (
    <section className="assistant" aria-label={`Ask about ${place}`}>
      <div className="assistant-head">
        <h2 className="section-title">Ask about {place}</h2>
        {turns.length > 0 && (
          <button type="button" className="link-button" onClick={forget}>
            Clear
          </button>
        )}
      </div>

      {turns.length > 0 && (
        <ol className="assistant-thread" ref={listRef}>
          {turns.map((t, i) => (
            <li key={i} className={`assistant-turn assistant-turn--${t.role}`}>
              <span className="assistant-who">{t.role === 'user' ? 'You' : 'Tayari'}</span>
              <p>{t.content}</p>
            </li>
          ))}
          {busy && (
            <li className="assistant-turn assistant-turn--assistant">
              <span className="assistant-who">Tayari</span>
              <p className="assistant-pending">Checking the latest data…</p>
            </li>
          )}
        </ol>
      )}

      <form className="assistant-form" onSubmit={ask}>
        <label htmlFor="assistant-input" className="visually-hidden">
          Your question about {place}
        </label>
        <textarea
          id="assistant-input"
          className="form-input assistant-input"
          rows={2}
          maxLength={600}
          placeholder={turns.length ? 'Ask a follow-up' : 'For example: is it safe to travel there this week?'}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) ask(e);
          }}
        />
        <button type="submit" className="btn btn-primary assistant-send" disabled={busy || !draft.trim()}>
          <Icon name="send" size={18} />
          <span className="visually-hidden">Ask</span>
        </button>
      </form>
      {error && <p className="field-error">{error}</p>}
      <p className="assistant-note">
        {user ? (
          'Tayari remembers what you tell it here, so later answers can account for your situation.'
        ) : (
          <>
            Answers use the live data above.{' '}
            <button type="button" className="link-button" onClick={onSignIn}>
              Sign in
            </button>{' '}
            to have Tayari remember your situation across visits and devices.
          </>
        )}
      </p>
    </section>
  );
}
