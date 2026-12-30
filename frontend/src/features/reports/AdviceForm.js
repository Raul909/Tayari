import { useState } from 'react';
import { useToast } from '@/components/Toast';
import { submitAdvice } from './reports-api';

const MIN_LENGTH = 2;

/** Replying to a report with advice. */
export default function AdviceForm({ reportId, onSent, onClose }) {
  const { notify } = useToast();
  const [message, setMessage] = useState('');
  const [name, setName] = useState('');
  const [sending, setSending] = useState(false);

  async function submit(event) {
    event.preventDefault();
    if (message.trim().length < MIN_LENGTH) return;
    setSending(true);
    try {
      const updated = await submitAdvice(reportId, { message: message.trim(), authorName: name.trim() });
      notify({
        type: 'success',
        title: 'Advice sent',
        message: `Your guidance is now attached to report #${reportId}.`,
      });
      onSent(updated);
      onClose();
    } catch (error) {
      notify({ type: 'error', title: 'Could not send advice', message: error.message });
      setSending(false);
    }
  }

  return (
    <form onSubmit={submit} className="report-advice-form">
      <textarea
        className="form-textarea"
        aria-label="Your advice"
        placeholder="e.g. The bridge at the market is already closed — use the northern road to reach high ground."
        rows={2}
        required
        value={message}
        onChange={(event) => setMessage(event.target.value)}
      />
      <div className="report-advice-actions">
        <input
          className="form-input"
          type="text"
          aria-label="Your name (optional)"
          placeholder="Your name (optional)"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <button type="submit" className="btn btn-primary btn-sm" disabled={sending}>
          {sending ? 'Sending…' : 'Send'}
        </button>
        <button type="button" className="btn btn-ghost btn-sm" onClick={onClose}>
          Cancel
        </button>
      </div>
    </form>
  );
}
