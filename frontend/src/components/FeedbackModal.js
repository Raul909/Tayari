'use client';

import { useEffect, useRef, useState } from 'react';
import { usePathname } from 'next/navigation';

import Icon from '@/components/Icon';
import { RATING_LABELS, sendFeedback } from '@/lib/api';
import { useAuth } from '@/lib/auth';

// A plain 1–5 scale rather than a row of faces: numbers mean the same thing on
// every platform and in every culture, and the words underneath say what the
// ends of the scale are.
const RATINGS = [1, 2, 3, 4, 5];

/**
 * Feedback and problem reports, in one dialog with two modes.
 *
 * A problem report asks what went wrong (no rating — rating a bug makes no
 * sense) and attaches what is needed to reproduce it: the page, the browser,
 * the screen size and whether the device was online. The person sees that
 * list before sending, so nothing is collected behind their back.
 */
export default function FeedbackModal({ onClose }) {
  const { user, token } = useAuth();
  const pathname = usePathname();
  const [kind, setKind] = useState('feedback');
  const [rating, setRating] = useState(null);
  const [comment, setComment] = useState('');
  const [contact, setContact] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState('');
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    const onKey = (e) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => {
      mounted.current = false;
      document.removeEventListener('keydown', onKey);
    };
  }, [onClose]);

  const context =
    kind === 'bug' && typeof window !== 'undefined'
      ? {
          page: pathname || window.location.pathname,
          app: 'web',
          browser: navigator.userAgent.slice(0, 160),
          screen: `${window.innerWidth}x${window.innerHeight}`,
          online: navigator.onLine ? 'yes' : 'no',
          time: new Date().toISOString(),
        }
      : null;

  const canSend = kind === 'feedback' ? !!rating : comment.trim().length >= 5;

  async function submit(e) {
    e.preventDefault();
    if (!canSend) {
      setError(kind === 'feedback' ? 'Choose a rating from 1 to 5.' : 'Say what went wrong in a few words.');
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      await sendFeedback({
        kind,
        rating: kind === 'feedback' ? rating : null,
        comment: comment.trim(),
        contact: user ? user.email : contact.trim(),
        context,
        token,
      });
      if (!mounted.current) return;
      setSubmitted(true);
      setTimeout(() => mounted.current && onClose(), 2200);
    } catch (err) {
      if (mounted.current) setError(err.message);
    } finally {
      if (mounted.current) setSubmitting(false);
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="feedback-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-head">
          <h2 id="feedback-title" className="modal-title">
            {submitted ? 'Thank you' : 'Send feedback'}
          </h2>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close">
            <Icon name="close" size={20} />
          </button>
        </div>

        {submitted ? (
          <div className="modal-body feedback-done">
            <Icon name="check_circle" size={36} className="feedback-done-icon" />
            <p>
              {kind === 'bug'
                ? 'Your report reached the Tayari team. It helps us fix things faster.'
                : 'Your feedback reached the Tayari team.'}
              {(user?.email || contact.trim()) && ' We may reply by email.'}
            </p>
          </div>
        ) : (
          <form className="modal-body" onSubmit={submit}>
            <div className="segmented" role="tablist" aria-label="What would you like to send?">
              {[
                ['feedback', 'Share feedback'],
                ['bug', 'Report a problem'],
              ].map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  role="tab"
                  aria-selected={kind === value}
                  className={`segmented-item ${kind === value ? 'is-active' : ''}`}
                  onClick={() => {
                    setKind(value);
                    setError('');
                  }}
                >
                  {label}
                </button>
              ))}
            </div>

            {kind === 'feedback' && (
              <fieldset className="form-group feedback-rating-group">
                <legend className="form-label">How useful is Tayari for you?</legend>
                <div className="feedback-rating" role="radiogroup" aria-label="Rating from 1 to 5">
                  {RATINGS.map((value) => (
                    <button
                      key={value}
                      type="button"
                      role="radio"
                      aria-checked={rating === value}
                      aria-label={`${value}, ${RATING_LABELS[value]}`}
                      className={`rating-btn ${rating === value ? 'is-selected' : ''}`}
                      onClick={() => setRating(value)}
                    >
                      {value}
                    </button>
                  ))}
                </div>
                <div className="feedback-rating-ends" aria-hidden="true">
                  <span>{RATING_LABELS[1]}</span>
                  <span>{RATING_LABELS[5]}</span>
                </div>
              </fieldset>
            )}

            <div className="form-group">
              <label className="form-label" htmlFor="feedback-comment">
                {kind === 'bug' ? 'What went wrong?' : 'Anything to add?'}{' '}
                {kind === 'feedback' && <span className="form-optional">(optional)</span>}
              </label>
              <textarea
                id="feedback-comment"
                className="form-input"
                rows={4}
                maxLength={4000}
                placeholder={
                  kind === 'bug'
                    ? 'What did you do, what happened, and what did you expect?'
                    : 'What works, what does not, or what is missing?'
                }
                value={comment}
                onChange={(e) => setComment(e.target.value)}
              />
            </div>

            {!user && (
              <div className="form-group">
                <label className="form-label" htmlFor="feedback-contact">
                  Email for a reply <span className="form-optional">(optional)</span>
                </label>
                <input
                  id="feedback-contact"
                  className="form-input"
                  type="email"
                  autoComplete="email"
                  maxLength={254}
                  value={contact}
                  onChange={(e) => setContact(e.target.value)}
                />
              </div>
            )}

            {kind === 'bug' && context && (
              <details className="feedback-details">
                <summary>Sent with your report, to help us reproduce it</summary>
                <ul>
                  <li>Page: {context.page}</li>
                  <li>Screen: {context.screen}</li>
                  <li>Online: {context.online}</li>
                  <li>Browser: {context.browser}</li>
                </ul>
              </details>
            )}

            {error && (
              <p className="field-error" role="alert">
                {error}
              </p>
            )}

            <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
              {submitting ? 'Sending…' : kind === 'bug' ? 'Send report' : 'Send feedback'}
            </button>
            <p className="feedback-credit">
              {user ? `Signed in as ${user.email}. ` : ''}Powered by LaunchPixel.
            </p>
          </form>
        )}
      </div>
    </div>
  );
}
