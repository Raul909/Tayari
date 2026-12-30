"""The basin file has everything the code reads from it."""

import unittest

from app.basins.catalog import all_basins, exposure, find_basin
from app.basins.impact import compute_impact
from app.models.schemas import RiskLevel


class BasinFile(unittest.TestCase):
    def test_every_basin_has_an_impact_for_every_level(self):
        for basin in all_basins():
            for level in RiskLevel:
                with self.subTest(basin=basin.id, level=level.value):
                    impact = compute_impact(basin.id, level)
                    self.assertEqual(impact.estimated_population_at_risk > 0, level != RiskLevel.LOW)

    def test_no_more_places_are_named_than_counted(self):
        for basin in all_basins():
            for level in RiskLevel:
                with self.subTest(basin=basin.id, level=level.value):
                    impact = compute_impact(basin.id, level)
                    schools = [p for p in impact.infrastructure_details if p.type == "school"]
                    self.assertLessEqual(len(schools), impact.schools_at_risk)

    def test_every_place_is_of_a_kind_that_is_counted(self):
        for basin in all_basins():
            _, places = exposure(basin.id)
            self.assertLessEqual(
                {place["type"] for place in places}, {"school", "clinic", "hospital", "market"}
            )

    def test_an_unknown_basin_is_not_found(self):
        self.assertIsNone(find_basin("atlantis"))
