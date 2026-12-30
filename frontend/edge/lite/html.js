/**
 * Building the HTML of the text-only pages.
 *
 * `html` is a template tag that escapes every value put into it, so nothing from
 * a link or the API can break out of the markup. Nest `html` for markup inside
 * markup; lists are joined, and false, null and undefined leave nothing.
 */

import { hazardMeta, riskLevelName } from '../../src/lib/hazard-meta.js';
import { escapeHtml } from '../../src/lib/text.js';

class Html {
  constructor(text) {
    this.text = text;
  }

  toString() {
    return this.text;
  }
}

function render(value) {
  if (value instanceof Html) return value.text;
  if (Array.isArray(value)) return value.map(render).join('');
  if (value === false || value === null || value === undefined) return '';
  return escapeHtml(value);
}

export function html(strings, ...values) {
  return new Html(String.raw({ raw: strings }, ...values.map(render)));
}

const STYLE = html`
body{margin:0;padding:10px;font-family:sans-serif;background:#fff;color:#17191c;line-height:1.45;max-width:40em}
a{color:#1a56a6}
h1{font-size:1.3em;margin:.4em 0}
h2{font-size:1.1em;margin:1em 0 .3em}
.top{border-bottom:1px solid #dfe0e2;padding-bottom:6px;margin-bottom:8px}
.top b{font-size:1.15em}
.box{border:1px solid #dfe0e2;background:#f7f7f5;padding:8px;margin:8px 0}
.muted,small{color:#61666e}
.low{color:#3c6344}.moderate{color:#7a5c00}.high{color:#a8400a}.extreme{color:#9a1022}
.lvl{font-weight:bold}
.warn{background:#fff6d6;border:1px solid #e6cf7a;padding:8px}
li{margin-bottom:6px}
.foot{border-top:1px solid #dfe0e2;margin-top:16px;padding-top:6px;font-size:.9em}
`;

/** A whole page, as a response. */
export function page(title, body, { status = 200, cache = 'no-cache' } = {}) {
  const document = html`<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="HandheldFriendly" content="true"><meta name="MobileOptimized" content="width">
<title>${title} — Tayari</title><style>${STYLE}</style></head><body>
<div class="top"><a href="/lite"><b>Tayari</b></a> <span class="muted">Hazard warnings</span></div>
${body}
<div class="foot"><a href="/lite">Home</a> · <a href="/lite/feedback">Feedback</a> · <a href="/?full=1">Full version</a><br>
<small>Simple version: works on any phone, no JavaScript needed.</small></div>
</body></html>`;
  return new Response(String(document), {
    status,
    headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': cache },
  });
}

export function redirect(request, path) {
  return Response.redirect(new URL(path, request.url).toString(), 302);
}

// ─── Pieces that more than one page uses ────────────────────────────────────

export function searchForm(value = '') {
  return html`<form action="/lite/find" method="get"><label for="q">Town or city</label><br>
<input id="q" name="q" type="text" size="22" value="${value}"> <input type="submit" value="Check"></form>`;
}

/** Text in the colour of a risk level; the level's own name unless told otherwise. */
export function levelText(level, text = riskLevelName(level)) {
  return html`<span class="lvl ${String(level).toLowerCase()}">${text}</span>`;
}

/** A `<select>` from [{ value, label }]. */
export function select(name, label, options, selected) {
  return html`<label for="${name}">${label}</label><br><select id="${name}" name="${name}">${options.map(
    (option) =>
      html`<option value="${option.value}"${option.value === selected && html` selected`}>${option.label}</option>`
  )}</select><br>
`;
}

/** A list under a heading, or nothing when it would be empty. */
export function listSection(heading, items) {
  return items.length > 0 && html`<h2>${heading}</h2><ul>${items.map((item) => html`<li>${item}</li>`)}</ul>`;
}

export function hazardLabel(hazard) {
  return hazardMeta(hazard).label;
}
