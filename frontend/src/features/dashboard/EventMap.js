import { useCallback, useMemo } from 'react';
import { useLiveEvents } from '@/features/hazards/useLiveEvents';
import MapCanvas from '@/features/map/MapCanvas';
import { markerElement, useMarkers } from '@/features/map/useMarkers';
import { RISK_COLORS } from '@/lib/constants';
import { placeLabel } from '@/lib/place';
import { timeAgo } from '@/lib/time';
import { describeQuake, describeVolcano } from './event-markers';

/** The place being looked at, among this week's earthquakes and eruptions. */
export default function EventMap({ view, place, level }) {
  const events = useLiveEvents();
  const pinned = useMemo(() => (place ? [place] : []), [place]);

  const describePlace = useCallback(
    (item) => {
      const element = markerElement('map-you', placeLabel(item));
      if (level) element.style.background = RISK_COLORS[level];
      return { element };
    },
    [level]
  );

  useMarkers(view.map, events?.earthquakes, describeQuake);
  useMarkers(view.map, events?.volcanoes, describeVolcano);
  useMarkers(view.map, pinned, describePlace);

  return (
    <MapCanvas view={view} label="Map of live earthquakes and volcanoes">
      {view.map && events && <Legend events={events} place={place} />}
    </MapCanvas>
  );
}

function Legend({ events, place }) {
  return (
    <div className="map-legend" aria-label="Map key">
      <p className="map-legend-title">Live events worldwide</p>
      <ul>
        <LegendItem mark="legend-quake-recent">Earthquake in the last 24 hours</LegendItem>
        <LegendItem mark="legend-quake">Earthquake this week (M4.5+, size = strength)</LegendItem>
        <LegendItem mark="legend-volcano">Erupting volcano</LegendItem>
        {place && <LegendItem mark="legend-you">{place.name || 'Your place'}</LegendItem>}
      </ul>
      {events.generated_at && (
        <p className="map-legend-time">
          Updated {timeAgo(events.generated_at)}
          {events.unavailable?.length > 0 && ' · volcano feed unavailable'}
        </p>
      )}
    </div>
  );
}

function LegendItem({ mark, children }) {
  return (
    <li>
      <span className={mark} aria-hidden="true" />
      {children}
    </li>
  );
}
