"""Answers that several routes give in the same way."""

from datetime import datetime

from fastapi import HTTPException
from fastapi.responses import Response

from app.basins.catalog import find_basin
from app.models.schemas import BasinConfig


def basin_or_404(basin_id: str) -> BasinConfig:
    basin = find_basin(basin_id)
    if basin is None:
        raise HTTPException(status_code=404, detail=f"Basin '{basin_id}' not found")
    return basin


def check_coordinates(latitude: float, longitude: float) -> None:
    if not (-90.0 <= latitude <= 90.0):
        raise HTTPException(status_code=422, detail="latitude must be between -90 and 90")
    if not (-180.0 <= longitude <= 180.0):
        raise HTTPException(status_code=422, detail="longitude must be between -180 and 180")


def stored_answer(body: str, stored_at: datetime) -> Response:
    """
    The last good answer, sent because there is no new one. The header says so to the apps and
    to the caching policy. The body has its own `generated_at`, which is the age people see.
    """
    return Response(
        content=body,
        media_type="application/json",
        headers={"X-Tayari-Snapshot": stored_at.isoformat()},
    )
