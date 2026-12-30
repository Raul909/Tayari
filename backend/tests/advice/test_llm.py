"""Which models are asked, and in what order."""

import unittest
from types import SimpleNamespace
from unittest import mock

from app.advice import llm
from app.config import settings


class FakeGroq:
    """Answers "ok", except from the models named as failing."""

    def __init__(self, *failing):
        self.failing, self.tried = failing, []
        self.chat = SimpleNamespace(completions=self)

    def create(self, **kwargs):
        self.tried.append(kwargs["model"])
        if kwargs["model"] in self.failing:
            raise RuntimeError("rate limited")
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))])


@mock.patch.object(settings, "groq_model", "primary")
@mock.patch.object(settings, "groq_fallback_models", "second,third")
class ModelsInOrder(unittest.IsolatedAsyncioTestCase):
    async def complete(self, groq, only=None):
        with mock.patch.object(llm, "client", lambda: groq):
            return await llm.complete(
                [{"role": "user", "content": "x"}], max_tokens=5, temperature=0, only=only
            )

    async def test_a_busy_primary_falls_through_to_the_next_model(self):
        groq = FakeGroq("primary")
        self.assertEqual(await self.complete(groq), "ok")
        self.assertEqual(groq.tried, ["primary", "second"])

    async def test_a_limited_call_never_tries_another_model(self):
        groq = FakeGroq("primary")
        with self.assertRaises(RuntimeError):
            await self.complete(groq, only={"primary"})
        self.assertEqual(groq.tried, ["primary"])

    async def test_limits_keep_the_order_and_skip_the_rest(self):
        groq = FakeGroq("primary", "second")
        with self.assertRaises(RuntimeError):
            await self.complete(groq, only={"second", "primary"})
        self.assertEqual(groq.tried, ["primary", "second"])
        groq = FakeGroq("primary")
        self.assertEqual(await self.complete(groq, only={"primary", "third"}), "ok")
        self.assertEqual(groq.tried, ["primary", "third"])
