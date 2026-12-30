"""
The languages Tayari writes in agree with the evidence for them, and with every place that offers
one. A language that is offered but not written gives people English under another name.
"""

import json
import re
import unittest
from pathlib import Path

from app.advice.languages import (
    FALLBACK_LANGUAGE, LANGUAGE_NAMES, PRIMARY_MODEL_ONLY, PRIMARY_TRANSLATOR, translators_for,
)
from app.hazards.country_languages import COUNTRY_LANGUAGES
from app.models.schemas import RETIRED_LANGUAGES, Language, canonical_language

REPO = Path(__file__).resolve().parents[3]
CODES = sorted(lang.value for lang in Language)


class BackendLanguages(unittest.TestCase):
    def test_every_language_is_named_to_the_model(self):
        self.assertEqual(set(LANGUAGE_NAMES), set(Language))

    def test_retired_codes_resolve_to_a_served_language(self):
        for old, new in RETIRED_LANGUAGES.items():
            with self.subTest(old=old):
                self.assertNotIn(old, CODES, "a retired code is still offered")
                self.assertEqual(Language(old).value, new)
                self.assertEqual(canonical_language(old), new)

    def test_unknown_codes_are_still_rejected(self):
        with self.assertRaises(ValueError):
            Language("xx")
        self.assertEqual(canonical_language("xx"), "en")
        self.assertEqual(canonical_language(None), "en")

    def test_fallbacks_lead_somewhere_better(self):
        for language, second in FALLBACK_LANGUAGE.items():
            with self.subTest(language=language):
                self.assertNotEqual(language, second)
                # The second language must itself be safe on every model,
                # or a primary-model outage would deliver it badly too.
                self.assertNotIn(second, PRIMARY_MODEL_ONLY)

    def test_translators_are_the_models_the_evaluation_measured(self):
        evaluated = {
            json.loads(f.read_text())["meta"]["translator"]
            for f in (REPO / "docs/language-accuracy").glob("*.json")
        }
        for language in Language:
            with self.subTest(language=language):
                self.assertTrue(translators_for(language) <= evaluated)
        self.assertEqual(translators_for(Language.PASHTO), {PRIMARY_TRANSLATOR})

    def test_every_language_is_offered_somewhere(self):
        offered = {lang for langs in COUNTRY_LANGUAGES.values() for lang in langs}
        self.assertEqual(offered | {Language.ENGLISH}, set(Language))

    def test_country_codes_are_iso_alpha2(self):
        for code in COUNTRY_LANGUAGES:
            self.assertRegex(code, r"^[a-z]{2}$")

    def test_basins_offer_only_served_languages(self):
        basins = json.loads((REPO / "backend/app/data/basins.json").read_text())["basins"]
        for basin in basins:
            with self.subTest(basin=basin["id"]):
                self.assertTrue(set(basin["languages"]) <= set(CODES))
                self.assertIn("en", basin["languages"])


class ReportAgrees(unittest.TestCase):
    """docs/language-accuracy.md is the evidence; the code must do what it says."""

    def outcomes(self):
        text = (REPO / "docs/language-accuracy.md").read_text()
        rows = re.findall(r"^\| [^|]+ \| `(\w+)` \| [^|]+ \| [^|]+ \| ([^|]+) \|$", text, re.M)
        return {code: outcome.strip() for code, outcome in rows}

    def test_offered_languages_are_the_ones_that_passed(self):
        outcomes = self.outcomes()
        self.assertTrue(outcomes, "no result table found")
        passed = {c for c, o in outcomes.items() if o.startswith("Offered")}
        self.assertEqual(passed | {"en"}, set(CODES))

    def test_primary_only_languages_match(self):
        primary = {c for c, o in self.outcomes().items() if o == "Offered, primary model only"}
        self.assertEqual(primary, {lang.value for lang in PRIMARY_MODEL_ONLY})

    def test_retired_languages_match(self):
        retired = {c for c, o in self.outcomes().items() if o == "Retired"}
        self.assertEqual(retired, set(RETIRED_LANGUAGES))
