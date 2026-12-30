/** How basins and community reports look on the map. See `useMarkers`. */

import { markerElement } from '@/features/map/useMarkers';
import { reportStatus } from '@/lib/constants';
import { assetUrl } from '@/lib/http';
import { escapeHtml, formatPercent } from '@/lib/text';

/** The chance of flooding, in a circle coloured by risk level. */
export function describeBasin(basin, onSelect) {
  const element = markerElement('map-basin', basin.name);
  const circle = document.createElement('div');
  circle.className = `map-basin-circle map-basin-circle--${basin.current_risk.toLowerCase()}`;
  circle.textContent = formatPercent(basin.flood_probability);
  element.appendChild(circle);
  element.addEventListener('click', onSelect);
  return { element };
}

/** A small dot, so reports do not compete with the basins. */
export function describeReport(report) {
  const { label, color } = reportStatus(report.status);
  const element = markerElement(
    'map-report',
    report.reporter_name ? `${label} — ${report.reporter_name}` : label
  );
  element.style.background = color;

  const photo = assetUrl(report.photo_url);
  const reporter = report.reporter_name ? `by ${report.reporter_name} · ` : '';
  const submitted = new Date(report.submitted_at).toLocaleString();
  const popupHtml = [
    `<strong>${label}</strong>`,
    report.description && `<div class="map-popup-meta">${escapeHtml(report.description)}</div>`,
    photo && `<img class="map-popup-photo" src="${escapeHtml(photo)}" alt="Report photo" loading="lazy"/>`,
    `<div class="map-popup-byline">${escapeHtml(reporter + submitted)}</div>`,
  ];
  return { element, popupHtml: popupHtml.filter(Boolean).join('') };
}
