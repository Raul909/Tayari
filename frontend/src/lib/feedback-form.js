/**
 * What the feedback dialog and the feedback form on the text-only pages share.
 * No dependencies, because the edge pages import it.
 */

export const RATING_LABELS = { 1: 'Very poor', 2: 'Poor', 3: 'Okay', 4: 'Good', 5: 'Very good' };

/**
 * FormSubmit's alias for the feedback inbox, issued when the form was activated
 * for tayari.pages.dev. Using it instead of the address keeps the inbox out of
 * public code. The backend and the phone app use the same one.
 */
export const FORMSUBMIT_ALIAS = 'bc7b96d4113e366589fd2e528232a340';
