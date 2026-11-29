"""
One way to call the language model, used by every feature that writes text
(advisories, translations, the assistant, the basin chat).

Groq retires models without much notice — `llama-3.3-70b-versatile`, which
Tayari was written against, is gone — and the models that replaced it are
reasoning models (gpt-oss, Qwen 3) with their own parameters. Keeping the
model-specific details here means a change of model is one setting
(`GROQ_MODEL`), not five call sites.
"""

from functools import lru_cache

from app.config import settings

# Characters reasoning models like to emit that cost real money in an SMS:
# any one of them forces the whole message out of the GSM-7 alphabet into
# UCS-2, which cuts a message part from 160 characters to 70.
_PLAIN = str.maketrans({
    "‐": "-",   # hyphen
    "‑": "-",   # non-breaking hyphen
    " ": " ",   # no-break space
    " ": " ",   # narrow no-break space
    " ": " ",   # thin space
    "​": "",    # zero-width space
})


@lru_cache(maxsize=1)
def client():
    """A shared Groq client (it holds a connection pool; one is plenty)."""
    from groq import Groq

    return Groq(api_key=settings.groq_api_key)


def clean(text: str) -> str:
    """Plain text: no markdown emphasis, no SMS-unfriendly spacing characters."""
    return (text or "").translate(_PLAIN).replace("**", "").strip()


def complete(groq_client, messages: list[dict], *, max_tokens: int, temperature: float) -> str:
    """
    Run one chat completion and return its text. Blocking — call it through
    `asyncio.to_thread`.

    `max_tokens` is the budget for the answer itself. Reasoning models spend
    tokens thinking before they answer, so they get headroom on top, and are
    asked to think briefly: these are short, well-specified writing tasks.
    """
    model = settings.groq_model
    kwargs: dict = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if model.startswith("openai/gpt-oss"):
        kwargs["max_tokens"] = max_tokens + 768
        kwargs["extra_body"] = {"reasoning_effort": settings.groq_reasoning_effort}
    elif model.startswith("qwen/qwen3"):
        kwargs["extra_body"] = {"reasoning_effort": "none"}
    response = (groq_client or client()).chat.completions.create(**kwargs)
    return clean(response.choices[0].message.content or "")
