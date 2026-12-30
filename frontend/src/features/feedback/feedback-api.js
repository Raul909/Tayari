/**
 * Sending feedback and problem reports.
 *
 * The email goes straight from the browser to FormSubmit.co, which refuses
 * most servers. The API is then told, so it is recorded too; `email_sent` keeps
 * it from sending the same email again. When FormSubmit does not take it, the
 * API sends the email itself, so an outage there loses nothing.
 */

import { FORMSUBMIT_ALIAS, RATING_LABELS } from '@/lib/feedback-form';
import { apiJson } from '@/lib/http';

/** The feedback as an email, in the fields FormSubmit takes. */
function emailFields({ kind, rating, comment, contact, context }) {
  const subject = kind === 'bug' ? 'Problem report' : 'Feedback';
  const ratingText = rating ? `${rating}/5 – ${RATING_LABELS[rating]}` : 'Not rated';
  const details = Object.entries(context || {}).map(([name, value]) => `${name}: ${value}`);
  const message = [
    `${subject} from Tayari`,
    `Rating: ${ratingText}\nReply to: ${contact || 'not given'}`,
    comment || 'No comment provided.',
    details.length > 0 && `Details\n${details.join('\n')}`,
  ];
  return {
    rating: ratingText,
    subject,
    message: message.filter(Boolean).join('\n\n'),
    _subject: `Tayari ${subject} (${ratingText})`,
    ...(contact && { _replyto: contact }),
  };
}

/** Email the feedback. True only when FormSubmit confirms it was delivered. */
async function emailFeedback(feedback) {
  try {
    const response = await fetch(`https://formsubmit.co/ajax/${FORMSUBMIT_ALIAS}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(emailFields(feedback)),
    });
    // A refused form still answers 200, with {"success": "false"} in the body.
    const { success } = await response.json();
    return response.ok && String(success).toLowerCase() === 'true';
  } catch {
    return false;
  }
}

function recordFeedback({ kind, rating, comment, contact, context }, { emailSent, token }) {
  return apiJson('/api/feedback', {
    method: 'POST',
    token,
    body: {
      kind,
      rating,
      subject: kind === 'bug' ? 'Bug' : 'Feedback',
      comment,
      contact: contact || null,
      context,
      email_sent: emailSent,
    },
  });
}

/** Send { kind: 'feedback' | 'bug', rating, comment, contact, context }. */
export async function sendFeedback(feedback, token) {
  if (await emailFeedback(feedback)) {
    // Not waited for: a delivered message must not fail over its record.
    recordFeedback(feedback, { emailSent: true, token }).catch(() => {});
    return;
  }
  try {
    await recordFeedback(feedback, { emailSent: false, token });
  } catch (error) {
    // Only an answer from the API has a status; anything else is a lost connection.
    throw error.status ? error : new Error('Could not send it. Check your connection and try again.');
  }
}
