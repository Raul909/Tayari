"""Flood advice for a river, which has Somali and Swahili text that people wrote."""

import unittest
from datetime import datetime
from unittest import mock

from app.advice import basin_advisory, cache, llm
from app.basins.catalog import find_basin
from app.basins.impact import compute_impact
from app.config import settings
from app.models.schemas import FloodRiskScore, Language, RiskLevel, UserRole
from tests.advice.scripted_model import ENGLISH, PRIMARY, ScriptedModel


class BasinAdvisoryTest(unittest.IsolatedAsyncioTestCase):
    async def advise(self, model, language):
        async def nothing_saved(_key):
            return None

        risk = FloodRiskScore(
            basin_id="shabelle", risk_level=RiskLevel.HIGH, probability=0.8,
            probabilities_7day=[0.5, 0.8, 0.7, 0.4, 0.3, 0.2, 0.1],
            threshold_exceedance_days=2, generated_at=datetime.utcnow(),
        )
        basin = find_basin("shabelle")
        with (
            mock.patch.object(settings, "groq_api_key", "test-key"),
            mock.patch.object(llm, "complete", model),
            mock.patch.object(cache, "load_saved", nothing_saved),
            mock.patch.object(basin_advisory, "_cache", cache.AdvisoryCache()),
        ):
            return await basin_advisory.generate_advisory(
                basin, risk, compute_impact("shabelle", RiskLevel.HIGH), UserRole.FARMER, language,
            )

    async def test_primary_model_down_serves_the_written_somali_advice(self):
        model = ScriptedModel(ENGLISH, primary_down=True)
        result = await self.advise(model, Language.SOMALI)
        self.assertFalse(result.ai_generated)
        self.assertEqual(result.language, Language.SOMALI)
        self.assertEqual(model.only, [None, PRIMARY])
