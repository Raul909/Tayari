import { FORMSUBMIT_ALIAS, RATING_LABELS } from '../../../src/lib/feedback-form.js';
import { html, page, select } from '../html.js';

const RATINGS = [5, 4, 3, 2, 1].map((rating) => ({
  value: `${rating}/5 – ${RATING_LABELS[rating]}`,
  label: `${rating} – ${RATING_LABELS[rating]}`,
}));

const SUBJECTS = ['Suggestion', 'Bug', 'Other'].map((subject) => ({ value: subject, label: subject }));

/** /lite/feedback: a form that FormSubmit turns into an email. */
export function feedbackPage({ request }) {
  // Fields that start with _ are instructions to FormSubmit.
  const hidden = {
    _subject: 'Tayari Feedback (simple version)',
    _next: new URL('/lite/thanks', request.url),
    _captcha: 'false',
    _template: 'table',
    version: 'Simple version (/lite)',
  };
  // People never see the _honey field and bots fill it in; FormSubmit drops those.
  return page(
    'Feedback',
    html`<h1>Your feedback</h1>
<form action="https://formsubmit.co/${FORMSUBMIT_ALIAS}" method="post">
${Object.entries(hidden).map(([name, value]) => html`<input type="hidden" name="${name}" value="${value}">`)}
<input type="text" name="_honey" value="" style="display:none" tabindex="-1" autocomplete="off">
${select('rating', 'How would you rate Tayari?', RATINGS)}
${select('subject', 'Subject', SUBJECTS)}
<label for="message">Comment (optional)</label><br><textarea id="message" name="message" rows="4" cols="28"></textarea><br>
<input type="submit" value="Send feedback"></form>`,
    { cache: 'public, max-age=3600' }
  );
}

/** /lite/thanks: where FormSubmit sends people afterwards. */
export function thanksPage() {
  return page(
    'Thank you',
    html`<h1>Thank you</h1><p>Your feedback was sent.</p><p><a href="/lite">Back to Tayari</a></p>`
  );
}
