"""
The advisory pipeline end to end, with the model replaced by a script.

Generate in English, translate, check, retry once, fall back: each step is
exercised with the kinds of output models really produce, without network
access or quota.
"""

import unittest
from datetime import datetime, timezone

from app.config import settings
from app.hazards import advisory as hazard_advisory
from app.hazards.cache import TTLCache
from app.models.hazards import HazardRisk, HazardType, LocationRef, Onset
from app.models.schemas import Language, RiskLevel, UserRole
from app.services import advisory, llm

ENGLISH = """TITLE: Cyclone expected to reach Khulna within 2 days
BODY: A strong cyclone is forecast to reach the Khulna coast within 2 days, with winds near 120 km/h and a storm surge.
ACTIONS:
- Bring boats ashore and tie them down above the surge line.
- Fill containers with drinking water today.
- Do not go out on the water until the warning ends."""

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


PRIMARY = frozenset({advisory.PRIMARY_TRANSLATOR})
BOTH = frozenset({advisory.PRIMARY_TRANSLATOR, advisory.FALLBACK_TRANSLATOR})


class ScriptedModel:
    """
    Stands in for llm.complete: returns the given replies in order, and records
    which models each call was limited to (None: the whole chain).
    primary_down: the primary is busy, so a call limited to it fails.
    translators_down: both measured translators are busy, so every limited
    call fails (only the chain's last model, which may not translate, is up).
    """

    def __init__(self, *replies, primary_down=False, translators_down=False):
        self.replies = list(replies)
        self.prompts: list[str] = []
        self.only: list[frozenset | None] = []
        self.primary_down = primary_down
        self.translators_down = translators_down

    def __call__(self, _client, messages, *, max_tokens, temperature, only=None):
        self.prompts.append(messages[-1]["content"])
        self.only.append(frozenset(only) if only is not None else None)
        if only is not None and (self.translators_down or (self.primary_down and set(only) == PRIMARY)):
            raise RuntimeError("every model failed; last: RateLimitError")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def cyclone_risk() -> HazardRisk:
    return HazardRisk(
        hazard=HazardType.CYCLONE,
        label="Cyclone and severe storm",
        icon="cyclone",
        risk_level=RiskLevel.HIGH,
        score=0.7,
        susceptibility=0.8,
        headline="A strong cyclone is forecast within 2 days",
        onset=Onset.RAPID if hasattr(Onset, "RAPID") else list(Onset)[0],
        assessed_at=datetime.now(timezone.utc),
    )


KHULNA = LocationRef(latitude=22.8, longitude=89.55, name="Khulna", country="Bangladesh", country_code="BD")


class PipelineTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self._saved = (llm.complete, llm.client, settings.groq_api_key)
        settings.groq_api_key = "test-key"
        llm.client = lambda: None
        # Fresh caches, so each test sees its own scripted replies.
        hazard_advisory._advisory_cache = TTLCache(ttl_seconds=60, max_entries=16)
        hazard_advisory._template_cache = TTLCache(ttl_seconds=60, max_entries=16)

    def tearDown(self):
        llm.complete, llm.client, settings.groq_api_key = self._saved

    async def advise(self, model, language, role=UserRole.FISHER):
        llm.complete = model
        return await hazard_advisory.generate_hazard_advisory(cyclone_risk(), KHULNA, role, language)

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
        hazard_advisory._advisory_cache = TTLCache(ttl_seconds=60, max_entries=16)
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


class FloodPipelineTest(unittest.IsolatedAsyncioTestCase):
    """The river-basin advisories, which have human-written Somali and Swahili text."""

    def setUp(self):
        self._saved = (
            llm.complete, llm.client, settings.groq_api_key,
            advisory._load_persisted_advisory, advisory._store_persisted_advisory,
            advisory._get_cached_english_block,
        )
        settings.groq_api_key = "test-key"
        llm.client = lambda: None
        advisory._advisory_cache.clear()
        advisory._english_base_cache.clear()

        async def nothing(*_args, **_kwargs):
            return None

        # No database in tests: the persisted cache is empty and never written.
        advisory._load_persisted_advisory = nothing
        advisory._store_persisted_advisory = nothing
        advisory._get_cached_english_block = nothing

    def tearDown(self):
        (llm.complete, llm.client, settings.groq_api_key,
         advisory._load_persisted_advisory, advisory._store_persisted_advisory,
         advisory._get_cached_english_block) = self._saved

    async def advise(self, model, language):
        from app.models.schemas import FloodRiskScore, ImpactAssessment

        llm.complete = model
        risk = FloodRiskScore(
            basin_id="shabelle", risk_level=RiskLevel.HIGH, probability=0.8,
            probabilities_7day=[0.5, 0.8, 0.7, 0.4, 0.3, 0.2, 0.1],
            threshold_exceedance_days=2, generated_at=datetime.utcnow(),
        )
        impact = ImpactAssessment(
            basin_id="shabelle", risk_level=RiskLevel.HIGH, estimated_population_at_risk=48000,
            schools_at_risk=12, clinics_at_risk=2, hospitals_at_risk=1, markets_at_risk=4,
            flood_zone_km=5.0,
        )
        return await advisory.generate_advisory(
            risk, impact, "Shabelle", "Shabelle River", "Somalia", UserRole.FARMER, language,
        )

    async def test_primary_model_down_serves_the_written_somali_advice(self):
        model = ScriptedModel(ENGLISH, primary_down=True)
        result = await self.advise(model, Language.SOMALI)
        self.assertFalse(result.ai_generated)
        self.assertEqual(result.language, Language.SOMALI)
        self.assertEqual(model.only, [None, PRIMARY])


class ModelChainTest(unittest.TestCase):
    """llm.complete itself: the fallback chain, and limiting it to some models."""

    class Client:
        def __init__(self, failing):
            self.failing, self.tried = set(failing), []
            self.chat = type("Chat", (), {})()
            self.chat.completions = type("Completions", (), {})()
            self.chat.completions.create = self.create

        def create(self, **kwargs):
            self.tried.append(kwargs["model"])
            if kwargs["model"] in self.failing:
                raise RuntimeError("rate limited")
            message = type("M", (), {"content": "ok"})()
            return type("R", (), {"choices": [type("C", (), {"message": message})()]})()

    def setUp(self):
        self._saved = (settings.groq_model, settings.groq_fallback_models)
        settings.groq_model, settings.groq_fallback_models = "primary", "second,third"

    def tearDown(self):
        settings.groq_model, settings.groq_fallback_models = self._saved

    def complete(self, client, **kwargs):
        return llm.complete(client, [{"role": "user", "content": "x"}],
                            max_tokens=5, temperature=0, **kwargs)

    def test_a_busy_primary_falls_through_to_the_next_model(self):
        client = self.Client({"primary"})
        self.assertEqual(self.complete(client), "ok")
        self.assertEqual(client.tried, ["primary", "second"])

    def test_a_limited_call_never_tries_another_model(self):
        client = self.Client({"primary"})
        with self.assertRaises(RuntimeError):
            self.complete(client, only={"primary"})
        self.assertEqual(client.tried, ["primary"])

    def test_limits_keep_chain_order_and_skip_the_rest(self):
        client = self.Client({"primary", "second"})
        with self.assertRaises(RuntimeError):
            self.complete(client, only={"second", "primary"})
        self.assertEqual(client.tried, ["primary", "second"])
        client = self.Client({"primary"})
        self.assertEqual(self.complete(client, only={"primary", "third"}), "ok")
        self.assertEqual(client.tried, ["primary", "third"])


if __name__ == "__main__":
    unittest.main()
