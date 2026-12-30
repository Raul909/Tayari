import {
  LANGUAGE_LABELS,
  languageName,
  languageOptionLabel,
  ROLES,
  textDirection,
} from '../../../src/lib/constants.js';
import { onsetLabel } from '../../../src/lib/hazard-meta.js';
import { placeFromQuery, placeQuery } from '../../../src/lib/place.js';
import { queryString } from '../../../src/lib/text.js';
import { callApi, failurePage, staleNote } from '../api.js';
import { hazardLabel, html, levelText, listSection, page, redirect, select } from '../html.js';
import { areaLink, hazardLink, placeName } from '../places.js';

/** /lite/hazard?h=…&lat=…&lon=…: one hazard at a place, and what to do about it. */
export async function hazardPage(visit) {
  const params = visit.url.searchParams;
  const place = placeFromQuery(params);
  const hazard = params.get('h') || '';
  if (!place || !/^[a-z_]+$/.test(hazard)) return redirect(visit.request, '/lite');
  const role = params.get('role') || 'general';
  const language = params.get('lang') || browserLanguage(visit.request);
  const label = hazardLabel(hazard);

  const result = await callApi(
    visit,
    `/api/hazards/${hazard}/advisory?${queryString(placeQuery(place, { role, language }))}`
  );
  if (!result.ok) return failurePage(label, result, hazardLink(hazard, place, { role, lang: language }));

  const { advisory, risk, languages } = result.data;
  const name = placeName(place);
  return page(
    `${label} at ${name}`,
    html`<p><a href="${areaLink(place)}">Back to all hazards</a></p>
<h1>${label}</h1><p>${levelText(risk.risk_level)} · ${onsetLabel(risk.onset)} · ${name}</p>
${staleNote(result)}
<p><b>${risk.headline}</b></p>
${risk.summary && html`<p>${risk.summary}</p>`}
<h2>What to do</h2>
${adviceBox(advisory)}
${choicesForm({ hazard, place, role, language, languages })}
${listSection('What this is based on', risk.indicators.map(indicatorText))}
${listSection('Where this comes from', risk.data_sources)}`
  );
}

function adviceBox(advisory) {
  const { language, requested_language: requested } = advisory;
  const direction = textDirection(language);
  return html`<div class="box" lang="${language}"${direction && html` dir="${direction}"`}><b>${advisory.title}</b><p>${advisory.body}</p>${advisory.actions.length > 0 && html`<ol>${advisory.actions.map((action) => html`<li>${action}</li>`)}</ol>`}</div>
${language !== requested && html`<p class="muted">Shown in ${languageName(language)}: ${languageName(requested)} is not available right now.</p>`}
<p><small>${
    advisory.ai_generated
      ? 'Written by AI, which can make mistakes. Check critical details with official sources before acting.'
      : 'Standard safety guidance, written and reviewed by people.'
  }</small></p>`;
}

/** Who the advice is for and its language: a form, because these pages have no script. */
function choicesForm({ hazard, place, role, language, languages }) {
  const same = Object.entries({ h: hazard, ...placeQuery(place) });
  // The languages spoken here, plus whichever one this page is in.
  const offered = [...new Set([...languages, language])].filter((code) => LANGUAGE_LABELS[code]);
  return html`<form action="/lite/hazard" method="get">
${same.map(([name, value]) => html`<input type="hidden" name="${name}" value="${value}">`)}
${select('role', 'Written for', ROLES, role)}
${select('lang', 'Language', offered.map((code) => ({ value: code, label: languageOptionLabel(code) })), language)}
<input type="submit" value="Show advice"></form>`;
}

function indicatorText({ label, value, trend, detail }) {
  return html`${label}: <b>${value}</b>${trend && ` (${trend})`}${detail && html`<br><small>${detail}</small>`}`;
}

/**
 * The reader's own language, from the browser's Accept-Language header, when
 * Tayari writes it; otherwise English. A first visit from a Spanish-language
 * phone opens in Spanish without anyone finding the menu.
 */
function browserLanguage(request) {
  const header = request.headers.get('accept-language') || '';
  const codes = header.split(',').map((part) => part.split(/[;-]/)[0].trim().toLowerCase());
  return codes.map((code) => (code === 'tl' ? 'fil' : code)).find((code) => LANGUAGE_LABELS[code]) || 'en';
}
