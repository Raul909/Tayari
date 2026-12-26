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
// The API's own address, called directly by the Firebase-hosted copy (which
// has no same-origin /api); its reads are kept the same way.
var API_HOSTS = ['tayari-api.187.127.117.167.sslip.io'];

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(SHELL).then(function (cache) {
      // Each page, and every script and stylesheet it references. Fetching
      // them here is what makes the very first visit work offline afterwards:
      // the page loaded those files before this worker existed to see them.
      return Promise.all(
        PAGES.map(function (page) {
          return fetch(page, { credentials: 'same-origin' })
            .then(function (res) {
              if (!res.ok) return null;
              return cache.put(page, res.clone()).then(function () {
                return res.text();
              });
            })
            .then(function (html) {
              if (!html) return null;
              var assets = [];
              var re = /(?:src|href)="(\/_next\/static\/[^"]+)"/g;
              var m;
              while ((m = re.exec(html))) assets.push(m[1]);
              return Promise.all(
                assets.map(function (url) {
                  return cache.match(url).then(function (hit) {
                    return hit || cache.add(url).catch(function () {});
                  });
                })
              );
            })
            .catch(function () {});
        })
      ).then(function () {
        return cache.addAll(['/manifest.json', '/icon.svg']).catch(function () {});
      });
    }).then(function () {
      return self.skipWaiting();
    })
  );
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(
        keys.map(function (key) {
          if (key.indexOf('tayari-') === 0 && [SHELL, DATA, TILES, VOICE].indexOf(key) === -1) {
            return caches.delete(key);
          }
          return null;
        })
      );
    }).then(function () {
      return self.clients.claim();
    })
  );
});

function timeout(ms) {
  return new Promise(function (resolve) {
    setTimeout(function () { resolve(null); }, ms);
  });
}

function trim(cacheName, limit) {
  return caches.open(cacheName).then(function (cache) {
    return cache.keys().then(function (keys) {
      if (keys.length <= limit) return null;
      return Promise.all(keys.slice(0, keys.length - limit).map(function (k) { return cache.delete(k); }));
    });
  });
}

/** A stored response, re-labelled as coming from this device. */
function markOffline(res) {
  var headers = new Headers(res.headers);
  headers.set('x-tayari-offline', headers.get('x-tayari-saved-at') || '');
  return res.blob().then(function (body) {
    return new Response(body, { status: res.status, statusText: res.statusText, headers: headers });
  });
}

function stamp(res) {
  var headers = new Headers(res.headers);
  headers.set('x-tayari-saved-at', new Date().toISOString());
  return res.clone().blob().then(function (body) {
    return new Response(body, { status: res.status, statusText: res.statusText, headers: headers });
  });
}

function apiData(event, request) {
  var network = fetch(request).then(function (res) {
    if (res.ok) {
      var save = stamp(res).then(function (copy) {
        return caches.open(DATA).then(function (cache) {
          return cache.put(request, copy);
        });
      }).then(function () { return trim(DATA, DATA_LIMIT); });
      event.waitUntil(save.catch(function () {}));
    }
    return res;
  });

  return caches.match(request, { cacheName: DATA }).then(function (stored) {
    if (!stored) {
      // Nothing saved yet: the network is the only answer, however slow.
      return network;
    }
    // A copy exists: give the network a fair chance, then fall back to it.
    return Promise.race([network.catch(function () { return null; }), timeout(API_WAIT_MS)]).then(function (res) {
      if (res && res.status < 500) return res;
      return markOffline(stored);
    });
  });
}

/** A spoken clip never changes, so the device's copy is as good as a new one. */
function speechClip(event, request) {
  return caches.open(VOICE).then(function (cache) {
    return cache.match(request).then(function (hit) {
      return hit || fetch(request).then(function (res) {
        if (res.status === 200) {
          event.waitUntil(cache.put(request, res.clone()).then(function () {
            return trim(VOICE, VOICE_LIMIT);
          }).catch(function () {}));
        }
        return res;
      });
    });
  });
}

function page(event, request) {
  var network = fetch(request).then(function (res) {
    if (res.ok) {
      var copy = res.clone();
      event.waitUntil(caches.open(SHELL).then(function (cache) { return cache.put(request, copy); }));
    }
    return res;
  });
  return Promise.race([network.catch(function () { return null; }), timeout(PAGE_WAIT_MS)]).then(function (res) {
    if (res) return res;
    var url = new URL(request.url);
    var path = url.pathname.length > 1 ? url.pathname.replace(/\/$/, '') : '/';
    return caches.match(request, { ignoreSearch: true })
      .then(function (hit) { return hit || caches.match(path, { cacheName: SHELL }); })
      .then(function (hit) { return hit || caches.match('/', { cacheName: SHELL }); })
      .then(function (hit) { return hit || network; });
  });
}

function staticAsset(request) {
  return caches.match(request).then(function (hit) {
    return hit || fetch(request).then(function (res) {
      if (res.ok) {
        var copy = res.clone();
        caches.open(SHELL).then(function (cache) { cache.put(request, copy); });
      }
      return res;
    });
  });
}

/** Same-origin files that are not pages (navigation payloads, icons): network first. */
function other(event, request) {
  return fetch(request).then(function (res) {
    if (res.ok) {
      var copy = res.clone();
      event.waitUntil(caches.open(SHELL).then(function (cache) { return cache.put(request, copy); }));
    }
    return res;
  }).catch(function () {
    return caches.match(request, { ignoreSearch: true }).then(function (hit) {
      return hit || Response.error();
    });
  });
}

function tile(event, request) {
  return caches.open(TILES).then(function (cache) {
    return cache.match(request).then(function (hit) {
      var refresh = fetch(request).then(function (res) {
        if (res.ok) {
          return cache.put(request, res.clone()).then(function () {
            trim(TILES, TILE_LIMIT);
            return res;
          });
        }
        return res;
      });
      if (hit) {
        event.waitUntil(refresh.catch(function () {}));
        return hit;
      }
      return refresh;
    });
  });
}

self.addEventListener('fetch', function (event) {
  var request = event.request;
  if (request.method !== 'GET') return;
  var url = new URL(request.url);

  if (url.origin === self.location.origin) {
    if (request.mode === 'navigate') {
      event.respondWith(page(event, request));
      return;
    }
    if (url.pathname.indexOf('/_next/static/') === 0) {
      event.respondWith(staticAsset(request));
      return;
    }
    if (url.pathname.indexOf('/api/') === 0) {
      if (PRIVATE_API.test(url.pathname) || request.headers.get('authorization')) return;
      event.respondWith(SPEECH_API.test(url.pathname) ? speechClip(event, request) : apiData(event, request));
      return;
    }
    if (url.pathname === '/sw.js' || url.pathname.indexOf('/lite') === 0) return;
    event.respondWith(other(event, request));
    return;
  }

  if (API_HOSTS.indexOf(url.hostname) !== -1 && url.pathname.indexOf('/api/') === 0) {
    if (PRIVATE_API.test(url.pathname) || request.headers.get('authorization')) return;
    event.respondWith(SPEECH_API.test(url.pathname) ? speechClip(event, request) : apiData(event, request));
    return;
  }

  if (TILE_HOSTS.indexOf(url.hostname) !== -1) {
    event.respondWith(tile(event, request));
  }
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
