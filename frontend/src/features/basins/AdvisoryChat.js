import { useState } from 'react';
import Icon from '@/components/Icon';
import { useAuth } from '@/features/account/AuthProvider';
import { askAboutBasin } from './basins-api';

// Enforced by the API (backend/app/routers/chat.py).
const MAX_QUESTIONS = 5;

/** A short conversation about the advisory shown above it. */
export default function AdvisoryChat({ basinId, role, language }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [remaining, setRemaining] = useState(MAX_QUESTIONS);

  const closed = sending || remaining <= 0;

  async function send(event) {
    event.preventDefault();
    const message = draft.trim();
    if (!message || closed) return;

    const asked = [...messages, { role: 'user', content: message }];
    const answer = (content) => setMessages([...asked, { role: 'ai', content }]);
    setMessages(asked);
    setDraft('');
    setSending(true);
    try {
      const { reply, messages_remaining: left } = await askAboutBasin(basinId, {
        message,
        role,
        language,
        earlier: messages,
        userId: user?.id,
      });
      answer(reply);
      setRemaining(left);
    } catch {
      answer('Sorry, failed to get a response.');
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      <button type="button" className="advisory-chat-toggle" onClick={() => setOpen(!open)}>
        <Icon name="chat_bubble" size={16} />
        {open ? 'Hide chat' : 'Ask about this advisory'}
      </button>

      {open && (
        <div className="advisory-chat">
          <div className="chat-thread">
            {messages.map((message, index) => (
              <div key={index} className={`chat-bubble chat-bubble--${message.role}`}>
                {message.content}
              </div>
            ))}
            {sending && <div className="chat-bubble chat-bubble--ai chat-bubble--pending">Thinking...</div>}
          </div>

          <form className="chat-input-row" onSubmit={send}>
            <input
              type="text"
              aria-label="Your question"
              placeholder="Ask a question..."
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              disabled={closed}
            />
            <button type="submit" className="btn btn-primary btn-sm" disabled={closed || !draft.trim()}>
              Send
            </button>
          </form>
          <div className="chat-remaining">
            {remaining} of {MAX_QUESTIONS} questions remaining
          </div>
        </div>
      )}
    </>
  );
}
