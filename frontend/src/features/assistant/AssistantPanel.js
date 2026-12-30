import { useEffect, useRef, useState } from 'react';
import Icon from '@/components/Icon';
import { useAuth } from '@/features/account/AuthProvider';
import { useConversation } from './useConversation';

/** Questions about a place, answered from its live assessment. */
export default function AssistantPanel({ place }) {
  const { turns, busy, send, forget } = useConversation(place);
  const name = place.name || 'this place';

  return (
    <section className="assistant" aria-label={`Ask about ${name}`}>
      <div className="assistant-head">
        <h2 className="section-title">Ask about {name}</h2>
        {turns.length > 0 && (
          <button type="button" className="link-button" onClick={forget}>
            Clear
          </button>
        )}
      </div>
      {turns.length > 0 && <Thread turns={turns} busy={busy} />}
      <QuestionForm placeName={name} followUp={turns.length > 0} busy={busy} onSend={send} />
      <MemoryNote />
    </section>
  );
}

function Thread({ turns, busy }) {
  const list = useRef(null);

  useEffect(() => {
    list.current.scrollTop = list.current.scrollHeight;
  }, [turns, busy]);

  return (
    <ol className="assistant-thread" ref={list}>
      {turns.map((turn, index) => (
        <Turn key={index} role={turn.role}>
          <p>{turn.content}</p>
        </Turn>
      ))}
      {busy && (
        <Turn role="assistant">
          <p className="assistant-pending">Checking the latest data…</p>
        </Turn>
      )}
    </ol>
  );
}

function Turn({ role, children }) {
  return (
    <li className={`assistant-turn assistant-turn--${role}`}>
      <span className="assistant-who">{role === 'user' ? 'You' : 'Tayari'}</span>
      {children}
    </li>
  );
}

function QuestionForm({ placeName, followUp, busy, onSend }) {
  const [draft, setDraft] = useState('');
  const [error, setError] = useState(null);

  async function submit(event) {
    event.preventDefault();
    const message = draft.trim();
    if (!message || busy) return;
    setError(null);
    setDraft('');
    try {
      await onSend(message);
    } catch (failure) {
      setDraft(message);
      setError(
        navigator.onLine === false
          ? 'You are offline. Questions need a connection.'
          : failure.message || 'Could not get an answer. Try again.'
      );
    }
  }

  return (
    <>
      <form className="assistant-form" onSubmit={submit}>
        <label htmlFor="assistant-input" className="visually-hidden">
          Your question about {placeName}
        </label>
        <textarea
          id="assistant-input"
          className="form-input assistant-input"
          rows={2}
          maxLength={600}
          placeholder={followUp ? 'Ask a follow-up' : 'For example: is it safe to travel there this week?'}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey) submit(event);
          }}
        />
        <button type="submit" className="btn btn-primary assistant-send" disabled={busy || !draft.trim()}>
          <Icon name="send" size={18} />
          <span className="visually-hidden">Ask</span>
        </button>
      </form>
      {error && <p className="field-error">{error}</p>}
    </>
  );
}

function MemoryNote() {
  const { user, openSignIn } = useAuth();
  return (
    <p className="assistant-note">
      {user ? (
        'Tayari remembers what you tell it here, so later answers can account for your situation.'
      ) : (
        <>
          Answers use the live data above.{' '}
          <button type="button" className="link-button" onClick={openSignIn}>
            Sign in
          </button>{' '}
          to have Tayari remember your situation across visits and devices.
        </>
      )}
    </p>
  );
}
