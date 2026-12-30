"""
Sends an alert to an Android phone (Firebase Cloud Messaging, HTTP v1).

It needs the project's service-account key in FCM_SERVICE_ACCOUNT. Without one nothing is sent,
but phones can already subscribe, and get their alerts once the key is there.
"""

import base64
import json
import logging
import threading
from functools import lru_cache
from typing import Optional

import google.auth.transport.requests
import requests
from google.oauth2 import service_account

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
    return service_account.Credentials.from_service_account_info(_service_account(), scopes=[_SCOPE])


def _access_token() -> str:
    creds = _credentials()
    with _lock:
        if not creds.valid:
            creds.refresh(google.auth.transport.requests.Request())
        return creds.token


def send(token: str, title: str, body: str, data: dict, tag: str) -> int:
    """
    Returns 200 when it was sent, 404 when the phone is gone (app removed, or it has a new
    token), 0 when Firebase could not be reached, and otherwise what Firebase answered.
    Blocking: call it in a thread.
    """
    info = _service_account()
    if info is None:
        return 0
    message = {
        "message": {
            "token": token,
            "notification": {"title": title, "body": body},
            # Firebase takes only strings here.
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
    # A token that stopped working gives 404 or UNREGISTERED. One that never worked gives
    # INVALID_ARGUMENT. Both mean: forget this phone.
    text = resp.text[:300]
    if resp.status_code == 404 or "UNREGISTERED" in text or ("INVALID_ARGUMENT" in text and "token" in text.lower()):
        return 404
    logger.warning(f"FCM: HTTP {resp.status_code}: {text}")
    return resp.status_code
