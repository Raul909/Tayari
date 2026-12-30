/** Small text helpers shared by the web app and the edge pages. No dependencies. */

const HTML_ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' };

/** Make a value safe to put inside HTML text or a double-quoted attribute. */
export function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"]/g, (character) => HTML_ENTITIES[character]);
}

/** "a=1&b=2" from an object, leaving out empty values. */
export function queryString(params) {
  const filled = Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== '');
  return new URLSearchParams(filled).toString();
}

/** "1 hour", "2 hours". */
export function plural(count, noun) {
  return `${count} ${noun}${count === 1 ? '' : 's'}`;
}

/** "42%" for 0.42; a dash when it is not known. */
export function formatPercent(fraction) {
  return fraction == null ? '—' : `${Math.round(fraction * 100)}%`;
}
