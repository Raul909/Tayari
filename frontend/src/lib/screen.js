/**
 * The width below which the app switches to its phone layout. The same number
 * is in the media queries under src/styles.
 */
export function isPhoneScreen() {
  return window.matchMedia('(max-width: 768px)').matches;
}
