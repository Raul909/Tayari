"""
Occupations: every reader Tayari writes for gets a description the model can
write to, and human-written fallback actions that meet the same bar as the
rest of the safety text.
"""

import re
import unittest
from pathlib import Path

from app.hazards.actions import ROLE_ACTIONS, actions_for
from app.models.hazards import HazardType
from app.models.schemas import RiskLevel, UserRole
from app.services.advisory import ROLE_DESCRIPTIONS

REPO = Path(__file__).resolve().parents[2]

# Phrases that tell a person nothing they can do (see hazards/actions.py).
BANNED = ("stay informed", "be prepared", "monitor the situation", "stay tuned", "remain vigilant")


class RoleDescriptions(unittest.TestCase):
    def test_every_role_is_described(self):
        self.assertEqual(set(ROLE_DESCRIPTIONS), set(UserRole))

    def test_descriptions_fit_every_hazard(self):
        # Shared by earthquakes, heat and the assistant: a description that
        # places the reader on a floodplain writes the wrong advice.
        for role, text in ROLE_DESCRIPTIONS.items():
            with self.subTest(role=role):
                self.assertNotRegex(text.lower(), r"near the river|floodplain")


class FallbackActions(unittest.TestCase):
    def test_every_hazard_level_and_role_gets_usable_actions(self):
        for hazard in HazardType:
            for level in RiskLevel:
                for role in UserRole:
                    with self.subTest(hazard=hazard, level=level, role=role):
                        actions = actions_for(hazard, level, role)
                        self.assertGreaterEqual(len(actions), 3)
                        self.assertLessEqual(len(actions), 6)
                        self.assertEqual(len(actions), len(set(actions)))

    def test_role_actions_meet_the_safety_text_bar(self):
        for (hazard, role), text in ROLE_ACTIONS.items():
            with self.subTest(hazard=hazard, role=role):
                self.assertTrue(text[0].isupper(), "starts with a capitalised verb")
                self.assertFalse(text.endswith("."), "matches the house style: no full stop")
                self.assertFalse(any(b in text.lower() for b in BANNED))
                self.assertLess(len(text), 180, "fits on a phone screen and in an SMS")

    def test_the_role_action_comes_second(self):
        # After the single most urgent generic action, above the rest.
        actions = actions_for(HazardType.CYCLONE, RiskLevel.HIGH, UserRole.FISHER)
        self.assertEqual(actions[1], ROLE_ACTIONS[(HazardType.CYCLONE, UserRole.FISHER)])

    def test_new_occupations_have_their_own_advice(self):
        for role in (UserRole.FISHER, UserRole.OUTDOOR_WORKER, UserRole.DRIVER, UserRole.TRADER,
                     UserRole.HEALTH_WORKER, UserRole.CAREGIVER, UserRole.TRAVELLER):
            with self.subTest(role=role):
                self.assertGreaterEqual(sum(1 for (_, r) in ROLE_ACTIONS if r == role), 4)


class ClientsAgree(unittest.TestCase):
    """The web app, the text-only pages and the Android app offer the same roles."""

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


if __name__ == "__main__":
    unittest.main()
