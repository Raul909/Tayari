"""
The web app and the Android app list the same languages, roles and basins as the API. These read
the source of the apps, so they need the whole repository.
"""

import json
import re
import unittest
from pathlib import Path

from app.advice.scripts import scripts_for
from app.models.schemas import RETIRED_LANGUAGES, Language, UserRole

REPO = Path(__file__).resolve().parents[2]
CODES = sorted(lang.value for lang in Language)


class LanguagesAgree(unittest.TestCase):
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
            lang.value for lang in Language if scripts_for(lang) == frozenset({"arabic"})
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
        basins = json.loads((REPO / "backend/app/data/basins.json").read_text())["basins"]
        source = (REPO / "mobile/lib/models/user_prefs.dart").read_text()
        for basin in basins:
            with self.subTest(basin=basin["id"]):
                row = re.search(rf"'{basin['id']}': \[([^\]]*)\]", source)
                self.assertIsNotNone(row, "basin missing from kBasinLanguages")
                self.assertEqual(re.findall(r"'(\w+)'", row.group(1)), basin["languages"])


class RolesAgree(unittest.TestCase):
    def backend_values(self):
        return [r.value for r in UserRole]

    def test_web_roles_match(self):
        source = (REPO / "frontend/src/lib/constants.js").read_text()
        block = source[source.index("export const ROLES"):]
        block = block[: block.index("];")]
        self.assertEqual(sorted(re.findall(r"value: '(\w+)'", block)), sorted(self.backend_values()))

    def test_android_roles_match(self):
        source = (REPO / "mobile/lib/models/user_prefs.dart").read_text()
        self.assertEqual(sorted(re.findall(r"RoleOption\('(\w+)'", source)), sorted(self.backend_values()))
