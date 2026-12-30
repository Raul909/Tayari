'use client';

import { useCallback, useEffect, useState } from 'react';
import AssistantPanel from '@/features/assistant/AssistantPanel';
import HazardDetail from '@/features/hazards/HazardDetail';
import { useHazardProfile } from '@/features/hazards/useHazardProfile';
import { useMap } from '@/features/map/useMap';
import { loadLastPlace } from '@/features/places/last-place';
import LocationBar from '@/features/places/LocationBar';
import SavedPlacesBar from '@/features/places/SavedPlacesBar';
import { markPlaceSeen } from '@/features/places/seen-levels';
import { useSavedPlaces } from '@/features/places/useSavedPlaces';
import { useEscapeKey } from '@/hooks/useEscapeKey';
import { hazardMeta } from '@/lib/hazard-meta';
import { placeFromQuery } from '@/lib/place';
import { isPhoneScreen } from '@/lib/screen';
import EventMap from './EventMap';
import HazardList from './HazardList';
import StatusCard from './StatusCard';
import Welcome from './Welcome';

const PLACE_ZOOM = 7;

// On desktop the hazard panel is docked over the map's left 400 px; padding
// keeps the place being looked at centred in the visible part.
const PANEL_PADDING = { left: 400, top: 0, right: 0, bottom: 0 };

/** Opens on the last place, or on the whole world. */
function openingMapOptions() {
  const place = loadLastPlace();
  return {
    ...(place
      ? { center: [place.longitude, place.latitude], zoom: 6 }
      : { center: [20, 15], zoom: 1.4 }),
    padding: isPhoneScreen() ? undefined : PANEL_PADDING,
  };
}

/** The place in a notification's or shared link's address, which is then cleared. */
function takeLinkedPlace() {
  const place = placeFromQuery(new URLSearchParams(window.location.search));
  if (place) window.history.replaceState(null, '', window.location.pathname);
  return place;
}

/**
 * The home page: what threatens this place, and what to do about it.
 *
 * There is no sign-in gate and no automatic location prompt. Every feature
 * works signed out, and a permission dialog shown before the app has explained
 * itself gets refused, which the browser remembers far longer than the visit.
 */
export default function HazardDashboard() {
  const { place, profile, minutesOld, loading, error, choose, retry } = useHazardProfile();
  const savedPlaces = useSavedPlaces();
  const mapView = useMap(openingMapOptions);
  const [selectedHazard, setSelectedHazard] = useState(null);
  const selected = profile?.hazards.find((risk) => risk.hazard === selectedHazard);

  useEffect(() => {
    const place = takeLinkedPlace() || loadLastPlace();
    if (place) choose(place);
  }, [choose]);

  useEffect(() => {
    if (profile) markPlaceSeen(place, profile.overall_risk);
  }, [place, profile]);

  const closeDetail = useCallback(() => setSelectedHazard(null), []);

  function goTo(target) {
    closeDetail();
    choose(target);
    mapView.flyTo(target, PLACE_ZOOM);
  }

  return (
    <div className="main-content dashboard">
      <section className="hazard-panel animate-fade-in" aria-label="Hazards at your location">
        <LocationBar location={place} onSelect={goTo} busy={loading} />
        <SavedPlacesBar places={savedPlaces.places} current={place} onSelect={goTo} />

        {!place && <Welcome onSelect={goTo} />}
        {loading && !profile && <LoadingSkeleton />}
        {error && !loading && <LoadError message={error} onRetry={retry} />}

        {profile && (
          <>
            <StatusCard
              profile={profile}
              minutesOld={minutesOld}
              loading={loading}
              place={place}
              savedPlaces={savedPlaces}
              onSelectHazard={setSelectedHazard}
            />
            <HazardList profile={profile} selected={selectedHazard} onSelect={setSelectedHazard} />
            <AssistantPanel place={place} />
          </>
        )}
      </section>

      <EventMap view={mapView} place={place} level={profile?.overall_risk} />

      {selected && (
        <DetailSheet label={hazardMeta(selectedHazard).label} onClose={closeDetail}>
          <HazardDetail
            risk={selected}
            place={place}
            languages={profile.languages}
            onClose={closeDetail}
          />
        </DetailSheet>
      )}
    </div>
  );
}

function LoadingSkeleton() {
  return (
    <div className="hazard-skeleton" aria-busy="true" aria-live="polite">
      <span className="visually-hidden">Checking nine hazards…</span>
      <div className="skeleton skeleton--banner" />
      <div className="skeleton skeleton--row" />
      <div className="skeleton skeleton--row" />
      <div className="skeleton skeleton--row" />
      <div className="skeleton skeleton--row" />
    </div>
  );
}

function LoadError({ message, onRetry }) {
  return (
    <div className="notice notice--error" role="alert">
      <p>{message}</p>
      <button type="button" className="btn btn-secondary btn-sm" onClick={onRetry}>
        Try again
      </button>
    </div>
  );
}

/** A panel beside the map; on phones it covers the screen, so the page behind it must not scroll. */
function DetailSheet({ label, onClose, children }) {
  useEscapeKey(onClose);

  useEffect(() => {
    if (!isPhoneScreen()) return undefined;
    document.body.classList.add('sheet-open');
    return () => document.body.classList.remove('sheet-open');
  }, []);

  return (
    <div className="side-panel" role="dialog" aria-modal="false" aria-label={`${label} details`}>
      {children}
    </div>
  );
}
