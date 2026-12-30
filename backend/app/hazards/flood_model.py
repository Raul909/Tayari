"""
How likely a river is to flood on each of the next seven days.

One formula with four parts, each easy to explain: how close the forecast flow comes to the
flood level, whether the river is rising, how much rain fell and is coming upstream, and the
season. The flood page of a basin and the flood card of any other place both use it, so
"will the river flood?" has one answer.
"""

from datetime import date, datetime
from typing import Optional

import numpy as np

from app.hazards.feeds.weather import DailyRain
from app.hazards.scoring import to_risk_level
from app.models.schemas import BasinConfig, DailyDischarge, FloodRiskScore

# No flood forecast is ever certain, and a warning that says "100%" and is wrong once is
# not believed again.
MAX_PROBABILITY = 0.95

DAYS_AHEAD = range(1, 8)


def compute_flood_risk(
    basin: BasinConfig, river: list[DailyDischarge], rain: list[DailyRain],
) -> FloodRiskScore:
    """The risk from the river's flow and the rain upstream, both past and forecast."""
    features = _features(basin, river, rain)
    probabilities = _daily_probabilities(basin, features)
    # The next three days decide the level: that is the time in which people can still act.
    probability = max(probabilities[:3])
    return FloodRiskScore(
        basin_id=basin.id,
        risk_level=to_risk_level(probability),
        probability=round(probability, 3),
        probabilities_7day=[round(p, 3) for p in probabilities],
        threshold_exceedance_days=_days_until_flood_level(basin, river),
        confidence=_confidence(features),
        model_features=features,
        generated_at=datetime.utcnow(),
    )


def _today_in(series: list) -> Optional[int]:
    today = date.today()
    return next((i for i, day in enumerate(series) if day.date == today), None)


def _today_or_middle(series: list) -> int:
    """Where today is. A series that somehow lacks it is taken to be centred on it."""
    today = _today_in(series)
    return len(series) // 2 if today is None else today


def _flow(river: list[DailyDischarge], day: int) -> Optional[float]:
    return river[day].discharge_mean if day < len(river) else None


def _features(basin: BasinConfig, river: list[DailyDischarge], rain: list[DailyRain]) -> dict:
    """The numbers the formula reads. They are also sent to clients, which show some of them."""
    features = {}

    today = _today_or_middle(river)
    current = _flow(river, today) or 0.0
    features["discharge_current"] = current
    features["discharge_anomaly"] = (
        current / basin.historical_median_m3s if basin.historical_median_m3s > 0 else 1.0
    )
    features["discharge_flood_ratio"] = _over_flood_level(basin, current)

    ahead = [_flow(river, today + n) for n in DAYS_AHEAD]
    ahead = [current if flow is None else flow for flow in ahead]
    for n, flow in zip(DAYS_AHEAD, ahead):
        features[f"discharge_forecast_d{n}"] = flow

    recent = [_flow(river, day) for day in range(max(0, today - 2), today + 1)]
    recent = [flow for flow in recent if flow is not None]
    features["discharge_trend_3d"] = (
        (recent[-1] - recent[0]) / len(recent) if len(recent) >= 2 else 0.0
    )
    features["discharge_forecast_max"] = max(ahead)

    today = _today_or_middle(rain)
    fallen = [day.precipitation_sum for day in rain[: today + 1]]
    coming = [day.precipitation_sum for day in rain[today + 1 : today + 4]]
    coming += [0.0] * (3 - len(coming))
    features["precip_cumulative_3d"] = sum(fallen[-3:])
    features["precip_cumulative_7d"] = sum(fallen[-7:])
    for n, mm in enumerate(coming, start=1):
        features[f"precip_forecast_d{n}"] = mm
    features["precip_forecast_3d_total"] = sum(coming)

    # East Africa's two rainy seasons: October to December, and March to May.
    month = date.today().month
    features["month"] = month
    features["is_ond_season"] = 1.0 if month in (10, 11, 12) else 0.0
    features["is_mam_season"] = 1.0 if month in (3, 4, 5) else 0.0
    return features


def _over_flood_level(basin: BasinConfig, flow: float) -> float:
    return flow / basin.flood_threshold_m3s if basin.flood_threshold_m3s > 0 else 0.0


def _daily_probabilities(basin: BasinConfig, features: dict) -> list[float]:
    rising = (
        features["discharge_trend_3d"] / basin.historical_median_m3s
        if basin.historical_median_m3s > 0 else 0
    )
    trend_factor = 1.0 + min(max(rising, -0.3), 0.3)
    rain_factor = _rain_factor(
        features["precip_cumulative_3d"] + features["precip_forecast_3d_total"]
    )
    season_factor = (
        1.1 if features["is_ond_season"] else 1.05 if features["is_mam_season"] else 1.0
    )

    probabilities = []
    for n in DAYS_AHEAD:
        ratio = _over_flood_level(basin, features[f"discharge_forecast_d{n}"])
        probability = _sigmoid(ratio, midpoint=0.7, steepness=6.0)
        probability = probability * trend_factor * rain_factor * season_factor
        # The further ahead, the less sure the forecast.
        probability *= 1.0 - (n - 1) * 0.05
        probabilities.append(max(0.0, min(MAX_PROBABILITY, probability)))
    return probabilities


def _rain_factor(total_mm: float) -> float:
    """Rain upstream today is water in the river in two or three days."""
    if total_mm > 50:
        return 1.3
    if total_mm > 30:
        return 1.15
    if total_mm > 15:
        return 1.05
    return 1.0


def _sigmoid(x: float, midpoint: float, steepness: float) -> float:
    z = max(-20, min(20, steepness * (x - midpoint)))
    return 1.0 / (1.0 + np.exp(-z))


def _days_until_flood_level(basin: BasinConfig, river: list[DailyDischarge]) -> Optional[int]:
    today = _today_in(river)
    if today is None:
        return None
    for n in DAYS_AHEAD:
        flow = _flow(river, today + n)
        if flow is not None and flow >= basin.flood_threshold_m3s:
            return n
    return None


def _confidence(features: dict) -> float:
    """The share of the three inputs (flow now, flow ahead, rain) that hold a real signal."""
    signals = [
        features["discharge_current"] > 0,
        features["discharge_forecast_d1"] > 0,
        features["precip_cumulative_3d"] > 0 or features["precip_forecast_3d_total"] > 0,
    ]
    return round(sum(signals) / len(signals), 2)
