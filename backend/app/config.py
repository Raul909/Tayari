"""
Tayari configuration — loads settings from environment variables.
"""

import os
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from .env file."""

    # App
    app_name: str = "Tayari"
    app_version: str = "2.0.0"
    environment: str = "development"
    log_level: str = "info"

    # API Keys
    groq_api_key: Optional[str] = os.getenv("GROQ_API_KEY")
    # Groq retired llama-3.3-70b-versatile; gpt-oss-120b writes the advisories
    # and translations now. Change the model with GROQ_MODEL; call details for
    # each model family live in app/services/llm.py.
    groq_model: str = "openai/gpt-oss-120b"
    # How long reasoning models think before answering. Advisories are short,
    # well-specified writing tasks, so "low" is enough and keeps them fast.
    groq_reasoning_effort: str = "low"
    # Tried in order when the main model is retired, rate-limited or failing.
    groq_fallback_models: str = "openai/gpt-oss-20b,qwen/qwen3.8-27b"
    # Accept either name — HF's own docs use HF_TOKEN, while older code here
    # used HF_API_TOKEN. Reading both means the key is picked up regardless of
    # which one is set in the environment (e.g. the Render dashboard).
    hf_api_token: Optional[str] = os.getenv("HF_API_TOKEN") or os.getenv("HF_TOKEN")

    # SMS delivery — Twilio. When these three are set, alerts go out as real SMS
    # via the Twilio REST API; otherwise sends are simulated (logged only) so
    # local demos never fail. On a Twilio *trial* account, delivery is limited to
    # numbers verified in the console.
    twilio_account_sid: Optional[str] = None
    twilio_auth_token: Optional[str] = None
    twilio_from_number: Optional[str] = None

    # Database. SQLite locally; in production Tayari's own Postgres on Coolify,
    # reached over the Docker network (see backend/README or the root README).
    database_url: str = "sqlite+aiosqlite:///./tayari.db"

    # Accounts — Tayari's own sign-in (app/services/auth.py). A session lasts
    # this many days and every day of use extends it.
    session_days: int = 60

    # Password reset by email. Off until all of SMTP_HOST, SMTP_USER,
    # SMTP_PASSWORD and SMTP_FROM are set; the reset endpoint then sends a
    # single-use link to {app_url}/reset-password.
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_from: Optional[str] = None
    # Implicit TLS (port 465) instead of STARTTLS (587).
    smtp_ssl: bool = False
    app_url: str = "https://tayari.pages.dev"

    # Web push (risk-rise notifications). Off until both keys are set; the
    # public key is handed to browsers, the private one signs each push.
    vapid_public_key: Optional[str] = None
    vapid_private_key: Optional[str] = None
    vapid_subject: str = "https://tayari.pages.dev"

    # Android risk-rise alerts (Firebase Cloud Messaging, HTTP v1). The
    # service-account key from Firebase console > Project settings > Service
    # accounts, as the JSON text or base64 of it. Phones can subscribe before
    # it is set; sending starts once it is.
    fcm_service_account: Optional[str] = None

    # Tayari's voice service (voice/ in this repository), on the internal
    # network. Unset, the apps read advice with the phone's own voices.
    voice_url: Optional[str] = None

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_password and self.smtp_from)

    # External APIs.
    #
    # Open-Meteo is routed through the Cloudflare Worker proxy. This is not a
    # preference: Render's egress IP gets rate-limited, so a production deployment
    # calling it directly loses five of its nine hazards while the local dev box —
    # on a domestic IP — shows all nine working perfectly. USGS and the Smithsonian
    # GeoServer are reachable from Render and are called directly.
    #
    # Point these at the upstream hosts to bypass the proxy in local development.
    worker_proxy_base: str = "https://tayari-pinger.indialayers-dev.workers.dev"
    flood_api_base: str = "https://tayari-pinger.indialayers-dev.workers.dev/flood"
    weather_api_base: str = "https://tayari-pinger.indialayers-dev.workers.dev/weather"

    @property
    def archive_api_base(self) -> str:
        return f"{self.worker_proxy_base}/archive"

    @property
    def elevation_api_base(self) -> str:
        return f"{self.worker_proxy_base}/elevation"

    @property
    def geocode_api_base(self) -> str:
        return f"{self.worker_proxy_base}/geocode"

    @property
    def reverse_geocode_api_base(self) -> str:
        return f"{self.worker_proxy_base}/revgeo"

    # Frontend URL (for CORS)
    frontend_url: str = "http://localhost:3000"

    # Forecast settings
    forecast_days: int = 7
    past_days: int = 30

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


settings = Settings()
