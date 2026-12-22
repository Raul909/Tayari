"""
Languages: the list the backend writes in, and every place that offers one,
must agree. A button for a language the backend no longer writes sends the
reader English labelled as something else; a retired code saved by an older
app must still resolve to a language that is served.
"""

import json
import re
import unittest
from pathlib import Path

from app.hazards.engine import COUNTRY_LANGUAGES
from app.models.schemas import RETIRED_LANGUAGES, Language, canonical_language
from app.services import advisory

REPO = Path(__file__).resolve().parents[2]
CODES = sorted(lang.value for lang in Language)


class BackendLanguages(unittest.TestCase):
    def test_every_language_is_named_to_the_model(self):
        self.assertEqual(set(advisory.LANGUAGE_NAMES), set(Language))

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
        for language, second in advisory.FALLBACK_LANGUAGE.items():
            with self.subTest(language=language):
                self.assertNotEqual(language, second)
                # The second language must itself be safe on every model,
                # or a primary-model outage would deliver it badly too.
                self.assertNotIn(second, advisory.PRIMARY_MODEL_ONLY)

    def test_translators_are_the_models_the_evaluation_measured(self):
        evaluated = {
            json.loads(f.read_text())["meta"]["translator"]
            for f in (REPO / "docs/language-accuracy").glob("*.json")
        }
        for language in Language:
            with self.subTest(language=language):
                self.assertTrue(advisory.translators_for(language) <= evaluated)
        self.assertEqual(advisory.translators_for(Language.PASHTO), {advisory.PRIMARY_TRANSLATOR})

    def test_every_language_is_offered_somewhere(self):
        offered = {lang for langs in COUNTRY_LANGUAGES.values() for lang in langs}
        self.assertEqual(offered | {Language.ENGLISH}, set(Language))

    def test_country_codes_are_iso_alpha2(self):
        for code in COUNTRY_LANGUAGES:
            self.assertRegex(code, r"^[a-z]{2}$")

    def test_basins_offer_only_served_languages(self):
        data = json.loads((REPO / "backend/app/data/basins.json").read_text())
        basins = data if isinstance(data, list) else data["basins"]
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
        self.assertEqual(primary, {lang.value for lang in advisory.PRIMARY_MODEL_ONLY})

    def test_retired_languages_match(self):
        retired = {c for c, o in self.outcomes().items() if o == "Retired"}
        self.assertEqual(retired, set(RETIRED_LANGUAGES))


class ClientsAgree(unittest.TestCase):
    """The web app, the text-only pages and the Android app list the same languages."""

    def test_web_languages_match(self):
        source = (REPO / "frontend/src/lib/constants.js").read_text()
        for name in ("LANGUAGE_LABELS", "LANGUAGE_NATIVE"):
            with self.subTest(table=name):
                block = source[source.index(f"export const {name}"):]
                block = block[: block.index("};")]
                self.assertEqual(sorted(re.findall(r"^\s+(\w+):", block, re.M)), CODES)

    def test_web_right_to_left_set_matches(self):
        source = (REPO / "frontend/src/lib/constants.js").read_text()
        rtl = re.search(r"RTL_LANGUAGES = new Set\(\[([^\]]*)\]", source).group(1)
        expected = sorted(
            lang.value for lang in Language if advisory.scripts_for(lang) == frozenset({"arabic"})
        )
        self.assertEqual(sorted(re.findall(r"'(\w+)'", rtl)), expected)

    def test_android_languages_match(self):
        source = (REPO / "mobile/lib/models/user_prefs.dart").read_text()
        block = source[source.index("const kLanguageOptions"):]
        block = block[: block.index("];")]
        self.assertEqual(sorted(re.findall(r"LanguageOption\('(\w+)'", block)), CODES)

        retired = source[source.index("const kRetiredLanguages"):]
        retired = retired[: retired.index("};")]
        self.assertEqual(dict(re.findall(r"'(\w+)': '(\w+)'", retired)), RETIRED_LANGUAGES)

    def test_android_basins_match_the_backend(self):
        data = json.loads((REPO / "backend/app/data/basins.json").read_text())
        basins = data if isinstance(data, list) else data["basins"]
        source = (REPO / "mobile/lib/models/user_prefs.dart").read_text()
        for basin in basins:
            with self.subTest(basin=basin["id"]):
                row = re.search(rf"'{basin['id']}': \[([^\]]*)\]", source)
                self.assertIsNotNone(row, "basin missing from kBasinLanguages")
                self.assertEqual(re.findall(r"'(\w+)'", row.group(1)), basin["languages"])

    def test_android_read_aloud_knows_every_language(self):
        source = (REPO / "mobile/lib/ui/widgets/listen_button.dart").read_text()
        block = source[source.index("const _locales"):]
        block = block[: block.index("};")]
        self.assertEqual(sorted(re.findall(r"^\s+'(\w+)':", block, re.M)), CODES)


if __name__ == "__main__":
    unittest.main()
