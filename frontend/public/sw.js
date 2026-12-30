/*
 * Tayari service worker — keeps the app usable when the network goes.
 *
 * What it stores on the device, and how:
 *   pages      network first; offline, the copy from the last visit
 *   /_next     cache first (file names are content hashes, so never stale)
 *   /api data  network first; offline or very slow, the last copy, marked with
 *              an `x-tayari-offline` header holding the time it was saved
 *   speech     advice that has been listened to, kept so it can be heard again
 *              offline; apart from the data, which it would otherwise push out
 *   map tiles  served from the device when present, refreshed in the background
 *
 * Never stored: anything signed in (accounts, saved places, the assistant),
 * anything that is not a GET, and alert history (it carries phone numbers).
 *
 * Written in plain ES2017 so the same old browsers the app supports can run it.
 */

var VERSION = 'v3';
var SHELL = 'tayari-shell-' + VERSION;
var DATA = 'tayari-data-' + VERSION;
var TILES = 'tayari-tiles-' + VERSION;
var VOICE = 'tayari-voice-' + VERSION;
var PAGES = ['/', '/hazards', '/alerts', '/report', '/basins'];
var DATA_LIMIT = 80;
var TILE_LIMIT = 600;
var VOICE_LIMIT = 80; // about six advisories, 1.5 MB
var API_WAIT_MS = 7000;
var PAGE_WAIT_MS = 4000;

var PRIVATE_API = /^\/api\/(auth|user|assistant|alerts\/history|chat)(\/|$)/;
var SPEECH_API = /^\/api\/speech\//;
var TILE_HOSTS = ['tiles.openfreemap.org'];
// The API's own address (src/lib/api-origin.js), called directly by the
// Firebase-hosted copy, which has no same-origin /api. Its reads are kept the
// same way.
var API_HOSTS = ['tayari-api.187.127.117.167.sslip.io'];

// ── Installing ──────────────────────────────────────────────────────────────

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(SHELL).then(function (cache) {
      return Promise.all(PAGES.map(function (page) { return savePage(cache, page); }))
        .then(function () { return cache.addAll(['/manifest.json', '/icon.svg']).catch(ignore); });
    }).then(function () {
      return self.skipWaiting();
    })
  );
});

/**
 * Save a page and every script and stylesheet it references. This is what makes
 * the very first visit work offline afterwards: the page loaded those files
 * before this worker existed to see them.
 */
function savePage(cache, page) {
  return fetch(page, { credentials: 'same-origin' }).then(function (res) {
    if (!res.ok) return null;
    return cache.put(page, res.clone())
      .then(function () { return res.text(); })
      .then(function (html) { return Promise.all(assetsIn(html).map(saveAsset)); });
  }).catch(ignore);

  function saveAsset(url) {
    return cache.match(url).then(function (hit) {
      return hit || cache.add(url).catch(ignore);
    });
  }
}

function assetsIn(html) {
  var pattern = /(?:src|href)="(\/_next\/static\/[^"]+)"/g;
  var assets = [];
  var match;
  while ((match = pattern.exec(html))) assets.push(match[1]);
  return assets;
}

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (names) {
      return Promise.all(names.filter(isOutdated).map(function (name) { return caches.delete(name); }));
    }).then(function () {
      return self.clients.claim();
    })
  );
});

function isOutdated(cacheName) {
  return cacheName.indexOf('tayari-') === 0 && [SHELL, DATA, TILES, VOICE].indexOf(cacheName) === -1;
}

// ── Small helpers ───────────────────────────────────────────────────────────

/** For work nobody waits on: a failure leaves things as they were. */
function ignore() {}

/** Resolves to null after a while; raced against the network. */
function timeout(ms) {
  return new Promise(function (resolve) {
    setTimeout(function () { resolve(null); }, ms);
  });
}

/** The network's answer, or null when it fails or takes longer than `ms`. */
function within(ms, network) {
  return Promise.race([network.catch(function () { return null; }), timeout(ms)]);
}

/** Store a copy of a response, then drop the oldest entries over the limit. */
function save(cacheName, request, res, limit) {
  return caches.open(cacheName).then(function (cache) {
    return cache.put(request, res).then(function () {
      return limit ? trim(cache, limit) : null;
    });
  });
}

function trim(cache, limit) {
  return cache.keys().then(function (keys) {
    var extra = keys.slice(0, Math.max(0, keys.length - limit));
    return Promise.all(extra.map(function (key) { return cache.delete(key); }));
  });
}

/** Fetch, and keep a copy for when there is no network. */
function fetchAndSave(event, request, cacheName, limit) {
  return fetch(request).then(function (res) {
    if (res.status === 200) event.waitUntil(save(cacheName, request, res.clone(), limit).catch(ignore));
    return res;
  });
}

function withHeader(res, name, value) {
  var headers = new Headers(res.headers);
  headers.set(name, value);
  return res.blob().then(function (body) {
    return new Response(body, { status: res.status, statusText: res.statusText, headers: headers });
  });
}

// ── How each kind of request is answered ────────────────────────────────────

/** Risk data: the network, or a copy marked with when it was saved. */
function apiData(event, request) {
  var network = fetch(request).then(function (res) {
    if (res.ok) {
      event.waitUntil(
        withHeader(res.clone(), 'x-tayari-saved-at', new Date().toISOString())
          .then(function (copy) { return save(DATA, request, copy, DATA_LIMIT); })
          .catch(ignore)
      );
    }
    return res;
  });

  return caches.match(request, { cacheName: DATA }).then(function (stored) {
    // Nothing saved yet: the network is the only answer, however slow.
    if (!stored) return network;
    return within(API_WAIT_MS, network).then(function (res) {
      if (res && res.status < 500) return res;
      return withHeader(stored, 'x-tayari-offline', stored.headers.get('x-tayari-saved-at') || '');
    });
  });
}

/** A spoken clip never changes, so the device's copy is as good as a new one. */
function speechClip(event, request) {
  return caches.match(request, { cacheName: VOICE }).then(function (hit) {
    return hit || fetchAndSave(event, request, VOICE, VOICE_LIMIT);
  });
}

function page(event, request) {
  var network = fetchAndSave(event, request, SHELL);
  return within(PAGE_WAIT_MS, network).then(function (res) {
    if (res) return res;
    var path = new URL(request.url).pathname.replace(/(.)\/$/, '$1');
    return caches.match(request, { ignoreSearch: true })
      .then(function (hit) { return hit || caches.match(path, { cacheName: SHELL }); })
      .then(function (hit) { return hit || caches.match('/', { cacheName: SHELL }); })
      .then(function (hit) { return hit || network; });
  });
}

function staticAsset(event, request) {
  return caches.match(request).then(function (hit) {
    return hit || fetchAndSave(event, request, SHELL);
  });
}

/** Same-origin files that are not pages (navigation payloads, icons): network first. */
function other(event, request) {
  return fetchAndSave(event, request, SHELL).catch(function () {
    return caches.match(request, { ignoreSearch: true }).then(function (hit) {
      return hit || Response.error();
    });
  });
}

function tile(event, request) {
  return caches.match(request, { cacheName: TILES }).then(function (hit) {
    var network = fetchAndSave(event, request, TILES, TILE_LIMIT);
    if (!hit) return network;
    event.waitUntil(network.catch(ignore));
    return hit;
  });
}

// ── Choosing between them ───────────────────────────────────────────────────

/** The function that answers a request, or null to leave it to the browser. */
function answerFor(request) {
  var url = new URL(request.url);
  var ownOrigin = url.origin === self.location.origin;

  if (ownOrigin && request.mode === 'navigate') return page;
  if ((ownOrigin || API_HOSTS.indexOf(url.hostname) !== -1) && url.pathname.indexOf('/api/') === 0) {
    if (PRIVATE_API.test(url.pathname) || request.headers.get('authorization')) return null;
    return SPEECH_API.test(url.pathname) ? speechClip : apiData;
  }
  if (ownOrigin) {
    if (url.pathname.indexOf('/_next/static/') === 0) return staticAsset;
    if (url.pathname === '/sw.js' || url.pathname.indexOf('/lite') === 0) return null;
    return other;
  }
  return TILE_HOSTS.indexOf(url.hostname) !== -1 ? tile : null;
}

self.addEventListener('fetch', function (event) {
  if (event.request.method !== 'GET') return;
  var answer = answerFor(event.request);
  if (answer) event.respondWith(answer(event, event.request));
});

// ── Risk-rise notifications (backend app/services/push.py) ──────────────────

self.addEventListener('push', function (event) {
  var data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (e) {
    data = { title: 'Tayari', body: event.data ? event.data.text() : '' };
  }
  event.waitUntil(
    self.registration.showNotification(data.title || 'Tayari', {
      body: data.body || 'The risk has risen at one of your places.',
      icon: '/icon-192.png',
      badge: '/icon-192.png',
      tag: data.tag || 'tayari',
      renotify: true,
      data: { url: data.url || '/' },
    })
  );
});

self.addEventListener('notificationclick', function (event) {
  event.notification.close();
  var url = (event.notification.data && event.notification.data.url) || '/';
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function (wins) {
      for (var i = 0; i < wins.length; i++) {
        if ('focus' in wins[i]) {
          wins[i].navigate(url);
          return wins[i].focus();
        }
      }
      return self.clients.openWindow(url);
    })
  );
});
