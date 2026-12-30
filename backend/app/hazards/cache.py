"""
What the server remembers between requests, and how it avoids doing the same work twice.

It is one process with no Redis, so this is all in memory: entries expire when the thing they
describe has moved on, and each cache has a size limit, because the keys are places and there
is no end to those.
"""

import asyncio
import time
from typing import Any, Awaitable, Callable, Optional, TypeVar

T = TypeVar("T")


class TTLCache:
    """Remembers up to `max_entries` values for `ttl_seconds` each. When full, the oldest goes first."""

    __slots__ = ("ttl", "max_entries", "_data")

    def __init__(self, ttl_seconds: float, max_entries: int = 512):
        self.ttl = ttl_seconds
        self.max_entries = max_entries
        self._data: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Optional[Any]:
        hit = self._data.get(key)
        if hit is None:
            return None
        stored_at, value = hit
        if time.time() - stored_at > self.ttl:
            self._data.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any, age_seconds: float = 0) -> None:
        """`age_seconds` is for a value that was not made just now, such as one from the database."""
        if key not in self._data and len(self._data) >= self.max_entries:
            oldest = min(self._data, key=lambda k: self._data[k][0])
            self._data.pop(oldest, None)
        self._data[key] = (time.time() - age_seconds, value)

    def __len__(self) -> int:
        return len(self._data)


def geo_key(latitude: float, longitude: float, precision: int = 2) -> str:
    """
    A cache key for a place, rounded so that neighbours share an answer. Two decimals (about
    1 km) suit weather. One (about 11 km) suits climate and earthquake history, which do not
    change over that distance.
    """
    return f"{round(latitude, precision)},{round(longitude, precision)}"


# A cache only helps the second visitor, and people do not arrive evenly: they come all at
# once, from one town, the moment something happens there. Here the first of them does the
# work and the rest wait for its result.
_inflight: dict[str, "asyncio.Task[Any]"] = {}


def _forget(key: str, task: "asyncio.Task[Any]") -> None:
    if _inflight.get(key) is task:
        del _inflight[key]
    # Read the failure even when nobody waits for it any more, or asyncio logs it a second time.
    if not task.cancelled():
        task.exception()


async def coalesce(key: str, factory: Callable[[], Awaitable[T]]) -> T:
    """
    Run `factory()` once per key at a time, and give everyone who asks meanwhile its result.

    The work runs in a task of its own, behind `shield`, so one caller who gives up cannot
    cancel it for the others.
    """
    task = _inflight.get(key)
    if task is None:
        task = asyncio.ensure_future(factory())
        _inflight[key] = task
        task.add_done_callback(lambda t: _forget(key, t))
    return await asyncio.shield(task)
