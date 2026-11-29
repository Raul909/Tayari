'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import 'maplibre-gl/dist/maplibre-gl.css';
import AssistantPanel from '@/components/AssistantPanel';
import SavedPlacesBar, { markPlaceSeen } from '@/components/SavedPlacesBar';
import HazardCard from '@/components/HazardCard';
import Icon, { iconSvg } from '@/components/Icon';
import HazardDetail from '@/components/HazardDetail';
import LocationBar from '@/components/LocationBar';
import { useToast } from '@/components/Toast';
import { MAP_STYLE_URL, RISK_COLORS } from '@/lib/constants';
import { EXAMPLE_PLACES, RISK_WORDS } from '@/lib/hazard-meta';
import {
  fetchHazardProfile,
  fetchLiveEvents,
  hazardMeta,
  loadLocation,
  placeLabel,
  reverseGeocode,
  saveLocation,
} from '@/lib/hazards';
import { getDeviceTier, loadMapLibrary, mapOptionsForTier, onIdle, TIERS } from '@/lib/perf';
import { useAuth } from '@/lib/auth';
import { samePlace, useSavedPlaces } from '@/lib/places';
import { isRecent, shortDateTime, timeAgo } from '@/lib/time';

const LEVEL_NAMES = { LOW: 'Low', MODERATE: 'Moderate', HIGH: 'High', EXTREME: 'Extreme' };

/**
 * The multi-hazard dashboard.
 *
 * Tayari used to open on a map of eight river basins, which answered "is the
 * Shabelle about to flood?" and nothing else. It now opens on a location and
 * asks the question people actually have: what threatens where I am, and what
 * should I do about it?
 *
 * The eight calibrated basins have not gone anywhere — they live at /basins and
 * remain the more trustworthy answer for the places they cover.
 */
export default function HazardDashboard() {
  const mapRef = useRef(null);
  const mapInstance = useRef(null);
  const maplibreRef = useRef(null);
  const eventMarkers = useRef([]);
  const locationMarker = useRef(null);
  const resizeObserverRef = useRef(null);
  const mapInitStarted = useRef(false);
  const mapTier = useRef(TIERS.HIGH);
  // Monotonic token so a slow profile response cannot overwrite a newer one.
  const profileId = useRef(0);

  const [location, setLocation] = useState(null);
  const [profile, setProfile] = useState(null);
  // Minutes since the server assessed this profile; see `minutesOld`.
  const [staleMinutes, setStaleMinutes] = useState(0);
  const [selected, setSelected] = useState(null);
  const [events, setEvents] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [mapReady, setMapReady] = useState(false);
  const [deferMap, setDeferMap] = useState(false);

  const { notify } = useToast();
  const { openSignIn } = useAuth();
  const { places, save: savePlace, remove: removePlace, isSaved } = useSavedPlaces();

  // ── Location → profile ──────────────────────────────────────────────────

  const loadProfile = useCallback(
    async (target) => {
      const id = ++profileId.current;
      setLoading(true);
      setError(null);
      try {
        // Name the coordinate here rather than server-side: the free
        // reverse-geocoder is licensed for browsers only. Run alongside the
        // assessment rather than before it — it is a label, and it must never
        // delay the hazard data or fail the request.
        let named = target;
        if (!target.name) {
          const [data, place] = await Promise.all([
            fetchHazardProfile(target),
            reverseGeocode(target.latitude, target.longitude),
          ]);
          if (id !== profileId.current) return;
          named = place ? { ...target, ...place } : target;
          setProfile(data);
          setStaleMinutes(minutesOld(data.generated_at));
          setSelected(null);
          const resolved = { ...named, ...data.location, ...(place || {}) };
          setLocation(resolved);
          saveLocation(resolved);
          return;
        }

        const data = await fetchHazardProfile(target);
        if (id !== profileId.current) return;
        markPlaceSeen(target, data.overall_risk);
        setProfile(data);
        setStaleMinutes(minutesOld(data.generated_at));
        setSelected(null);
        const resolved = { ...target, ...data.location, name: target.name };
        setLocation(resolved);
        saveLocation(resolved);
      } catch (e) {
        if (id !== profileId.current) return;
        const message =
          e.status === 502
            ? 'The hazard data feeds are not responding. Please try again in a moment.'
            : 'Could not assess this location. Please check your connection and try again.';
        setError(message);
        notify({ type: 'error', title: 'Assessment failed', message });
      } finally {
        if (id === profileId.current) setLoading(false);
      }
    },
    [notify]
  );

  const handleSelectLocation = useCallback(
    (place) => {
      setLocation(place);
      setProfile(null);
      loadProfile(place);
      if (mapInstance.current) {
        mapInstance.current.flyTo({
          center: [place.longitude, place.latitude],
          zoom: 7,
          duration: 1400,
          essential: true,
        });
      }
    },
    [loadProfile]
  );

  // Restore the last place on load. No automatic geolocation prompt: a
  // permission dialog before the app has shown what it is for gets refused, and
  // a refusal is remembered by the browser far longer than the visit.
  useEffect(() => {
    // A link to a place (a notification, a shared link): ?lat=&lon=&name=
    const params = new URLSearchParams(window.location.search);
    const lat = Number(params.get('lat'));
    const lon = Number(params.get('lon'));
    if (params.has('lat') && Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180) {
      const linked = {
        latitude: lat,
        longitude: lon,
        name: params.get('name') || undefined,
        country: params.get('country') || undefined,
        country_code: params.get('country_code') || undefined,
      };
      window.history.replaceState(null, '', window.location.pathname);
      // Saved first, so the map (which starts from the saved place) opens on it.
      saveLocation(linked);
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setLocation(linked);
      if (mapInstance.current) {
        mapInstance.current.flyTo({ center: [linked.longitude, linked.latitude], zoom: 7, essential: true });
      }
      loadProfile(linked);
      return;
    }
    const saved = loadLocation();
    if (saved) {
      // Reading localStorage is exactly the "synchronize with an external
      // system" case the rule exists to allow; it just cannot see that from
      // here. Setting the location before the profile arrives means the bar
      // shows the place name immediately rather than after the round-trip.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setLocation(saved);
      loadProfile(saved);
    }
  }, [loadProfile]);

  // Live worldwide events for the map. Non-fatal — the map degrades to no pins.
  useEffect(() => {
    fetchLiveEvents({ minMagnitude: 4.5, days: 7 })
      .then(setEvents)
      .catch(() => setEvents(null));
  }, []);

  // ── Map ─────────────────────────────────────────────────────────────────

  const initMap = useCallback(async () => {
    if (mapInitStarted.current || mapInstance.current || !mapRef.current) return;
    mapInitStarted.current = true;
    setDeferMap(false);

    try {
      const maplibregl = await loadMapLibrary();
      maplibreRef.current = maplibregl;
      if (!mapRef.current) {
        mapInitStarted.current = false;
        return;
      }

      const saved = loadLocation();
      const map = new maplibregl.Map({
        container: mapRef.current,
        style: MAP_STYLE_URL,
        center: saved ? [saved.longitude, saved.latitude] : [20, 15],
        zoom: saved ? 6 : 1.4,
        attributionControl: true,
        cooperativeGestures: true,
        pitchWithRotate: false,
        dragRotate: false,
        maxPitch: 0,
        failIfMajorPerformanceCaveat: false,
        trackResize: true,
        ...mapOptionsForTier(mapTier.current),
      });

      // On desktop the hazard panel is docked over the map's left 400 px;
      // padding keeps the place being looked at centred in the visible part.
      if (window.matchMedia('(min-width: 769px)').matches) {
        map.setPadding({ left: 400, top: 0, right: 0, bottom: 0 });
      }
      map.addControl(new maplibregl.NavigationControl(), 'bottom-right');
      map.once('load', () => setMapReady(true));
      mapInstance.current = map;

      // The side panel changes the container width; MapLibre does not notice on
      // its own and the view drifts toward a corner until told to resize.
      let frame;
      const observer = new ResizeObserver(() => {
        if (frame) cancelAnimationFrame(frame);
        frame = requestAnimationFrame(() => map.resize());
      });
      observer.observe(mapRef.current);
      resizeObserverRef.current = observer;
    } catch (e) {
      console.error('Failed to initialize map:', e);
      mapInitStarted.current = false;
    }
  }, []);

  useEffect(() => {
    const tier = getDeviceTier();
    mapTier.current = tier;
    if (tier === TIERS.LOW) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setDeferMap(true);
      return;
    }
    return onIdle(() => initMap(), tier === TIERS.HIGH ? 800 : 2000);
  }, [initMap]);

  useEffect(
    () => () => {
      if (resizeObserverRef.current) {
        resizeObserverRef.current.disconnect();
        resizeObserverRef.current = null;
      }
      if (mapInstance.current) {
        mapInstance.current.remove();
        mapInstance.current = null;
      }
    },
    []
  );

  // Live event pins: earthquakes sized by magnitude, volcanoes as markers.
  useEffect(() => {
    if (!mapInstance.current || !mapReady || !events) return;
    const maplibregl = maplibreRef.current;
    if (!maplibregl) return;

    eventMarkers.current.forEach((m) => m.remove());
    eventMarkers.current = [];

    (events.earthquakes || []).forEach((quake) => {
      const magnitude = quake.magnitude || 0;
      // Area, not radius, scales with magnitude — a linear radius makes an M7
      // look only slightly worse than an M5, which is the opposite of true.
      const size = Math.max(8, Math.min(34, (magnitude - 3) * 7));
      const el = document.createElement('div');
      el.className = `map-quake${isRecent(quake.occurred_at) ? ' is-recent' : ''}`;
      el.style.width = `${size}px`;
      el.style.height = `${size}px`;
      el.title = quake.title;

      const where = quake.detail || quake.title;
      const when = quake.occurred_at ? `${timeAgo(quake.occurred_at)} (${shortDateTime(quake.occurred_at)})` : '';
      const marker = new maplibregl.Marker({ element: el })
        .setLngLat([quake.longitude, quake.latitude])
        .setPopup(
          new maplibregl.Popup({ offset: 10, closeButton: false }).setHTML(
            `<strong>M${escapeHtml(magnitude.toFixed(1))} earthquake</strong><br/>` +
              `${escapeHtml(where)}<br/>` +
              `<span style="color:#61666e">${escapeHtml(when)}${
                quake.depth_km != null ? ` · ${quake.depth_km.toFixed(0)} km deep` : ''
              }</span>`
          )
        )
        .addTo(mapInstance.current);
      eventMarkers.current.push(marker);
    });

    (events.volcanoes || []).forEach((volcano) => {
      const el = document.createElement('div');
      el.className = 'map-volcano';
      el.innerHTML = iconSvg('volcano', 14);
      el.title = volcano.title;

      const marker = new maplibregl.Marker({ element: el })
        .setLngLat([volcano.longitude, volcano.latitude])
        .setPopup(
          new maplibregl.Popup({ offset: 10, closeButton: false }).setHTML(
            `<strong>${escapeHtml(volcano.name)}</strong><br/>` +
              `<span style="color:#6b6558">${escapeHtml(volcano.status)}${
                volcano.country ? ` · ${escapeHtml(volcano.country)}` : ''
              }</span>`
          )
        )
        .addTo(mapInstance.current);
      eventMarkers.current.push(marker);
    });
  }, [events, mapReady]);

  // The pin for wherever the user is asking about.
  useEffect(() => {
    if (!mapInstance.current || !mapReady || !location) return;
    const maplibregl = maplibreRef.current;
    if (!maplibregl) return;

    if (locationMarker.current) locationMarker.current.remove();

    const el = document.createElement('div');
    el.className = 'map-you';
    el.style.background = profile ? RISK_COLORS[profile.overall_risk] : '#23211c';
    el.title = placeLabel(location);

    locationMarker.current = new maplibregl.Marker({ element: el })
      .setLngLat([location.longitude, location.latitude])
      .addTo(mapInstance.current);
  }, [location, profile, mapReady]);

  // Escape closes the open hazard, and on phones — where the detail is a
  // full-screen sheet — the page underneath must not scroll behind it.
  useEffect(() => {
    if (!selected) return;
    const onKey = (e) => e.key === 'Escape' && setSelected(null);
    document.addEventListener('keydown', onKey);
    const phone = window.matchMedia('(max-width: 768px)').matches;
    if (phone) document.body.classList.add('sheet-open');
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.classList.remove('sheet-open');
    };
  }, [selected]);

  // ── Render ──────────────────────────────────────────────────────────────
  //
  // No sign-in gate. The dashboard used to open on a welcome card asking people
  // to sign in or "continue as guest" — on every visit, because the choice was
  // never remembered — before showing anything at all. Every feature here works
  // signed out, so the first screen is now the one question that matters, and
  // sign-in waits in the header for the people who want it.

  const overall = profile?.overall_risk?.toLowerCase();
  const top = profile?.hazards?.[0];

  return (
    <div className="main-content dashboard">
      <section className="hazard-panel animate-fade-in" aria-label="Hazards at your location">
        <LocationBar location={location} onSelect={handleSelectLocation} busy={loading} />

        <SavedPlacesBar
          places={places}
          current={location}
          notify={notify}
          onSelect={(p) => handleSelectLocation({ ...p, id: undefined })}
        />

        {!location && !loading && (
          <div className="hazard-empty">
            <h1 className="hazard-empty-title">What could affect where you are?</h1>
            <p className="hazard-empty-text">
              Tayari checks floods, earthquakes, tsunami, volcanoes, storms, heat, wildfire,
              drought and landslides against live data for any place on Earth, and tells you
              what to do about the ones that matter. No account needed.
            </p>
            <p className="hazard-empty-hint">Search above, use your location, or start with one of these:</p>
            <ul className="example-places">
              {EXAMPLE_PLACES.map((place) => (
                <li key={place.name}>
                  <button type="button" className="text-button" onClick={() => handleSelectLocation(place)}>
                    {place.name}, {place.country}
                    <Icon name="arrow_forward" size={16} />
                  </button>
                </li>
              ))}
            </ul>
            <p className="hazard-empty-lite">
              Slow connection or an older phone? <a href="/lite">Use the text-only version</a>.
            </p>
          </div>
        )}

        {loading && !profile && (
          <div className="hazard-skeleton" aria-busy="true" aria-live="polite">
            <span className="visually-hidden">Checking nine hazards…</span>
            <div className="skeleton skeleton--banner" />
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="skeleton skeleton--row" />
            ))}
          </div>
        )}

        {error && !loading && (
          <div className="notice notice--error" role="alert">
            <p>{error}</p>
            {location && (
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => loadProfile(location)}>
                Try again
              </button>
            )}
          </div>
        )}

        {profile && (
          <>
            <div className={`status status--${overall}`} role="status" aria-live="polite">
              <div className="status-row">
                <span className={`level level--${overall}`}>
                  <span className="level-mark" aria-hidden="true" />
                  {LEVEL_NAMES[profile.overall_risk] || profile.overall_risk} risk
                </span>
                <span className="status-time">
                  {loading ? 'Updating…' : sourceLine(profile)}
                </span>
              </div>
              <p className="status-action">{RISK_WORDS[profile.overall_risk]}</p>
              <p className="status-headline">{profile.headline}</p>
              {(profile.__source || staleMinutes >= 10) && (
                <p className="status-note">
                  {profile.__source?.kind === 'device'
                    ? `This is the last check saved on this device, from ${formatAge(staleMinutes)} ago. It will update when you are back online.`
                    : `Live data is not responding, so this is Tayari's last good check, from ${formatAge(staleMinutes)} ago.`}
                </p>
              )}
              {profile.partial && !profile.__source && (
                <p className="status-note">
                  Some data sources did not respond. Hazards marked &ldquo;last known&rdquo; show
                  the most recent check instead.
                </p>
              )}
              <div className="status-actions">
                {top && top.risk_level !== 'LOW' && (
                  <button type="button" className="btn btn-primary btn-sm" onClick={() => setSelected(top)}>
                    What to do about {hazardMeta(top.hazard).short.toLowerCase()}
                    <Icon name="arrow_forward" size={16} />
                  </button>
                )}
                {location && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    aria-pressed={isSaved(location)}
                    onClick={async () => {
                      try {
                        if (isSaved(location)) await removePlace(location);
                        else await savePlace(location);
                      } catch (e) {
                        notify({ type: 'error', title: 'Could not update your places', message: e.message });
                      }
                    }}
                  >
                    <Icon name={isSaved(location) ? 'bookmark_added' : 'bookmark'} size={16} />
                    {isSaved(location) ? 'Saved' : 'Save place'}
                  </button>
                )}
              </div>
            </div>

            <div className="hazard-list-head">
              <h2 className="section-title">Hazards checked here</h2>
              <span className="section-meta">{profile.hazards.length} of 9 apply</span>
            </div>
            <ul className="hazard-list">
              {profile.hazards.map((risk) => (
                <li key={risk.hazard}>
                  <HazardCard
                    risk={risk}
                    active={selected?.hazard === risk.hazard}
                    onSelect={setSelected}
                  />
                </li>
              ))}
            </ul>

            {profile.screened_out.length > 0 && (
              <p className="hazard-screened">
                Not relevant here: {profile.screened_out.map((h) => hazardMeta(h).short).join(', ')}.
                There is no physical basis for these at this location.
              </p>
            )}

            {location && (
              <AssistantPanel
                location={{ ...location, ...profile.location, name: location.name || profile.location?.name }}
                onSignIn={openSignIn}
              />
            )}
          </>
        )}
      </section>

      <div className="map-container" aria-label="Map of live earthquakes and volcanoes">
        <div ref={mapRef} style={{ position: 'absolute', inset: 0, width: '100%' }} />

        {mapReady && events && (
          <div className="map-legend" aria-label="Map key">
            <p className="map-legend-title">Live events worldwide</p>
            <ul>
              <li><span className="legend-quake-recent" aria-hidden="true" />Earthquake in the last 24 hours</li>
              <li><span className="legend-quake" aria-hidden="true" />Earthquake this week (M4.5+, size = strength)</li>
              <li><span className="legend-volcano" aria-hidden="true" />Erupting volcano</li>
              {location && <li><span className="legend-you" aria-hidden="true" />{location.name || 'Your place'}</li>}
            </ul>
            {events.generated_at && (
              <p className="map-legend-time">
                Updated {timeAgo(events.generated_at)}
                {events.unavailable?.length ? ' · volcano feed unavailable' : ''}
              </p>
            )}
          </div>
        )}

        {!mapReady && (
          <div className="map-placeholder">
            {deferMap ? (
              <div className="map-placeholder-inner">
                <Icon name="map" size={36} className="map-placeholder-icon" />
                <p className="map-placeholder-text">
                  The interactive map uses about 1&nbsp;MB of data.
                </p>
                <button className="btn btn-primary btn-sm" onClick={initMap}>
                  Load map
                </button>
              </div>
            ) : (
              <div className="map-placeholder-inner">
                <div className="spinner" />
                <span className="map-placeholder-text">Loading map…</span>
              </div>
            )}
          </div>
        )}
      </div>

      {selected && profile && (
        <div
          className="side-panel"
          role="dialog"
          aria-modal="false"
          aria-label={`${hazardMeta(selected.hazard).label} details`}
        >
          <HazardDetail
            risk={selected}
            location={{ ...profile.location, languages: profile.languages }}
            onClose={() => setSelected(null)}
          />
        </div>
      )}
    </div>
  );
}

// How old an assessment is. A fresh answer is seconds old; one the edge gateway
// kept from before an outage (edge/gateway.js, stale-if-error) can be hours old,
// and the reader needs to know that before acting on it.
function minutesOld(generatedAt) {
  const at = Date.parse(generatedAt);
  return Number.isFinite(at) ? Math.max(0, Math.floor((Date.now() - at) / 60000)) : 0;
}

/** "Checked 14:05", with the date when it was not today. */
function sourceLine(profile) {
  const at = new Date(profile.generated_at);
  if (Number.isNaN(at.getTime())) return '';
  const today = new Date().toDateString() === at.toDateString();
  const time = at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  const when = today ? time : `${at.toLocaleDateString([], { day: 'numeric', month: 'short' })}, ${time}`;
  if (profile.__source?.kind === 'device') return `Saved copy · checked ${when}`;
  if (profile.__source?.kind === 'server') return `Last good check · ${when}`;
  return `Checked ${when}`;
}

function formatAge(minutes) {
  if (minutes < 1) return 'less than a minute';
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? '' : 's'}`;
  const hours = Math.round(minutes / 60);
  return `${hours} hour${hours === 1 ? '' : 's'}`;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
