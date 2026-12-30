"""
Tayari's API, put together: settings, middleware, routes, files, start-up and shutdown.
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.cache_policy import cache_policy  # noqa: F401  (tests/test_speech.py reads it from here)
from app.config import settings
from app.db import close_db, init_db
from app.hazards import feeds, volcano_catalog
from app.hazards.registry import HAZARD_META
from app.limiter import limiter
from app.middleware import ConcurrencyLimitMiddleware, add_response_headers
from app.paths import AUDIO, UPLOADS
from app.routers import (
    alerts, assistant, auth, chat, feedback, forecasts, hazards, health, push, reports, user,
)
from app.services import flood_data
from app.services.alerts import twilio_configured
from app.services.maintenance import maintenance_loop

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Tayari starting up")
    logger.info(f"   Environment: {settings.environment}")
    logger.info(f"   Hazards: {len(HAZARD_META)}, volcano catalog: {len(volcano_catalog._load())} entries")
    logger.info(f"   Groq API: {'configured' if settings.groq_api_key else 'NOT configured (using templates)'}")
    logger.info(f"   Twilio SMS: {'configured' if twilio_configured() else 'NOT configured (simulated SMS)'}")
    logger.info(f"   Frontend URL: {settings.frontend_url}")

    await init_db()
    # In the background, so the first visitor does not wait for them.
    background = [asyncio.create_task(feeds.warm_global_feeds()), asyncio.create_task(maintenance_loop())]

    yield

    for task in background:
        task.cancel()
    if flood_data._client and not flood_data._client.is_closed:
        await flood_data._client.aclose()
    await feeds.close_client()
    await close_db()
    logger.info("Tayari shutting down")


app = FastAPI(
    title="Tayari API",
    description=(
        "AI Multi-Hazard Early Warning & Early Action System. "
        "Scores flood, earthquake, tsunami, volcanic, storm, heat, wildfire, "
        "drought and landslide risk for any location on Earth, generates "
        "multilingual impact-based advisories, and delivers alerts via SMS."
    ),
    version=settings.app_version,
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# The last one added runs first. There is no compression here: Coolify's proxy does it.
app.add_middleware(ConcurrencyLimitMiddleware)
app.middleware("http")(add_response_headers)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.frontend_url,
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "https://tayari.pages.dev",
        # The second copy on Firebase Hosting, which calls the API directly.
        "https://tayari-3dcce.web.app",
        "https://tayari-3dcce.firebaseapp.com",
    ],
    allow_origin_regex=r"https://(.*\.)?tayari\.pages\.dev",  # main and preview deploys
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(hazards.router, prefix="/api", tags=["hazards"])
app.include_router(forecasts.router, prefix="/api", tags=["forecasts"])
app.include_router(alerts.router, prefix="/api", tags=["alerts"])
app.include_router(reports.router, prefix="/api", tags=["alerts"])
app.include_router(chat.router, prefix="/api", tags=["chat"])
app.include_router(feedback.router, prefix="/api", tags=["feedback"])
app.include_router(user.router)
app.include_router(auth.router)
app.include_router(assistant.router)
app.include_router(push.router)

for url, folder, name in (("/uploads", UPLOADS, "uploads"), ("/static/audio", AUDIO, "audio")):
    folder.mkdir(parents=True, exist_ok=True)
    app.mount(url, StaticFiles(directory=str(folder)), name=name)

app.include_router(health.router)
