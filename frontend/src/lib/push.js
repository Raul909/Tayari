'use client';

/**
 * Risk-rise notifications via Web Push (see backend app/services/push.py).
 *
 * Works without an account: the browser's own push service delivers them.
 * Signed in, the server uses the account's saved places; as a guest, the
 * places on this device are sent with the subscription and re-sent whenever
 * they change. On iPhone this needs Tayari added to the home screen first.
 */

import { apiFetch } from '@/lib/http';
import { currentToken } from '@/lib/auth';

const FLAG = 'tayari.notify';

export function pushSupported() {
  return (
    typeof window !== 'undefined' &&
    'serviceWorker' in navigator &&
    'PushManager' in window &&
    'Notification' in window
  );
}

export function notifyWanted() {
  try {
    return window.localStorage.getItem(FLAG) === '1';
  } catch {
    return false;
  }
}

function urlBase64ToUint8Array(base64) {
  const padding = '='.repeat((4 - (base64.length % 4)) % 4);
  const raw = atob((base64 + padding).replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

function body(place) {
  return {
    latitude: place.latitude,
    longitude: place.longitude,
    name: place.name || null,
    country: place.country || null,
    country_code: place.country_code ? String(place.country_code).slice(0, 2) : null,
  };
}

async function post(path, payload) {
  const headers = { 'Content-Type': 'application/json' };
  const token = currentToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await apiFetch(path, { method: 'POST', headers, body: JSON.stringify(payload) });
  if (!res.ok) {
    const detail = await res.json().then((b) => b?.detail).catch(() => null);
    throw new Error(detail || `Request failed (${res.status})`);
  }
  return res;
}

/** Ask permission (if needed), subscribe, and register the places. */
export async function enableNotifications(places) {
  if (!pushSupported()) throw new Error('This browser cannot show notifications.');
  const keyRes = await apiFetch('/api/push/key');
  const key = keyRes.ok ? await keyRes.json() : null;
  if (!key?.enabled) throw new Error('Notifications are not switched on yet.');
  const permission = await Notification.requestPermission();
  if (permission !== 'granted') throw new Error('Notifications are blocked. Allow them in your browser settings.');
  const reg = await navigator.serviceWorker.ready;
  const sub =
    (await reg.pushManager.getSubscription()) ||
    (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlBase64ToUint8Array(key.public_key) }));
  await post('/api/push/subscribe', { subscription: sub.toJSON(), places: places.map(body) });
  try {
    window.localStorage.setItem(FLAG, '1');
  } catch {
    /* storage blocked */
  }
}

/** Keep the server's copy of a guest's places in step with the device. */
export async function syncNotificationPlaces(places) {
  if (!pushSupported() || !notifyWanted() || Notification.permission !== 'granted') return;
  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.getSubscription();
  if (sub) await post('/api/push/subscribe', { subscription: sub.toJSON(), places: places.map(body) }).catch(() => {});
}

export async function disableNotifications() {
  try {
    window.localStorage.removeItem(FLAG);
  } catch {
    /* storage blocked */
  }
  if (!pushSupported()) return;
  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.getSubscription();
  if (sub) {
    await post('/api/push/unsubscribe', { endpoint: sub.endpoint }).catch(() => {});
    await sub.unsubscribe().catch(() => {});
  }
}
