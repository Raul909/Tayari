/**
 * Times in the plain words a warning needs. Recency is what a reader acts on;
 * the exact time is offered alongside, not instead.
 */

import { plural } from './text.js';

const MINUTE_MS = 60 * 1000;
const HOUR_MS = 60 * MINUTE_MS;

/** "12 min ago", "3 h ago", "2 days ago". */
export function timeAgo(value, now = Date.now()) {
  const at = Date.parse(value);
  if (!Number.isFinite(at)) return '';
  const minutes = Math.max(0, Math.round((now - at) / MINUTE_MS));
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  return `${plural(Math.round(hours / 24), 'day')} ago`;
}

/** Whole minutes since a moment; 0 when the moment is unknown. */
export function minutesSince(value, now = Date.now()) {
  const at = Date.parse(value);
  return Number.isFinite(at) ? Math.max(0, Math.floor((now - at) / MINUTE_MS)) : 0;
}

/** "less than a minute", "25 minutes", "3 hours". */
export function duration(minutes) {
  if (minutes < 1) return 'less than a minute';
  return minutes < 60 ? plural(minutes, 'minute') : plural(Math.round(minutes / 60), 'hour');
}

function clockTime(date) {
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

/** "29 Nov, 14:05" in the reader's own time zone. */
export function shortDateTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return `${date.toLocaleDateString([], { day: 'numeric', month: 'short' })}, ${clockTime(date)}`;
}

/** "14:05" for today, "29 Nov, 14:05" for any other day. */
export function timeOrDate(value) {
  const date = new Date(value);
  const isToday = date.toDateString() === new Date().toDateString();
  return isToday ? clockTime(date) : shortDateTime(value);
}

/** True within the last `hours` hours. */
export function isRecent(value, hours = 24, now = Date.now()) {
  const at = Date.parse(value);
  return Number.isFinite(at) && now - at < hours * HOUR_MS;
}
