import { hazardMeta, isQuietButExposed, onsetLabel, RISK_WORDS } from '../../../src/lib/hazard-meta.js';
import { placeFromQuery, placeQuery } from '../../../src/lib/place.js';
import { queryString } from '../../../src/lib/text.js';
import { callApi, failurePage, staleNote } from '../api.js';
import { hazardLabel, html, levelText, page, redirect, searchForm } from '../html.js';
import { areaLink, hazardLink, placeName } from '../places.js';

/** /lite/area?lat=…&lon=…: the hazards at a place. */
export async function areaPage(visit) {
  const place = placeFromQuery(visit.url.searchParams);
  if (!place) return redirect(visit.request, '/lite');
  const name = placeName(place);

  const result = await callApi(visit, `/api/hazards?${queryString(placeQuery(place))}`);
  if (!result.ok) return failurePage(name, result, areaLink(place));

  const profile = result.data;
  const level = profile.overall_risk;
  const screenedOut = profile.screened_out.map((hazard) => hazardMeta(hazard).short).join(', ');

  return page(
    name,
    html`<p class="muted">Showing</p><h1>${name}</h1>
${staleNote(result)}
<div class="box">${levelText(level, RISK_WORDS[level])}<br>${profile.headline}</div>
${profile.partial && html`<p class="muted">Some data feeds did not respond, so a hazard may be missing.</p>`}
<h2>${profile.hazards.length} hazards checked</h2><p class="muted">Choose one for what to do.</p>
<ol>${profile.hazards.map((risk) => hazardItem(risk, place))}</ol>
${screenedOut && html`<p class="muted">Not relevant here: ${screenedOut}. Tayari checked and found no physical basis for these at this location.</p>`}
<p><small>Checked ${utcTime(profile.generated_at)}.</small></p>
<h2>Check somewhere else</h2>${searchForm()}`
  );
}

function hazardItem(risk, place) {
  const notes = [
    onsetLabel(risk.onset),
    isQuietButExposed(risk) && 'Exposed area, quiet right now',
    risk.degraded && 'Partial data',
  ];
  return html`<li><a href="${hazardLink(risk.hazard, place)}"><b>${hazardLabel(risk.hazard)}</b></a> ${levelText(risk.risk_level)}<br>${risk.headline}<br><small>${notes.filter(Boolean).join(' · ')}</small></li>`;
}

/** "29 Nov 2026, 14:05 UTC". The reader's own time zone is not known here. */
function utcTime(value) {
  const [, day, month, year, time] = new Date(value).toUTCString().split(' ');
  return `${Number(day)} ${month} ${year}, ${time.slice(0, 5)} UTC`;
}
