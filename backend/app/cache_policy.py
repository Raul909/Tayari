"""
How long each answer may be kept, by browsers, the phone app and the edge.

Tayari's edge gateway (frontend/functions/api) stores whatever this table marks public and
nothing else, so this is the one place that decides how fresh an answer must be:

  max-age                 how long a browser or the phone app may reuse it
  s-maxage                how long the edge serves it without asking us
  stale-while-revalidate  how much longer the edge may serve it while it fetches a new copy
  stale-if-error          how long the edge may keep serving it when this server is down

The last one keeps Tayari answering through an outage. Every client shows the data's own
time, so an old answer is never mistaken for a new one.
"""

import re

_POLICIES = [
    # Live: earthquakes feed tsunami warnings, which count in minutes.
    (r"^/api/hazards$", "public, max-age=60, s-maxage=60, stale-while-revalidate=60, stale-if-error=86400"),
    (r"^/api/hazards/events/live$", "public, max-age=60, s-maxage=120, stale-while-revalidate=120, stale-if-error=86400"),
    # Generated text, already kept for hours on the server.
    (r"^/api/hazards/[a-z_]+/advisory$", "public, max-age=300, s-maxage=1800, stale-while-revalidate=1800, stale-if-error=86400"),
    (r"^/api/advisory/[\w-]+$", "public, max-age=300, s-maxage=1800, stale-while-revalidate=1800, stale-if-error=86400"),
    # Rivers move hourly.
    (r"^/api/forecasts/[\w-]+(/history)?$", "public, max-age=60, s-maxage=600, stale-while-revalidate=600, stale-if-error=86400"),
    (r"^/api/basins$", "public, max-age=300, s-maxage=3600, stale-while-revalidate=3600, stale-if-error=604800"),
    # Places, terrain and the list of hazards barely change.
    (r"^/api/hazards/types$", "public, max-age=3600, s-maxage=86400, stale-while-revalidate=86400, stale-if-error=604800"),
    (r"^/api/places/search$", "public, max-age=86400, s-maxage=604800, stale-if-error=604800"),
    (r"^/api/places/high-ground$", "public, max-age=86400, s-maxage=604800, stale-if-error=604800"),
    # Shared, but people expect a new report to show up quickly. The edge also drops this
    # entry whenever a report is posted through it.
    (r"^/api/reports$", "public, max-age=0, s-maxage=15, stale-while-revalidate=15, stale-if-error=3600"),
    # A clip's address is made from its words and voice, so it never changes.
    (r"^/api/speech/", "public, max-age=604800, s-maxage=2592000, immutable"),
    # Photos and voice notes get a new name for every file.
    (r"^/(uploads|static/audio)/", "public, max-age=604800, s-maxage=2592000, immutable"),
]
_CACHE_POLICY = [(re.compile(pattern), policy) for pattern, policy in _POLICIES]

# A stored fallback may be kept, but not for long: the live answer may already be back.
SNAPSHOT_POLICY = "public, max-age=30, s-maxage=30, stale-if-error=86400"


def cache_policy(path: str) -> str:
    """The Cache-Control for a successful GET. Anything not listed is private."""
    for pattern, policy in _CACHE_POLICY:
        if pattern.match(path):
            return policy
    return "private, no-store"
