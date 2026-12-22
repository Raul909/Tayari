'use client';

import { useState, useEffect, useRef } from 'react';
import Icon from '@/components/Icon';
import { sendChatMessage } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { LANGUAGE_LABELS, textDirection } from '@/lib/constants';

export default function AdvisoryCard({ advisory, basinId, role, language }) {
  const [chatOpen, setChatOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [inputValue, setInputValue] = useState('');
  const [sending, setSending] = useState(false);
  const [messagesRemaining, setMessagesRemaining] = useState(5);
  const { user } = useAuth();
  // Monotonic token so a reply for a basin the user has already navigated away
  // from can't land in the chat thread of whatever basin is showing now.
  const chatReqId = useRef(0);

  useEffect(() => {
    // Reset chat when advisory changes
    chatReqId.current++;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMessages([]);
    setChatOpen(false);
    setMessagesRemaining(5);
    setInputValue('');
  }, [advisory, basinId, role, language]);

  if (!advisory) return null;

  const level = advisory.risk_level?.toLowerCase() || 'low';
  // advisory.language is the language actually delivered (the backend may fall
  // back from an unsupported mother tongue), so it decides the text direction.
  const dir = textDirection(advisory.language);
  // When the backend couldn't deliver the requested language (e.g. the AI
  // translator was momentarily unavailable and it fell back to a regional
  // language or English), tell the reader why the text isn't in their language.
  const deliveredLang = advisory.language;
  const fellBack = language && deliveredLang && deliveredLang !== language;
  const deliveredName = LANGUAGE_LABELS[deliveredLang] || deliveredLang;
  const requestedName = LANGUAGE_LABELS[language] || language;

  async function handleSend(e) {
    e.preventDefault();
    if (!inputValue.trim() || sending || messagesRemaining <= 0) return;

    const reqId = chatReqId.current;
    const newMsg = { role: 'user', content: inputValue.trim() };
    const currentSession = [...messages];
    setMessages([...currentSession, newMsg]);
    setInputValue('');
    setSending(true);

    try {
      const res = await sendChatMessage(basinId, newMsg.content, role, language, currentSession, user?.id);
      if (reqId === chatReqId.current) {
        setMessages([...currentSession, newMsg, { role: 'ai', content: res.reply }]);
        setMessagesRemaining(res.messages_remaining);
      }
    } catch (err) {
      if (reqId === chatReqId.current) {
        setMessages([...currentSession, newMsg, { role: 'ai', content: 'Sorry, failed to get a response.' }]);
      }
    } finally {
      if (reqId === chatReqId.current) {
        setSending(false);
      }
    }
  }

  return (
    <div className={`advisory-card advisory-card--${level}`}>
      {fellBack && (
        <div className="advisory-fallback-note" role="status">
          Shown in {deliveredName} — {requestedName} isn’t available right now.
        </div>
      )}
      <div className="advisory-title" dir={dir} lang={advisory.language}>{advisory.title}</div>
      <div className="advisory-body" dir={dir} lang={advisory.language}>{advisory.body}</div>
      {advisory.actions && advisory.actions.length > 0 && (
        <ul className="advisory-actions" dir={dir} lang={advisory.language}>
          {advisory.actions.map((action, i) => (
            <li key={i}>{action}</li>
          ))}
        </ul>
      )}
      {advisory.ai_generated && (
        <div className="advisory-ai-note">
          <Icon name="info" size={16} />
          <span>
            Written by AI, which can make mistakes. Check critical details with official
            sources before acting.
          </span>
        </div>
      )}
      
      <button 
        className="advisory-chat-toggle"
        onClick={() => setChatOpen(!chatOpen)}
      >
        <Icon name="chat_bubble" size={16} />
        {chatOpen ? 'Hide chat' : 'Ask about this advisory'}
      </button>

      {chatOpen && (
        <div className="advisory-chat">
          <div className="chat-thread">
            {messages.map((msg, i) => (
              <div key={i} className={`chat-bubble chat-bubble--${msg.role}`}>
                {msg.content}
              </div>
            ))}
            {sending && (
              <div className="chat-bubble chat-bubble--ai" style={{ opacity: 0.7 }}>
                Thinking...
              </div>
            )}
          </div>
          
          <form className="chat-input-row" onSubmit={handleSend}>
            <input 
              type="text" 
              placeholder="Ask a question..."
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              disabled={sending || messagesRemaining <= 0}
            />
            <button 
              type="submit" 
              className="btn btn-primary btn-sm"
              disabled={sending || messagesRemaining <= 0 || !inputValue.trim()}
            >
              Send
            </button>
          </form>
          <div className="chat-remaining">
            {messagesRemaining} of 5 questions remaining
          </div>
        </div>
      )}
    </div>
  );
}
