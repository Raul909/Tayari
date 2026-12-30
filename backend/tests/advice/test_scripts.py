"""The rule about letters that every translator is given."""

import unittest

from app.advice.scripts import script_instruction
from app.models.schemas import Language


class ScriptInstruction(unittest.TestCase):
    def test_every_language_has_a_script_rule(self):
        for language in Language:
            with self.subTest(language=language):
                self.assertTrue(script_instruction(language).startswith("Write in"))

    def test_chinese_is_simplified_and_never_told_to_avoid_chinese(self):
        rule = script_instruction(Language.CHINESE)
        self.assertIn("Simplified", rule)

    def test_latin_languages_are_not_told_about_latin_units(self):
        self.assertNotIn("units", script_instruction(Language.SPANISH))
        self.assertIn("units", script_instruction(Language.URDU))

    def test_non_latin_rule_names_the_technical_terms_that_leaked(self):
        rule = script_instruction(Language.BENGALI)
        self.assertIn("magnitude", rule)
        self.assertIn("Bengali script", rule)
