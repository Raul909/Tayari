"""
How often one person may call, and who "one person" is.

The connection never comes from the caller. It crosses Cloudflare and Coolify's proxy, so
the socket's address is shared by every visitor and would put the whole world in one bucket.
Each proxy appends the address it heard from to X-Forwarded-For. Reading that list from the
right, past the proxies we know, ends at the first address nobody we trust vouched for: the
caller. Reading from the left would let anyone pick their own bucket with a forged header.
"""

import ipaddress
from functools import lru_cache

from slowapi import Limiter
from starlette.requests import Request

# Cloudflare's published ranges (cloudflare.com/ips). A stale entry only costs precision:
# one proxy would be counted as a caller.
_CLOUDFLARE = [ipaddress.ip_network(network) for network in (
    "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22",
    "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20", "188.114.96.0/20",
    "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13",
    "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22",
    "2400:cb00::/32", "2606:4700::/32", "2803:f800::/32", "2405:b500::/32",
    "2405:8100::/32", "2a06:98c0::/29", "2c0f:f248::/32",
)]


@lru_cache(maxsize=4096)
def _is_proxy(address: str) -> bool:
    """True for Cloudflare, private, loopback and link-local addresses."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        # Not an address at all: skip it rather than let garbage become someone's bucket.
        return True
    if ip.is_private or ip.is_loopback or ip.is_link_local:
        return True
    return any(ip in network for network in _CLOUDFLARE)


def client_ip(request: Request) -> str:
    """The best available address for the person behind our proxies."""
    forwarded = request.headers.get("x-forwarded-for", "")
    for hop in reversed([h.strip() for h in forwarded.split(",") if h.strip()]):
        if not _is_proxy(hop):
            return hop
    # Every hop was a proxy, or there were none: Cloudflare's own header, then the socket,
    # so local development works.
    return (
        request.headers.get("cf-connecting-ip")
        or (request.client.host if request.client else "unknown")
    )


limiter = Limiter(
    key_func=client_ip,
    default_limits=["60/minute", "1000/hour"],
    storage_uri="memory://",
)
