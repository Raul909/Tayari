"""
Sending to Android phones through Firebase Cloud Messaging (HTTP v1 API).

Authenticates with the project's service-account key (FCM_SERVICE_ACCOUNT),
exchanging it for a short-lived OAuth token that google-auth refreshes as
needed. Without the key, `enabled()` is False and nothing is sent — phones can
still subscribe, and start receiving alerts once the key is set.
"""

import base64
import json
import logging
import threading
from functools import lru_cache
from typing import Optional

import requests

from app.config import settings

logger = logging.getLogger(__name__)

_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
_lock = threading.Lock()


@lru_cache(maxsize=1)
def _service_account() -> Optional[dict]:
    raw = (settings.fcm_service_account or "").strip()
    if not raw:
        return None
    try:
        if not raw.startswith("{"):
            raw = base64.b64decode(raw + "=" * (-len(raw) % 4)).decode()
        info = json.loads(raw)
        return info if info.get("project_id") and info.get("private_key") else None
    except Exception as e:  # noqa: BLE001
        logger.error(f"FCM: FCM_SERVICE_ACCOUNT is not a valid service-account key ({type(e).__name__})")
        return None


def enabled() -> bool:
    return _service_account() is not None


@lru_cache(maxsize=1)
def _credentials():
    from google.oauth2 import service_account

    return service_account.Credentials.from_service_account_info(_service_account(), scopes=[_SCOPE])


def _access_token() -> str:
    import google.auth.transport.requests

    creds = _credentials()
    with _lock:
        if not creds.valid:
            creds.refresh(google.auth.transport.requests.Request())
        return creds.token


def send(token: str, title: str, body: str, data: dict, tag: str) -> int:
    """
    Send one alert. Returns an HTTP-like status: 200 on success, 404 when the
    phone is gone (uninstalled, token rotated), other codes otherwise.
    Blocking — call through asyncio.to_thread.
    """
    info = _service_account()
    if info is None:
        return 0
    message = {
        "message": {
            "token": token,
            "notification": {"title": title, "body": body},
            # Values must be strings in FCM data payloads.
            "data": {k: str(v) for k, v in data.items() if v is not None},
            "android": {"priority": "high", "notification": {"tag": tag}},
        }
    }
    try:
        resp = requests.post(
            f"https://fcm.googleapis.com/v1/projects/{info['project_id']}/messages:send",
            json=message,
            headers={"Authorization": f"Bearer {_access_token()}"},
            timeout=15,
        )
    except Exception as e:  # noqa: BLE001
        logger.warning(f"FCM: send failed ({type(e).__name__}: {e})")
        return 0
    if resp.status_code == 200:
        return 200
    # A token that no longer exists comes back as 404 UNREGISTERED, or 400
    # INVALID_ARGUMENT when it was never valid: both mean forget it.
    text = resp.text[:300]
    if resp.status_code == 404 or "UNREGISTERED" in text or ("INVALID_ARGUMENT" in text and "token" in text.lower()):
        return 404
    logger.warning(f"FCM: HTTP {resp.status_code}: {text}")
    return resp.status_code
