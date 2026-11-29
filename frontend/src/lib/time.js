/**
 * How long ago something happened, in the plain words a warning needs:
 * "12 min ago", "3 h ago", "2 days ago". Recency is what a reader acts on;
 * the exact timestamp is offered alongside, not instead.
 */
export function timeAgo(value, now = Date.now()) {
  const at = typeof value === 'number' ? value : Date.parse(value);
  if (!Number.isFinite(at)) return '';
  const minutes = Math.max(0, Math.round((now - at) / 60000));
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  return `${days} day${days === 1 ? '' : 's'} ago`;
}

/** "29 Nov, 14:05" in the reader's own time zone. */
export function shortDateTime(value) {
  const at = new Date(value);
  if (Number.isNaN(at.getTime())) return '';
  return `${at.toLocaleDateString([], { day: 'numeric', month: 'short' })}, ${at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
}

/** True within the last `hours` hours. */
export function isRecent(value, hours = 24, now = Date.now()) {
  const at = Date.parse(value);
  return Number.isFinite(at) && now - at < hours * 3600 * 1000;
}
