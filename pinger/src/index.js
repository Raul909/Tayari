// Tayari's API, on its Coolify server (next to its own Postgres).
const API_BASE = "https://tayari-api.187.127.117.167.sslip.io";

export default {
  // Cron: a health check of Tayari's API on its Coolify server. The API is
  // always on now, so this no longer keeps anything awake; it records in the
  // Worker's logs whether the API and its database answered, so an outage
  // shows up in Cloudflare's dashboard with a time attached.
  async scheduled(event, env, ctx) {
    // /health/ai makes at most one tiny model request (the API reuses the result
    // for five minutes), and catches the failure that is otherwise silent: a
    // rejected key or retired model, where advisories quietly fall back to text.
    const paths = ["/health", "/health/db", "/health/ai"];
    const results = await Promise.allSettled(
      paths.map((path) => fetch(API_BASE + path, { signal: AbortSignal.timeout(20000) }))
    );
    results.forEach((r, i) => {
      if (r.status === "fulfilled" && r.value.ok) {
        console.log(`[Pinger] ${paths[i]} -> HTTP ${r.value.status}`);
      } else {
        const why = r.status === "fulfilled" ? `HTTP ${r.value.status}` : r.reason?.message || r.reason;
        console.error(`[Pinger] ${paths[i]} FAILED: ${why}`);
      }
    });
  },

  // Optional: allow manual pings via HTTP for debugging
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    // Upstream feeds proxied on the backend's behalf.
    //
    // Open-Meteo rate-limits busy shared egress IPs (it did Render's), while
    // the same requests succeed from Cloudflare's edge, and the edge cache
    // here spares the upstream repeat lookups. USGS and the Smithsonian
    // GeoServer are called by the API directly and are not proxied.
    const PROXY_ROUTES = {
      "/flood": "https://flood-api.open-meteo.com/v1/flood",
      "/weather": "https://api.open-meteo.com/v1/forecast",
      "/archive": "https://archive-api.open-meteo.com/v1/archive",
      "/elevation": "https://api.open-meteo.com/v1/elevation",
      "/geocode": "https://geocoding-api.open-meteo.com/v1/search",
      "/revgeo": "https://api.bigdatacloud.net/data/reverse-geocode-client",
    };

    for (const [prefix, upstream] of Object.entries(PROXY_ROUTES)) {
      if (url.pathname.startsWith(prefix)) {
        try {
          const resp = await fetch(upstream + url.search, {
            headers: { "User-Agent": "Tayari CF Worker" },
            // The reanalysis archive can take a while for a five-year window.
            signal: AbortSignal.timeout(50000),
          });
          const responseHeaders = new Headers();
          responseHeaders.set(
            "Content-Type",
            resp.headers.get("Content-Type") || "application/json"
          );
          // Cached at the edge so repeated lookups for the same place cost the
          // upstream nothing. Short, because the forecast half moves hourly.
          responseHeaders.set("Cache-Control", "public, max-age=600");
          return new Response(resp.body, { status: resp.status, headers: responseHeaders });
        } catch (error) {
          return new Response(
            JSON.stringify({ error: `Upstream fetch failed: ${error.message || error}` }),
            { status: 502, headers: { "Content-Type": "application/json" } }
          );
        }
      }
    }

    // Manual check: visit the Worker URL to see whether the API and its
    // database answer right now.
    async function hit(path) {
      try {
        const resp = await fetch(API_BASE + path, { signal: AbortSignal.timeout(20000) });
        return { status: resp.status, body: await resp.text() };
      } catch (error) {
        return { status: 0, error: error.message || String(error) };
      }
    }
    const [api, db, ai] = await Promise.all([hit("/health"), hit("/health/db"), hit("/health/ai")]);
    return new Response(
      JSON.stringify({ pinger: "tayari-pinger", api, database: db, ai, checked_at: new Date().toISOString() }),
      {
        status: api.status === 200 && db.status === 200 && ai.status === 200 ? 200 : 502,
        headers: { "Content-Type": "application/json" },
      }
    );
  },
};
