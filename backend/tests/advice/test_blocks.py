"""Reading the plain-text form that the model writes an advisory in."""

import unittest

from app.advice import blocks


class Split(unittest.TestCase):
    def test_what_is_joined_comes_apart_again(self):
        parts = ("River rising", "It floods in 2 days.", ["Move grain today", "Fill water cans"])
        self.assertEqual(blocks.split(blocks.join(*parts)), parts)

    def test_a_body_on_several_lines_is_one_paragraph(self):
        _, body, actions = blocks.split("BODY: The river is high.\nIt is still rising.\nACTIONS:\n- Go")
        self.assertEqual(body, "The river is high. It is still rising.")
        self.assertEqual(actions, ["Go"])

    def test_missing_parts_are_empty(self):
        self.assertEqual(blocks.split("Sorry, I cannot help with that."), ("", "", []))
