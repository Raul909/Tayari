'use client';

import { useEffect, useState } from 'react';
import Icon from '@/components/Icon';

/** Says plainly when the device is offline, so nobody mistakes the last saved check for a live one. */
export default function ConnectionStatus() {
  const [online, setOnline] = useState(true);

  useEffect(registerServiceWorker, []);

  useEffect(() => {
    const update = () => setOnline(navigator.onLine !== false);
    update();
    window.addEventListener('online', update);
    window.addEventListener('offline', update);
    return () => {
      window.removeEventListener('online', update);
      window.removeEventListener('offline', update);
    };
  }, []);

  if (online) return null;
  return (
    <div className="offline-bar" role="status">
      <Icon name="cloud_off" size={16} />
      <span>
        You are offline. Tayari is showing what was saved on this device; times show how old it is.
      </span>
    </div>
  );
}

/**
 * Starts public/sw.js once the page has loaded. In production only: in
 * development it would serve yesterday's bundle and make every code change look
 * like it did nothing.
 */
function registerServiceWorker() {
  if (process.env.NODE_ENV !== 'production' || !('serviceWorker' in navigator)) return;
  const register = () =>
    navigator.serviceWorker.register('/sw.js', { scope: '/', updateViaCache: 'none' }).catch(() => {});
  if (document.readyState === 'complete') register();
  else window.addEventListener('load', register, { once: true });
}
