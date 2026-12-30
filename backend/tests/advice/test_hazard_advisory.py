"""
Advice about a hazard, from the English text to the reader: write, translate, check, try once
more, fall back. The replies are the kinds that models really give.
"""

import unittest
from datetime import datetime, timezone
from unittest import mock

from app.advice import hazard_advisory, llm
from app.advice.cache import AdvisoryCache
from app.config import settings
from app.models.hazards import HazardRisk, HazardType, LocationRef, Onset
from app.models.schemas import Language, RiskLevel, UserRole
from tests.advice.scripted_model import BOTH, ENGLISH, PRIMARY, ScriptedModel

BENGALI = """TITLE: ২ দিনের মধ্যে খুলনায় ঘূর্ণিঝড় পৌঁছানোর আশঙ্কা
BODY: একটি শক্তিশালী ঘূর্ণিঝড় ২ দিনের মধ্যে খুলনা উপকূলে পৌঁছাতে পারে, বাতাসের গতি প্রায় ১২০ km/h এবং জলোচ্ছ্বাসের সম্ভাবনা আছে।
ACTIONS:
- নৌকা তীরে তুলে জলোচ্ছ্বাসের সীমার উপরে বেঁধে রাখুন।
- আজই পাত্রে খাবার পানি ভরে রাখুন।
- সতর্কতা শেষ না হওয়া পর্যন্ত পানিতে যাবেন না।"""

PERSIAN = """TITLE: طوفان تا ۲ روز دیگر به خولنا می‌رسد
BODY: پیش‌بینی می‌شود یک طوفان شدید ظرف ۲ روز به ساحل خولنا برسد، با بادهایی نزدیک به ۱۲۰ km/h و خیزاب طوفان.
ACTIONS:
- قایق‌ها را به ساحل بیاورید و بالاتر از خط خیزاب محکم ببندید.
- امروز ظرف‌ها را با آب آشامیدنی پر کنید.
- تا پایان هشدار به آب نروید."""

LOOPING = "TITLE: ঘূর্ণিঝড়\nBODY: " + "ঝড় " * 400


def cyclone_risk() -> HazardRisk:
    return HazardRisk(
        hazard=HazardType.CYCLONE,
        label="Cyclone and severe storm",
        icon="cyclone",
        risk_level=RiskLevel.HIGH,
        score=0.7,
        susceptibility=0.8,
        headline="A strong cyclone is forecast within 2 days",
        onset=Onset.DAYS,
        assessed_at=datetime.now(timezone.utc),
    )


KHULNA = LocationRef(latitude=22.8, longitude=89.55, name="Khulna", country="Bangladesh", country_code="BD")


class HazardAdvisoryTest(unittest.IsolatedAsyncioTestCase):
    async def advise(self, model, language, role=UserRole.FISHER):
        with (
            mock.patch.object(settings, "groq_api_key", "test-key"),
            mock.patch.object(llm, "complete", model),
            # Empty, or a test would be given the advice of the one before it.
            mock.patch.object(hazard_advisory, "_cache", AdvisoryCache()),
        ):
            return await hazard_advisory.generate_hazard_advisory(
                cyclone_risk(), KHULNA, role, language
            )

    async def test_translates_into_the_requested_language(self):
        model = ScriptedModel(ENGLISH, BENGALI)
        result = await self.advise(model, Language.BENGALI)
        self.assertEqual(result.language, Language.BENGALI)
        self.assertEqual(result.requested_language, Language.BENGALI)
        self.assertTrue(result.title.startswith("২ দিনের"))
        self.assertEqual(len(result.actions), 3)
        self.assertTrue(result.ai_generated)
        # The writer was told who the reader is, and the translator which script to use.
        self.assertIn("fisher", model.prompts[0])
        self.assertIn("Bengali script", model.prompts[1])

    async def test_leak_triggers_one_stricter_retry(self):
        leaky = BENGALI.replace("নৌকা", "boats")
        model = ScriptedModel(ENGLISH, leaky, BENGALI)
        result = await self.advise(model, Language.BENGALI)
        self.assertEqual(len(model.prompts), 3)
        self.assertIn("REJECTED", model.prompts[2])
        self.assertIn("boats", model.prompts[2])
        self.assertNotIn("boats", " ".join(result.actions))

    async def test_any_untranslated_english_word_gets_the_stricter_retry(self):
        # Not a listed word: in Bengali script, any English word is a leak.
        leaky = BENGALI.replace("খুলনা উপকূলে", "খুলনা coast")
        model = ScriptedModel(ENGLISH, leaky, BENGALI)
        result = await self.advise(model, Language.BENGALI)
        self.assertEqual(len(model.prompts), 3)
        self.assertIn("coast", model.prompts[2])
        self.assertNotIn("coast", result.body)
        self.assertEqual(result.language, Language.BENGALI)

    async def test_looping_output_never_reaches_the_reader(self):
        # Two looping attempts: the language is unusable, so the reader gets
        # the English the model wrote, labelled as English.
        model = ScriptedModel(ENGLISH, LOOPING, LOOPING)
        result = await self.advise(model, Language.BENGALI)
        self.assertEqual(result.language, Language.ENGLISH)
        self.assertEqual(result.requested_language, Language.BENGALI)
        self.assertEqual(result.title, "Cyclone expected to reach Khulna within 2 days")

    async def test_unusable_language_falls_back_to_its_second_language(self):
        # Pashto came back looping twice: Afghanistan's other national
        # language is delivered instead, and the reader is told so.
        model = ScriptedModel(ENGLISH, LOOPING, LOOPING, PERSIAN)
        result = await self.advise(model, Language.PASHTO)
        self.assertEqual(result.requested_language, Language.PASHTO)
        self.assertEqual(result.language, Language.PERSIAN)
        self.assertTrue(result.title.startswith("طوفان"))

    async def test_only_the_primary_model_translates_languages_it_alone_passed(self):
        model = ScriptedModel(ENGLISH, PERSIAN, ENGLISH, BENGALI)
        await self.advise(model, Language.PASHTO)
        # English is written by any model; Pashto only by the primary.
        self.assertEqual(model.only[:2], [None, PRIMARY])
        await self.advise(model, Language.BENGALI)
        # Bengali by either measured translator, never by the untested last model.
        self.assertEqual(model.only[2:], [None, BOTH])

    async def test_primary_model_down_never_hands_the_language_to_a_weaker_one(self):
        # The primary is rate-limited: Pashto is not attempted on a fallback
        # model; the reader gets Persian, which every model writes well.
        model = ScriptedModel(ENGLISH, PERSIAN, primary_down=True)
        result = await self.advise(model, Language.PASHTO)
        self.assertEqual(result.language, Language.PERSIAN)
        self.assertTrue(result.ai_generated)
        self.assertEqual(model.only, [None, PRIMARY, BOTH])

    async def test_primary_model_down_with_no_second_language_gives_the_english(self):
        # Somali has no second language here, and the hazard templates are
        # English: the English written for this situation beats them.
        model = ScriptedModel(ENGLISH, primary_down=True)
        result = await self.advise(model, Language.SOMALI)
        self.assertTrue(result.ai_generated)
        self.assertEqual(result.language, Language.ENGLISH)
        self.assertEqual(result.requested_language, Language.SOMALI)
        self.assertEqual(result.title, "Cyclone expected to reach Khulna within 2 days")

    async def test_no_measured_translator_gives_the_english_not_an_untested_one(self):
        # Both translators are rate-limited; the last model in the chain is
        # up but was never measured as a translator. The English it can write
        # is delivered, labelled as English.
        model = ScriptedModel(ENGLISH, translators_down=True)
        result = await self.advise(model, Language.BENGALI)
        self.assertTrue(result.ai_generated)
        self.assertEqual(result.language, Language.ENGLISH)
        self.assertEqual(result.requested_language, Language.BENGALI)
        self.assertEqual(model.only, [None, BOTH])

    async def test_model_outage_serves_the_human_written_advice(self):
        model = ScriptedModel(RuntimeError("every model failed"))
        result = await self.advise(model, Language.BENGALI)
        self.assertFalse(result.ai_generated)
        self.assertEqual(result.language, Language.ENGLISH)
        self.assertEqual(result.requested_language, Language.BENGALI)
        # The fisher's own action is in the list, near the top.
        self.assertIn("storm surge line", " ".join(result.actions[:3]))
