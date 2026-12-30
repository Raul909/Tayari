"""Reads app/data/basins.json, once."""

import json
from functools import lru_cache
from typing import Optional

from app.models.schemas import BasinConfig
from app.paths import DATA


@lru_cache(maxsize=1)
def _data() -> dict:
    return json.loads((DATA / "basins.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def all_basins() -> list[BasinConfig]:
    return [BasinConfig(**basin) for basin in _data()["basins"]]


def find_basin(basin_id: str) -> Optional[BasinConfig]:
    return next((basin for basin in all_basins() if basin.id == basin_id), None)


def exposure(basin_id: str) -> tuple[dict, list[dict]]:
    """What a flood reaches at each risk level, and the places it can reach."""
    data = _data()
    return data["impact_data"][basin_id], data["infrastructure"][basin_id]
