"""
One way to call the language model, used by every feature that writes text
(advisories, translations, the assistant, the basin chat).

Groq retires models without much notice — `llama-3.3-70b-versatile`, which
Tayari was written against, disappeared and every advisory silently fell back
to templates. So this module:

  - keeps each model family's call details in one place (reasoning models get
    headroom and a low reasoning effort);
  - tries a short list of models in order, so a retired, rate-limited or
    overloaded model costs a fallback rather than the feature;
  - stops at once on a rejected key (no model will accept it) and says so
    loudly in the log, which is the one failure a person has to fix;
  - remembers the last outcome for `/health/ai`.

Callers still wrap it: when every model fails they use the human-written
advisories, so a warning always goes out.
"""

from collections.abc import Collection
import logging
import time
from functools import lru_cache

from app.config import settings

logger = logging.getLogger(__name__)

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

# What happened on the most recent call, for /health/ai.
status: dict = {"ok": None, "model": None, "error": None, "at": None}


class KeyRejected(RuntimeError):
    """The Groq key was refused. No model will work until it is replaced."""


@lru_cache(maxsize=1)
def client():
    """A shared Groq client with a firm timeout and one quick retry per model."""
    from groq import Groq

    return Groq(api_key=settings.groq_api_key, timeout=25.0, max_retries=1)


def models() -> list[str]:
    """The configured model first, then the fallbacks, without duplicates."""
    chain = [settings.groq_model] + [
        m.strip() for m in settings.groq_fallback_models.split(",") if m.strip()
    ]
    return list(dict.fromkeys(chain))


def clean(text: str) -> str:
    """Plain text: no markdown emphasis, no SMS-unfriendly spacing characters."""
    return (text or "").translate(_PLAIN).replace("**", "").strip()


def _kwargs(model: str, messages: list[dict], max_tokens: int, temperature: float) -> dict:
    kwargs: dict = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if model.startswith("openai/gpt-oss"):
        # Reasoning tokens count against max_tokens; give them room.
        kwargs["max_tokens"] = max_tokens + 768
        kwargs["extra_body"] = {"reasoning_effort": settings.groq_reasoning_effort}
    elif model.startswith("qwen/qwen3"):
        kwargs["extra_body"] = {"reasoning_effort": "none"}
    return kwargs


def complete(
    groq_client, messages: list[dict], *, max_tokens: int, temperature: float,
    only: Collection[str] | None = None,
) -> str:
    """
    Run one chat completion and return its text, trying each model in turn.
    Blocking — call it through `asyncio.to_thread`. Raises when every model
    fails (callers fall back to human-written text). With `only`, just those
    models are tried, in chain order: for work only some models are known to
    do safely, such as translating into a given language.
    """
    from groq import AuthenticationError, PermissionDeniedError

    groq_client = groq_client or client()
    last_error: Exception | None = None
    chain = [m for m in models() if only is None or m in only]
    for model in chain:
        try:
            response = groq_client.chat.completions.create(
                **_kwargs(model, messages, max_tokens, temperature)
            )
            text = clean(response.choices[0].message.content or "")
            if not text:
                raise ValueError("empty response")
            if model != settings.groq_model:
                logger.warning(f"LLM: answered by fallback model {model}")
            status.update(ok=True, model=model, error=None, at=time.time())
            return text
        except (AuthenticationError, PermissionDeniedError) as e:
            status.update(ok=False, model=model, error="key rejected", at=time.time())
            logger.error(
                "LLM: Groq rejected the API key (%s). Set a valid GROQ_API_KEY; "
                "until then advisories use the built-in text.", type(e).__name__,
            )
            raise KeyRejected(str(e)) from e
        except Exception as e:  # noqa: BLE001 — try the next model
            last_error = e
            logger.warning(f"LLM: {model} failed ({type(e).__name__}: {str(e)[:160]})")
    status.update(ok=False, model=None, error=type(last_error).__name__ if last_error else "no model", at=time.time())
    raise RuntimeError(f"every model failed; last: {last_error!r}")
