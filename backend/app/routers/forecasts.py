"""The eight basins: the list, the full forecast of one, its history and its advice."""

import asyncio

from fastapi import APIRouter, HTTPException, Query, Request

from app.advice.basin_advisory import generate_advisory, sms_text
from app.basins.assessment import (
    assess, fetch_river_and_rain, flow_today, latest_flow, summarize, summary_of,
)
from app.basins.catalog import all_basins
from app.hazards.cache import TTLCache
from app.hazards.feeds.rivers import fetch_historical_discharge
from app.limiter import limiter
from app.models.schemas import (
    BasinConfig, BasinSummary, DailyDischarge, DischargeTimeSeries, FullForecast, Language, UserRole,
)
from app.routers.shared import basin_or_404, stored_answer
from app.services import snapshots

router = APIRouter()

_cache = TTLCache(ttl_seconds=300, max_entries=4096)


def _series(basin: BasinConfig, river: list[DailyDischarge]) -> DischargeTimeSeries:
    return DischargeTimeSeries(
        basin_id=basin.id,
        data=river,
        flood_threshold=basin.flood_threshold_m3s,
        warning_threshold=basin.warning_threshold_m3s,
        historical_median=basin.historical_median_m3s,
    )


@router.get("/basins", response_model=list[BasinSummary])
@limiter.limit("30/minute")
async def list_basins(request: Request):
    """
    List all monitored basins with their current risk levels.

    Returns quick-loading summary data. For full forecasts,
    use GET /forecasts/{basin_id}.

    All basins are summarized concurrently so total latency is roughly one
    upstream round-trip rather than the sum across every basin.
    """
    summaries = _cache.get("basins_list")
    if summaries is None:
        summaries = await asyncio.gather(*(summarize(basin) for basin in all_basins()))
        _cache.set("basins_list", summaries)
    return summaries


@router.get("/forecasts/{basin_id}", response_model=FullForecast)
@limiter.limit("20/minute")
async def get_forecast(
    request: Request,
    basin_id: str,
    role: UserRole = Query(UserRole.GENERAL, description="Target audience role"),
    language: Language = Query(Language.ENGLISH, description="Advisory language"),
):
    """
    Get the full forecast for a basin, including:
    - Discharge time series (past 30 days + 7-day forecast)
    - Flood risk score with 7-day probabilities
    - Impact assessment (population + infrastructure at risk)
    - AI-generated multilingual advisory
    """
    key = f"forecast_{basin_id}_{role.value}_{language.value}"
    known = _cache.get(key)
    if known is not None:
        return known

    basin = basin_or_404(basin_id)
    try:
        river, rain = await fetch_river_and_rain(
            basin, forecast_days=7, river_past_days=30, rain_past_days=14
        )
    except Exception as e:  # noqa: BLE001
        stored = await snapshots.load(key)
        if stored:
            return stored_answer(*stored)
        raise HTTPException(
            status_code=502, detail=f"River data feeds are unavailable ({type(e).__name__})"
        )

    risk, impact = assess(basin, river, rain)
    advisory = await generate_advisory(basin, risk, impact, role, language)
    flow = flow_today(river)
    forecast = FullForecast(
        basin=summary_of(basin, risk, latest_flow(river) if flow is None else flow),
        discharge=_series(basin, river),
        risk=risk,
        impact=impact,
        advisory=advisory,
    )
    _cache.set(key, forecast)
    snapshots.save(key, "forecast", forecast.model_dump_json(), min_interval=600)
    return forecast


@router.get("/forecasts/{basin_id}/history")
async def get_forecast_history(
    basin_id: str,
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
):
    """
    Get historical discharge data for a basin.
    Used for the hindcast demo (e.g., Beledweyne Nov 2023).
    """
    basin = basin_or_404(basin_id)
    river = await fetch_historical_discharge(
        basin.gauge_point.latitude, basin.gauge_point.longitude, start_date, end_date
    )
    return _series(basin, river)


@router.get("/advisory/{basin_id}", response_model=dict)
async def get_advisory(
    basin_id: str,
    role: UserRole = Query(UserRole.GENERAL),
    language: Language = Query(Language.ENGLISH),
):
    """
    Get just the AI advisory for a basin, in a specific role and language.
    Useful for the SMS preview and language switcher.
    """
    basin = basin_or_404(basin_id)
    try:
        river, rain = await fetch_river_and_rain(basin)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Data fetch error: {str(e)} ({type(e).__name__})")

    risk, impact = assess(basin, river, rain)
    advisory = await generate_advisory(basin, risk, impact, role, language)
    return {"advisory": advisory.model_dump(), "sms_text": sms_text(advisory)}
