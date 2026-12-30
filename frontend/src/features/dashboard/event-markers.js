/** How live events look on the map. See `useMarkers`. */

import { iconSvg } from '@/components/Icon';
import { markerElement } from '@/features/map/useMarkers';
import { escapeHtml } from '@/lib/text';
import { isRecent, shortDateTime, timeAgo } from '@/lib/time';

const QUAKE_PX = { min: 8, max: 34, perMagnitude: 7 };

/** A circle that grows with the magnitude: 10 px for M4.5, 28 px for M7. */
function quakeSize(magnitude) {
  const size = (magnitude - 3) * QUAKE_PX.perMagnitude;
  return `${Math.max(QUAKE_PX.min, Math.min(QUAKE_PX.max, size))}px`;
}

function popup(title, lines, meta) {
  return (
    [`<strong>${escapeHtml(title)}</strong>`, ...lines.map(escapeHtml)].join('<br/>') +
    `<br/><span class="map-popup-meta">${escapeHtml(meta.filter(Boolean).join(' · '))}</span>`
  );
}

export function describeQuake(quake) {
  const magnitude = quake.magnitude || 0;
  const element = markerElement(`map-quake${isRecent(quake.occurred_at) ? ' is-recent' : ''}`, quake.title);
  element.style.width = quakeSize(magnitude);
  element.style.height = quakeSize(magnitude);

  const when = quake.occurred_at && `${timeAgo(quake.occurred_at)} (${shortDateTime(quake.occurred_at)})`;
  const depth = quake.depth_km != null && `${quake.depth_km.toFixed(0)} km deep`;
  return {
    element,
    popupHtml: popup(`M${magnitude.toFixed(1)} earthquake`, [quake.detail || quake.title], [when, depth]),
  };
}

export function describeVolcano(volcano) {
  const element = markerElement('map-volcano', volcano.title);
  element.innerHTML = iconSvg('volcano', 14);
  return { element, popupHtml: popup(volcano.name, [], [volcano.status, volcano.country]) };
}
