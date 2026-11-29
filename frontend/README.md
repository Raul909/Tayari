# Tayari — Web Dashboard

The web front end for **Tayari**, the multi-hazard early warning and early
action system. Built with Next.js 16 (App Router) and vanilla CSS, statically
exported and served from Cloudflare Pages at
**[tayari.pages.dev](https://tayari.pages.dev)**.

The pages are static: no server-side rendering at request time. Two things run
at Cloudflare's edge as Pages Functions (`functions/`, code in `edge/`):

- **`/api/*` — the API gateway** (`edge/gateway.js`). Proxies to the FastAPI
  backend on Coolify (`https://tayari-api.187.127.117.167.sslip.io`), caches
  what the backend marks `public`, and serves the last saved answer if the
  backend is down. In production the app calls the API on its own origin
  (`NEXT_PUBLIC_API_URL` is empty) and falls back to the backend directly if
  the gateway itself fails (`src/lib/http.js`).
- **`/lite` — Tayari Lite** (`edge/lite.js`). The hazard check and advice as
  plain HTML with no JavaScript, for any phone.

## What's here

The app opens on a **location**, not on a river. You give it a place, and it
answers what threatens you there and what to do about it.

- **My area (`/`)** — the multi-hazard dashboard, and the first screen anyone
  sees: no sign-in gate. Share your location, search a place (Enter picks the
  top match), or tap one of the example places, and Tayari scores nine hazards
  for that coordinate: river flooding,
  earthquake, tsunami, volcanic activity, cyclone & severe storm, extreme heat,
  wildfire weather, drought and landslide. Each hazard is a card carrying its own
  risk level and reasoning, under a plain-words summary banner (*All clear for
  now*, *Stay alert*, *Take action*) that links straight to what to do about the
  most urgent one. Selecting a hazard opens its detail — the advisory for your
  role and language first, then the numbers behind it. On phones the list comes
  before the map, and the detail is a full-screen sheet with a pinned back
  button; Escape closes it on desktop. Hazards with no physical
  basis at that location are screened out and listed separately, so a landlocked
  town never sees a tsunami card. A MapLibre map alongside shows the pin for your
  location plus live worldwide earthquakes (M4.5+, last 7 days) and erupting
  volcanoes.
- **Hazards (`/hazards`)** — the hazard guide. What each of the nine hazards is,
  how much warning it gives, whether it can be forecast at all, and where its
  numbers come from (read from the backend registry, so provenance can't drift
  from what the server actually queries). Deep-linkable: `/hazards?h=volcano`
  opens that hazard directly. The flood entry links through to the eight
  calibrated basins.
- **Alerts (`/alerts`)** — send an advisory to a phone. The flow is hazard first,
  then place: pick what you're worried about, pick where, and Tayari works out
  whether that hazard is even relevant there before generating a live SMS preview
  in the chosen role and language. Signing in from the page header attaches your
  token to the send, which is what puts it in the alert history listed underneath.
- **Report (`/report`)** — a three-step form (where, what is happening, optional
  photo and details) and the report feed with its advice threads. The place is
  picked with the same search / "use my location" control as the dashboard, and
  location is never requested on page load. Reports are still grouped by basin
  server-side; the nearest one is derived from the coordinates.
- **Basins (`/basins`)** — the original eight-basin flood dashboard: risk
  markers, a risk gauge, a 7-day discharge chart, an impact assessment and
  advisories. Still the more trustworthy answer where it applies, because those
  eight rivers are calibrated against documented historical floods rather than
  estimated from a five-year record. It is no longer a top-level destination —
  it is reached from the flood hazard, which is what it is a detail of.
- **Reset password (`/reset-password`)** — the landing page for the reset link
  Tayari emails (`?token=…`), once SMTP is configured on the backend.

### Navigation and accounts

Navigation is a top bar on desktop and a fixed bottom tab bar on phones (four
destinations don't fit across a 360 px viewport without clipping). Accounts are
Tayari's own (`src/lib/auth.js` against `/api/auth/*`) and entirely optional —
every page works signed out, and "Sign in" sits in the header. An account adds
saved places that follow you across devices, and an assistant ("Ask about this
place", `src/components/AssistantPanel.js`) that remembers your situation. As a
guest, places and the conversation are kept on the device and move into the
account at sign-up (`src/lib/places.js`).

### Offline

`public/sw.js` is a hand-written service worker, registered in production only
(`src/components/ConnectionStatus.js`). After one visit it keeps the pages and
their scripts, the last hazard data and the map tiles on the device: pages and
API reads are network-first and fall back to the saved copy offline (marked with
an `x-tayari-offline` header the screens read to show the data's age), map tiles
are served from the device and refreshed in the background. Nothing signed-in is
ever stored by it. An offline bar says plainly when the device has no
connection. The last profile is also kept in `localStorage`, for browsers with
no service worker.

### Built for slow phones and metered data

The map is a ~1.2 MB WebGL bundle plus cross-origin tiles, which is fine on a
laptop and punishing on a 2 GB Android over 2G — exactly the user this app exists
for. So `lib/perf.js` grades each visitor into a tier from device memory, CPU
core count and the Network Information API:

| Tier | Behaviour |
|---|---|
| `high` | Full experience; the map loads shortly after first paint |
| `mid` | Map loads once the page is idle |
| `low` (low-RAM / 2G / Save-Data) | Map is **not** downloaded — the user opts in with a tap |

Chart.js is dynamically imported so it never reaches a first paint that doesn't
need it, cross-origin origins (map tiles) are preconnected from the
document head, and the UI uses system fonts so nothing blocks first paint.
MapLibre is only ever requested by the dashboard — it used to be warmed from
every route, which cost each page ~270 KB of script it never ran.

### Works on any browser

The build targets Chrome 69, Safari 12, Firefox 68 and up (`browserslist` in
`package.json`); syntax is compiled down to that floor and Next.js polyfills
the newer built-ins it uses. A tiny inline script in `src/app/layout.js` runs
before anything else and sends older browsers, proxy browsers (Opera Mini) and
KaiOS phones to `/lite`; a browser with JavaScript off gets there through a
`<noscript>` redirect. Add `?full=1` to any URL to skip the redirect.

`public/_headers` tells Cloudflare Pages to serve the content-hashed
`/_next/static/*` files as immutable for a year, so repeat visits skip those
requests entirely.

Mobile Lighthouse on the static build (October 2026):

| Page | Performance | Accessibility | LCP |
|---|---|---|---|
| `/` | 95–97 (was 85) | 100 (was 95) | 2.3 s (was 4.5 s) |
| `/report` | 99 (was 83) | 100 (was 88) | 2.2 s (was 4.6 s) |
| `/alerts` | 95–96 (was 85) | 100 (was 94) | 2.9 s (was 4.5 s) |
| `/hazards` | 99 | 100 (was 93) | 2.2 s |

## Getting started

Start the FastAPI backend first (see the root `README.md`); the dashboard
defaults to `http://localhost:8000`.

```bash
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

### Environment

`.env.development` already points the dev server at a local backend. For
anything else, set these `NEXT_PUBLIC_*` vars — they're inlined at build time, so
a change means a rebuild:

| Variable | Required | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | No — defaults to `http://localhost:8000` | The FastAPI backend. Empty in production (`.env.production`): the API is on the same origin, behind the edge gateway |

Point a dev server at a non-default backend inline:

```bash
NEXT_PUBLIC_API_URL=https://your-api.example.com npm run dev
```

## Backend endpoints this app calls

Multi-hazard: `/api/hazards`, `/api/hazards/types`,
`/api/hazards/{hazard}/advisory`, `/api/hazards/events/live`,
`/api/alerts/hazard/send`, `/api/places/search`.

Basins and community: `/api/basins`, `/api/forecasts/{id}` (+ `/history`),
`/api/advisory/{id}`, `/api/alerts/send`, `/api/alerts/history`, `/api/reports`
(+ `/upload`, `/{id}/advice`), `/api/chat/{id}`, `/api/feedback`.

## Design notes

The UI is intentionally calm and minimal — a warm paper background, one
terracotta accent, muted (but still unambiguous) risk colours, and system fonts.
The map does the talking.

Two things the risk display deliberately keeps apart: **susceptibility** ("can
this happen here at all?") and **score** ("is it happening now?"). A coastal
city's tsunami susceptibility is permanently high, and rendering that as a
permanently high *risk* is the alarm fatigue that gets the one real warning
ignored — so an exposed-but-quiet place reads as exactly that.

Pinch-zoom is never locked, and the layout pads with `env(safe-area-inset-*)` for
notched phones.

## Scripts

| Command | Description |
|---|---|
| `npm run dev` | Start the dev server |
| `npm run build` | Static export to `out/` |
| `npm run build:prod` | Static export for production (same-origin API) |
| `npm run deploy` | Production build, then `wrangler pages deploy out` (static files + edge functions) |
| `npm run start` | Serve the production build |
| `npm run lint` | Lint |

## Deployment

`next.config.mjs` sets `output: 'export'`, so a build produces a fully static
`out/` directory. `wrangler.toml` publishes it to Cloudflare Pages as the
`tayari` project, together with the edge functions in `functions/`. `npm run
deploy` does both in one step. Wrangler needs Cloudflare credentials: either
`wrangler login`, or `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` in the
environment. To check a change before it goes live, deploy a preview branch:
`npx wrangler pages deploy out --project-name tayari --branch <name>` serves it
at `<name>.tayari.pages.dev` against the production API.

To try the edge functions locally against a local backend:

```bash
npm run build:prod
npx wrangler pages dev out --binding API_ORIGIN=http://127.0.0.1:8000
```

---

**Working on this app?** Read `AGENTS.md` first — this is Next.js 16, and its
APIs and conventions differ from older versions.
