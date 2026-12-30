"""The one HTTP client every feed shares, so connections are reused."""

import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

_client: Optional[httpx.AsyncClient] = None


def _shared() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(25.0, connect=10.0),
            headers={"User-Agent": "Tayari/2.0 (multi-hazard early warning; +https://tayari.pages.dev)"},
            limits=httpx.Limits(max_keepalive_connections=20, max_connections=60),
            follow_redirects=True,
        )
    return _client


async def close() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


async def get_json(url: str, params: dict, timeout=httpx.USE_CLIENT_DEFAULT) -> dict:
    """The answer as JSON. Raises when there is none."""
    response = await _shared().get(url, params=params, timeout=timeout)
    response.raise_for_status()
    return response.json()


async def try_json(feed: str, url: str, params: dict, timeout=httpx.USE_CLIENT_DEFAULT) -> Optional[dict]:
    """The answer as JSON, or None with the reason in the log."""
    try:
        answer = await get_json(url, params, timeout)
        if not isinstance(answer, dict):
            raise ValueError("the answer is not a JSON object")
        return answer
    except Exception as e:  # noqa: BLE001
        logger.warning(f"{feed} failed: {e}")
        return None
