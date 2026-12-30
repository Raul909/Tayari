"""The two statistics the long records are reduced to."""

import math
from typing import Optional


def mean(values: list[float]) -> Optional[float]:
    return round(sum(values) / len(values), 2) if values else None


def percentile(values: list[float], q: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(math.ceil(q * len(ordered)) - 1)))
    return round(ordered[index], 2)
