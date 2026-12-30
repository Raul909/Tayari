"""
Settings, from environment variables or a .env file. backend/.env.example lists them.

A feature that needs a key is off until its key is set, and everything else works without it.
"""

import os
from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_version: str = "2.0.0"
    environment: str = "development"
    log_level: str = "info"

    # The language model (app/advice/llm.py). "low" is how long it thinks first: enough for a
    # short text. The fallbacks are tried in order when the main model fails.
    groq_api_key: Optional[str] = os.getenv("GROQ_API_KEY")
    groq_model: str = "openai/gpt-oss-120b"
    groq_reasoning_effort: str = "low"
    groq_fallback_models: str = "openai/gpt-oss-20b,qwen/qwen3.8-27b"

    # NLLB translation (app/advice/nllb.py). Hugging Face itself calls this HF_TOKEN.
    hf_api_token: Optional[str] = os.getenv("HF_API_TOKEN") or os.getenv("HF_TOKEN")

    # SMS (app/services/sms.py). Without all three, messages are only logged.
    twilio_account_sid: Optional[str] = None
    twilio_auth_token: Optional[str] = None
    twilio_from_number: Optional[str] = None

    database_url: str = "sqlite+aiosqlite:///./tayari.db"

    # How long someone stays signed in after their last visit.
    session_days: int = 60

    # Email for password resets (app/services/mailer.py). Off until host, user, password and
    # from are set.
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_from: Optional[str] = None
    # For port 465, which is encrypted from the start. Port 587 is not.
    smtp_ssl: bool = False
    # Where the link in a reset email goes.
    app_url: str = "https://tayari.pages.dev"

    # Risk alerts in browsers (app/services/push.py). Off until both keys are set.
    vapid_public_key: Optional[str] = None
    vapid_private_key: Optional[str] = None
    vapid_subject: str = "https://tayari.pages.dev"

    # Risk alerts on Android (app/services/fcm.py): the service-account key from the Firebase
    # console, as JSON or as base64 of it.
    fcm_service_account: Optional[str] = None

    # Tayari's voice service (voice/ in this repository). Without it the apps read advice aloud
    # with the voices of the phone.
    voice_url: Optional[str] = None

    # Weather, river and terrain data (Open-Meteo). Asked directly, it refuses our server after some
    # 15 new places in a minute, so our site asks for us and keeps copies (frontend/edge/feeds.js).
    # USGS and the Smithsonian are asked directly (app/hazards/feeds/).
    feeds_base: str = "https://tayari.pages.dev/feeds"

    # A site that may call this API, next to our own (app/main.py).
    frontend_url: str = "http://localhost:3000"

    # Nothing reads these any more.
    app_name: str = "Tayari"
    forecast_days: int = 7
    past_days: int = 30

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_password and self.smtp_from)

    def feed(self, name: str) -> str:
        """The address of one feed: weather, archive, flood, elevation or geocode."""
        return f"{self.feeds_base}/{name}"


settings = Settings()
