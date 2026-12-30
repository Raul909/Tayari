"""
The nine hazards, one file each.

Each file has a `hazard` and an `assess(ctx)`, which only reads the context: no requests, no
shared state, and no knowledge of the others. So one can fail and the other eight still answer.
"""

from types import ModuleType

from app.hazards.assessors import (
    cyclone,
    drought,
    earthquake,
    flood,
    heat,
    landslide,
    tsunami,
    volcano,
    wildfire,
)

# Decides ties: roughly by how little time people would have to act.
ASSESSORS: tuple[ModuleType, ...] = (
    earthquake,
    tsunami,
    volcano,
    flood,
    cyclone,
    landslide,
    wildfire,
    heat,
    drought,
)
