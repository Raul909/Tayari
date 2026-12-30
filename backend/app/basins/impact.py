"""
Who and what a flood would reach.

The counts per risk level were worked out beforehand, from WorldPop and local records, and are
in app/data/basins.json.
"""

from app.basins.catalog import exposure
from app.models.schemas import ImpactAssessment, InfrastructureItem, RiskLevel


def compute_impact(basin_id: str, risk_level: RiskLevel) -> ImpactAssessment:
    if risk_level == RiskLevel.LOW:
        return ImpactAssessment(
            basin_id=basin_id,
            risk_level=risk_level,
            estimated_population_at_risk=0,
            schools_at_risk=0,
            clinics_at_risk=0,
            hospitals_at_risk=0,
            markets_at_risk=0,
            infrastructure_details=[],
            flood_zone_km=0,
        )

    levels, places = exposure(basin_id)
    reached = levels[risk_level.value]

    # Name as many places of each kind as the count says, in the order they are listed.
    left = {
        "school": reached["schools"],
        "clinic": reached["clinics"],
        "hospital": reached["hospitals"],
        "market": reached["markets"],
    }
    named = []
    for place in places:
        if left[place["type"]] > 0:
            left[place["type"]] -= 1
            named.append(InfrastructureItem(**place))

    return ImpactAssessment(
        basin_id=basin_id,
        risk_level=risk_level,
        estimated_population_at_risk=reached["population_at_risk"],
        schools_at_risk=reached["schools"],
        clinics_at_risk=reached["clinics"],
        hospitals_at_risk=reached["hospitals"],
        markets_at_risk=reached["markets"],
        infrastructure_details=named,
        flood_zone_km=reached["flood_zone_km"],
    )
