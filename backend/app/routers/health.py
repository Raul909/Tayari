"""What the service is, and whether it and everything it depends on are working."""

import asyncio
import logging

from fastapi import APIRouter, Request
from starlette.responses import JSONResponse

from app.config import settings
from app.hazards.registry import HAZARD_META
from app.limiter import client_ip

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/api/info")
async def root(request: Request):
    """Health check and API info."""
    return {
        "name": "Tayari API",
        "version": settings.app_version,
        "status": "running",
        "description": "AI Multi-Hazard Early Warning & Early Action System",
        "docs": "/docs",
        "hazards_assessed": len(HAZARD_META),
        "basins_calibrated": 8,
        "endpoints": {
            "hazard_profile": "/api/hazards?lat={lat}&lon={lon}",
            "hazard_types": "/api/hazards/types",
            "hazard_advisory": "/api/hazards/{hazard}/advisory?lat={lat}&lon={lon}",
            "live_events": "/api/hazards/events/live",
            "place_search": "/api/places/search?q={name}",
            "basins": "/api/basins",
            "forecast": "/api/forecasts/{basin_id}",
            "advisory": "/api/advisory/{basin_id}",
            "chat": "/api/chat/{basin_id}",
            "user": "/api/user/me",
            "register": "/api/auth/register",
            "login": "/api/auth/login",
            "assistant": "/api/assistant",
            "send_alert": "/api/alerts/send",
            "reports": "/api/reports",
        },
    }



@router.get("/health")
async def health():
    """
    Health check. Includes the deployed git commit (Coolify passes
    SOURCE_COMMIT into the build) so "which code is actually live?" is a
    one-request question instead of a guessing game.

    Deliberately does NOT touch the database — this is the container's liveness
    probe, and a transient DB hiccup must never get a healthy container
    replaced. /health/db is the database check.
    """
    import os
    commit = os.getenv("SOURCE_COMMIT") or os.getenv("RENDER_GIT_COMMIT") or "unknown"
    return {
        "status": "healthy",
        "version": settings.app_version,
        "commit": commit[:12],
    }


@router.get("/api/health/client")
async def health_client(request: Request):
    """
    What this server can see of the caller: the address the rate limiter keys
    on, and the forwarding headers it was derived from. Under /api so it can be
    called through the edge gateway, which is the chain worth checking: that
    Cloudflare edge → origin still delivers the real client address — if `client_ip` ever shows a Cloudflare or private address, every
    visitor is sharing one rate-limit bucket again.
    """
    return {
        "client_ip": client_ip(request),
        "x_forwarded_for": request.headers.get("x-forwarded-for"),
        "via_edge": request.headers.get("x-tayari-edge") is not None,
    }


@router.get("/health/db")
async def health_db():
    """
    Database check: a trivial `SELECT 1` against Tayari's Postgres. Kept
    separate from /health so a DB problem can't fail the liveness probe.
    Returns 503 (not 500) if the DB is unreachable, so monitoring can tell a
    database problem from the app being down.
    """
    from sqlalchemy import text
    from app.db import SessionLocal
    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return {"status": "ok", "database": "reachable"}
    except Exception as e:
        logger.warning(f"DB keep-alive failed: {e}")
        return JSONResponse(
            {"status": "error", "database": "unreachable", "detail": str(e)[:150]},
            status_code=503,
        )


@router.get("/health/ai")
async def health_ai():
    """
    Whether the language model is answering. Makes one tiny request at most
    every five minutes (the result is reused in between), so monitoring can
    call it freely. 503 when the key is missing or rejected or every model
    fails — advisories still go out, from the built-in text, but they are not
    personalised or translated by the model until this is fixed.
    """
    import time as _time

    from app.services import llm

    if not settings.groq_api_key:
        return JSONResponse({"status": "off", "reason": "GROQ_API_KEY is not set"}, status_code=503)
    fresh = llm.status["at"] and _time.time() - llm.status["at"] < 300
    if not fresh:
        try:
            await asyncio.wait_for(asyncio.to_thread(
                llm.complete, None, [{"role": "user", "content": "Reply with the word: ready"}],
                max_tokens=8, temperature=0,
            ), timeout=40)
        except Exception:  # noqa: BLE001 — recorded in llm.status
            pass
    body = {
        "status": "ok" if llm.status["ok"] else "error",
        "model": llm.status["model"],
        "models": llm.models(),
        "error": llm.status["error"],
    }
    return JSONResponse(body, status_code=200 if llm.status["ok"] else 503)


@router.get("/health/voice")
async def health_voice():
    """
    Whether advice can be read aloud by our own voice, and how fast it speaks.
    Always 200: without it the apps use the phone's voices, so it being off is
    information and not an outage.
    """
    from app.services import speech

    return await speech.health()


@router.get("/health/feeds")
async def health_feeds():
    """
    Reachability of every upstream the hazard engine depends on.

    Added after a production incident worth recording: the Smithsonian volcano
    feed was unreachable from Render for hours while the app reported nothing
    wrong, because a failed fetch and an empty week looked identical downstream.
    A warning system that cannot say which of its own senses have gone dark is
    one bad afternoon away from confidently reporting calm.

    Each feed is probed independently with a short timeout. Slow, so it is not
    the liveness probe — /health stays cheap and DB-free for Render.
    """
    import time

    import httpx

    from app.hazards import feeds as hz

    probes = {
        "weather (Open-Meteo forecast)": (
            hz.FORECAST_API,
            {"latitude": 0, "longitude": 0, "daily": "temperature_2m_max", "forecast_days": 1},
        ),
        "archive (Open-Meteo reanalysis)": (
            hz.ARCHIVE_API,
            {
                "latitude": 0,
                "longitude": 0,
                "start_date": "2025-01-01",
                "end_date": "2025-01-02",
                "daily": "precipitation_sum",
            },
        ),
        "elevation (Copernicus DEM)": (
            settings.feed("elevation"),
            {"latitude": 0, "longitude": 0},
        ),
        "discharge (GloFAS)": (
            settings.feed("flood"),
            {"latitude": 25.6, "longitude": 85.1, "daily": "river_discharge", "forecast_days": 1},
        ),
        "geocoding (Open-Meteo)": (hz.GEOCODE_API, {"name": "Nairobi", "count": 1, "format": "json"}),
        "earthquakes (USGS)": (
            hz.USGS_COUNT,
            {"format": "geojson", "minmagnitude": 6, "starttime": "2026-01-01"},
        ),
        "volcanoes (Smithsonian GVP)": (
            hz.GVP_WFS,
            {
                "service": "WFS",
                "version": "2.0.0",
                "request": "GetFeature",
                "typeName": hz.GVP_ERUPTIONS_LAYER,
                "outputFormat": "application/json",
                "cql_filter": "ContinuingEruption = true",
                "count": 1,
            },
        ),
    }

    async def probe(name: str, url: str, params: dict) -> dict:
        started = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=25.0, follow_redirects=True) as client:
                resp = await client.get(url, params=params or None)
            return {
                "feed": name,
                "ok": resp.status_code == 200,
                "status": resp.status_code,
                "ms": round((time.monotonic() - started) * 1000),
                "bytes": len(resp.content),
                "content_type": resp.headers.get("content-type", "")[:40],
            }
        except Exception as e:  # noqa: BLE001
            return {
                "feed": name,
                "ok": False,
                "ms": round((time.monotonic() - started) * 1000),
                "error": f"{type(e).__name__}: {str(e)[:160]}",
            }

    results = await asyncio.gather(
        *(probe(name, url, params) for name, (url, params) in probes.items())
    )
    healthy = all(r["ok"] for r in results)
    return JSONResponse(
        {"status": "ok" if healthy else "degraded", "feeds": results},
        status_code=200 if healthy else 503,
    )
