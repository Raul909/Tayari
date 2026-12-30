/**
 * Risk-rise notifications via Web Push (see backend app/services/push.py).
 *
 * Works without an account: the browser's own push service delivers them.
 * Signed in, the server uses the account's saved places; as a guest, the
 * places on this device are sent with the subscription and re-sent whenever
 * they change. On iPhone this needs Tayari added to the home screen first.
 */

import { currentToken } from '@/features/account/session';
import { apiJson } from '@/lib/http';
import { placeBody } from '@/lib/place';
import { readStored, removeStored, writeStored } from '@/lib/storage';

/** Set to 1 on this device once someone has switched notifications on. */
const WANTED_KEY = 'tayari.notify';

export function notificationsSupported() {
  return (
    typeof window !== 'undefined' &&
    'serviceWorker' in navigator &&
    'PushManager' in window &&
    'Notification' in window
  );
}

export function notificationsOn() {
  return (
    notificationsSupported() && readStored(WANTED_KEY) === 1 && Notification.permission === 'granted'
  );
}

async function pushManager() {
  const registration = await navigator.serviceWorker.ready;
  return registration.pushManager;
}

function register(subscription, places) {
  return apiJson('/api/push/subscribe', {
    method: 'POST',
    body: { subscription: subscription.toJSON(), places: places.map(placeBody) },
    token: currentToken(),
  });
}

/** The server's public key, in the form `pushManager.subscribe` takes. */
function decodeKey(base64Url) {
  const padding = '='.repeat((4 - (base64Url.length % 4)) % 4);
  const raw = atob((base64Url + padding).replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(raw, (character) => character.charCodeAt(0));
}

/** Ask permission (if needed), subscribe, and register the places. */
export async function enableNotifications(places) {
  if (!notificationsSupported()) throw new Error('This browser cannot show notifications.');
  const key = await apiJson('/api/push/key');
  if (!key.enabled) throw new Error('Notifications are not switched on yet.');
  const permission = await Notification.requestPermission();
  if (permission !== 'granted') {
    throw new Error('Notifications are blocked. Allow them in your browser settings.');
  }
  const manager = await pushManager();
  const subscription =
    (await manager.getSubscription()) ||
    (await manager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: decodeKey(key.public_key),
    }));
  await register(subscription, places);
  writeStored(WANTED_KEY, 1);
}

/** Keep the server's copy of a guest's places in step with the device. */
export async function syncNotificationPlaces(places) {
  if (!notificationsOn()) return;
  const subscription = await (await pushManager()).getSubscription();
  if (subscription) await register(subscription, places);
}

export async function disableNotifications() {
  removeStored(WANTED_KEY);
  if (!notificationsSupported()) return;
  const subscription = await (await pushManager()).getSubscription();
  if (!subscription) return;
  // Failing to tell the server is fine: it drops the subscription when sending
  // to it starts to fail.
  await apiJson('/api/push/unsubscribe', {
    method: 'POST',
    body: { endpoint: subscription.endpoint },
    token: currentToken(),
  }).catch(() => {});
  await subscription.unsubscribe().catch(() => {});
}
