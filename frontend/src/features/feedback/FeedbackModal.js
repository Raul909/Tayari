import { useEffect, useState } from 'react';
import { usePathname } from 'next/navigation';
import { TextAreaField, TextField } from '@/components/fields';
import Icon from '@/components/Icon';
import Modal from '@/components/Modal';
import { useAuth } from '@/features/account/AuthProvider';
import { RATING_LABELS } from '@/lib/feedback-form';
import { sendFeedback } from './feedback-api';

const CLOSE_AFTER_MS = 2200;
const MIN_REPORT_LENGTH = 5;

// The two things this dialog sends, and how each one is worded.
const KINDS = {
  feedback: {
    tab: 'Share feedback',
    question: 'Anything to add?',
    placeholder: 'What works, what does not, or what is missing?',
    incomplete: 'Choose a rating from 1 to 5.',
    submit: 'Send feedback',
    thanks: 'Your feedback reached the Tayari team.',
  },
  bug: {
    tab: 'Report a problem',
    question: 'What went wrong?',
    placeholder: 'What did you do, what happened, and what did you expect?',
    incomplete: 'Say what went wrong in a few words.',
    submit: 'Send report',
    thanks: 'Your report reached the Tayari team. It helps us fix things faster.',
  },
};

/** What is needed to reproduce a problem. The reporter sees it before sending. */
function reportContext(page) {
  return {
    page,
    app: 'web',
    browser: navigator.userAgent.slice(0, 160),
    screen: `${window.innerWidth}x${window.innerHeight}`,
    online: navigator.onLine ? 'yes' : 'no',
    time: new Date().toISOString(),
  };
}

/** Feedback, with a rating, or a problem report, with what is needed to reproduce it. */
export default function FeedbackModal({ onClose }) {
  const { user, token } = useAuth();
  const page = usePathname();
  const [kind, setKind] = useState('feedback');
  const [rating, setRating] = useState(null);
  const [comment, setComment] = useState('');
  const [email, setEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState('');

  const wording = KINDS[kind];
  const isBug = kind === 'bug';
  const contact = user ? user.email : email.trim();
  const complete = isBug ? comment.trim().length >= MIN_REPORT_LENGTH : rating !== null;

  useEffect(() => {
    if (!submitted) return undefined;
    const timer = setTimeout(onClose, CLOSE_AFTER_MS);
    return () => clearTimeout(timer);
  }, [submitted, onClose]);

  function chooseKind(value) {
    setKind(value);
    setError('');
  }

  async function submit(event) {
    event.preventDefault();
    if (!complete) {
      setError(wording.incomplete);
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      const feedback = {
        kind,
        rating: isBug ? null : rating,
        comment: comment.trim(),
        contact,
        context: isBug ? reportContext(page) : null,
      };
      await sendFeedback(feedback, token);
      setSubmitted(true);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setSubmitting(false);
    }
  }

  if (submitted) {
    return (
      <Modal title="Thank you" onClose={onClose}>
        <div className="modal-body feedback-done">
          <Icon name="check_circle" size={36} className="feedback-done-icon" />
          <p>
            {wording.thanks}
            {contact && ' We may reply by email.'}
          </p>
        </div>
      </Modal>
    );
  }

  return (
    <Modal title="Send feedback" onClose={onClose}>
      <form className="modal-body" onSubmit={submit}>
        <KindTabs value={kind} onChange={chooseKind} />
        {!isBug && <RatingField value={rating} onChange={setRating} />}
        <TextAreaField
          id="feedback-comment"
          label={wording.question}
          optional={!isBug}
          className="form-input"
          rows={4}
          maxLength={4000}
          placeholder={wording.placeholder}
          value={comment}
          onChange={setComment}
        />
        {!user && (
          <TextField
            id="feedback-contact"
            label="Email for a reply"
            optional
            type="email"
            autoComplete="email"
            maxLength={254}
            value={email}
            onChange={setEmail}
          />
        )}
        {isBug && <ContextDetails context={reportContext(page)} />}

        {error && (
          <p className="field-error" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
          {submitting ? 'Sending…' : wording.submit}
        </button>
        <p className="feedback-credit">
          {user && `Signed in as ${user.email}. `}Powered by LaunchPixel.
        </p>
      </form>
    </Modal>
  );
}

function KindTabs({ value, onChange }) {
  return (
    <div className="segmented" role="tablist" aria-label="What would you like to send?">
      {Object.entries(KINDS).map(([kind, { tab }]) => (
        <button
          key={kind}
          type="button"
          role="tab"
          aria-selected={value === kind}
          className={`segmented-item ${value === kind ? 'is-active' : ''}`}
          onClick={() => onChange(kind)}
        >
          {tab}
        </button>
      ))}
    </div>
  );
}

/**
 * A plain 1–5 scale rather than a row of faces: numbers mean the same thing on
 * every platform and in every culture, and the words underneath say what the
 * ends of the scale are.
 */
function RatingField({ value, onChange }) {
  return (
    <fieldset className="form-group feedback-rating-group">
      <legend className="form-label">How useful is Tayari for you?</legend>
      <div className="feedback-rating" role="radiogroup" aria-label="Rating from 1 to 5">
        {[1, 2, 3, 4, 5].map((rating) => (
          <button
            key={rating}
            type="button"
            role="radio"
            aria-checked={value === rating}
            aria-label={`${rating}, ${RATING_LABELS[rating]}`}
            className={`rating-btn ${value === rating ? 'is-selected' : ''}`}
            onClick={() => onChange(rating)}
          >
            {rating}
          </button>
        ))}
      </div>
      <div className="feedback-rating-ends" aria-hidden="true">
        <span>{RATING_LABELS[1]}</span>
        <span>{RATING_LABELS[5]}</span>
      </div>
    </fieldset>
  );
}

function ContextDetails({ context }) {
  return (
    <details className="feedback-details">
      <summary>Sent with your report, to help us reproduce it</summary>
      <ul>
        <li>Page: {context.page}</li>
        <li>Screen: {context.screen}</li>
        <li>Online: {context.online}</li>
        <li>Browser: {context.browser}</li>
      </ul>
    </details>
  );
}
