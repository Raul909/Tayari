"""A language model that says what a test tells it to, so that no test needs a key or a network."""

from app.advice.languages import FALLBACK_TRANSLATOR, PRIMARY_TRANSLATOR

PRIMARY = frozenset({PRIMARY_TRANSLATOR})
BOTH = frozenset({PRIMARY_TRANSLATOR, FALLBACK_TRANSLATOR})

ENGLISH = """TITLE: Cyclone expected to reach Khulna within 2 days
BODY: A strong cyclone is forecast to reach the Khulna coast within 2 days, with winds near 120 km/h and a storm surge.
ACTIONS:
- Bring boats ashore and tie them down above the surge line.
- Fill containers with drinking water today.
- Do not go out on the water until the warning ends."""


class ScriptedModel:
    """
    Stands in for llm.complete: gives these replies in order, and remembers each prompt and
    which models the call was limited to (None is all of them).

    primary_down: the main model is busy, so a call limited to it fails.
    translators_down: both measured translators are busy, so every limited call fails.
    """

    def __init__(self, *replies, primary_down=False, translators_down=False):
        self.replies = list(replies)
        self.prompts: list[str] = []
        self.only: list[frozenset | None] = []
        self.primary_down = primary_down
        self.translators_down = translators_down

    async def __call__(self, messages, *, max_tokens, temperature, only=None):
        self.prompts.append(messages[-1]["content"])
        self.only.append(frozenset(only) if only is not None else None)
        if only is not None and (self.translators_down or (self.primary_down and set(only) == PRIMARY)):
            raise RuntimeError("every model failed; last: RateLimitError")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
