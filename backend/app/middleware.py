"""What happens to every request: a limit on how many and how long, and the headers sent back."""

import asyncio
import logging

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.cache_policy import SNAPSHOT_POLICY, cache_policy

logger = logging.getLogger(__name__)

# A first look at a place makes eight calls to outside feeds, some of them slow.
REQUEST_TIMEOUT_SECONDS = 45
_semaphore = asyncio.Semaphore(100)


class ConcurrencyLimitMiddleware(BaseHTTPMiddleware):
    """
    Caps how many requests run at once and how long any one may take.

    Only a timeout becomes a 504. Every other error is raised again, so it reaches the log
    with its traceback instead of being reported as a busy server.
    """

    async def dispatch(self, request: Request, call_next):
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT_SECONDS):
                async with _semaphore:
                    return await call_next(request)
        except asyncio.TimeoutError:
            logger.warning(
                f"Request timed out after {REQUEST_TIMEOUT_SECONDS}s: {request.method} {request.url.path}"
            )
            return JSONResponse({"detail": "Request timeout"}, status_code=504)
        except Exception:
            logger.exception(f"Unhandled error handling {request.method} {request.url.path}")
            raise


async def add_response_headers(request: Request, call_next):
    """Security headers on every response, and the caching policy on successful GETs."""
    response = await call_next(request)
    headers = response.headers
    headers["X-Content-Type-Options"] = "nosniff"
    headers["X-XSS-Protection"] = "1; mode=block"
    headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.method == "GET" and response.status_code == 200:
        is_snapshot = "x-tayari-snapshot" in headers
        headers["Cache-Control"] = SNAPSHOT_POLICY if is_snapshot else cache_policy(request.url.path)
    elif "cache-control" not in headers:
        # An error must not be stored and served to the next visitors as if it were the answer.
        headers["Cache-Control"] = "no-store"
    return response
