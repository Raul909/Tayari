# Tayari web app

The site at [tayari.pages.dev](https://tayari.pages.dev): a Next.js app exported as static files,
with Cloudflare Pages Functions in front of the API.

```bash
npm install
npm run dev      # http://localhost:3000
npm test         # the edge code and the choice of voices
npm run lint
npm run build    # static files in out/
```

`NEXT_PUBLIC_API_URL` points the app at another API while developing.

## Where things are

```
src/
  app/          routes only: each page is one line that points at a feature
  features/     one folder per thing people do; its components, hooks, API calls and styles
    account/      signing in, account settings
    advice/       showing advice, reading it aloud, sharing it
    alerts/       sending an advisory by SMS
    assistant/    questions about a place
    basins/       the eight calibrated river basins
    dashboard/    the home page
    feedback/     the feedback dialog
    hazards/      a place's hazards, one hazard in detail, the guide to all nine
    map/          loading and drawing a map
    places/       choosing, saving and watching places
    reports/      community reports
    shell/        header, tab bar, offline notice, old-browser check
  components/   shared pieces of interface that know nothing about Tayari's data
  hooks/        shared React hooks
  lib/          plain functions and tables, with no React
  styles/       design tokens and the styles of shared components
edge/           code that runs on Cloudflare
  gateway.js    the API with the edge's own copies of its answers
  feeds.js      the weather, river and terrain services the API reads
  lite/         the text-only pages at /lite
functions/      Cloudflare's routes; each one calls into edge/
public/sw.js    the service worker: what works without a network
```

## Rules that keep it that way

- **Imports point down.** `app` → `features` → `components` and `hooks` → `lib`. ESLint checks it.
- **Components do not call the API.** Requests live in each feature's `*-api.js` (and in
  `speak.js` and `notifications.js`, which wrap a browser feature), all through `lib/http.js`.
- **`edge/` shares `src/lib/`** with the app, so a hazard has the same name on both. Files it uses
  import each other with relative paths that end in `.js`.
- **Styles sit beside the feature** and are listed, in order, in `styles/index.css`. Colours and
  sizes come from `styles/tokens.css`.
- **`lib/constants.js` is read by the backend's tests**, which check that every client offers the
  same languages and roles. Keep its path and the shape of its tables.
