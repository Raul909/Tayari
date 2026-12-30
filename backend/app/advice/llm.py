"""
The one way to call the language model (Groq), used by everything that writes text.

Groq retires models without much notice, so this tries a short list in order: a model that is
gone, busy or over its limit costs a fallback and not the feature. A refused key stops at once,
because no model will take it and only a person can fix it. When all of them fail it raises,
and the caller uses text written by hand, so a warning always goes out.
"""

import asyncio
import logging
import time
from collections.abc import Collection
from functools import lru_cache

from groq import AuthenticationError, Groq, PermissionDeniedError

from app.config import settings

logger = logging.getLogger(__name__)

# Characters these models like and an SMS does not: a single one of them cuts each part of the
# message from 160 characters to 70.
_PLAIN = str.maketrans({
    "\u2010": "-",   # hyphen
    "\u2011": "-",   # non-breaking hyphen
    "\u00a0": " ",   # no-break space
    "\u202f": " ",   # narrow no-break space
    "\u2009": " ",   # thin space
    "\u200b": "",    # zero-width space
})

# How the last call went, for /health/ai.
status: dict = {"ok": None, "model": None, "error": None, "at": None}


class KeyRejected(RuntimeError):
    """The Groq key was refused. No model will work until it is replaced."""


@lru_cache(maxsize=1)
def client():
    return Groq(api_key=settings.groq_api_key, timeout=25.0, max_retries=1)


def models() -> list[str]:
    """The models to try, in order."""
    chain = [settings.groq_model] + [
        m.strip() for m in settings.groq_fallback_models.split(",") if m.strip()
    ]
    return list(dict.fromkeys(chain))


def clean(text: str) -> str:
    """Plain text: no markdown, and none of the characters that make an SMS expensive."""
    return (text or "").translate(_PLAIN).replace("**", "").strip()


def _kwargs(model: str, messages: list[dict], max_tokens: int, temperature: float) -> dict:
    kwargs: dict = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if model.startswith("openai/gpt-oss"):
        # What the model thinks counts against the limit too, so leave room for it.
        kwargs["max_tokens"] = max_tokens + 768
        kwargs["extra_body"] = {"reasoning_effort": settings.groq_reasoning_effort}
    elif model.startswith("qwen/qwen3"):
        kwargs["extra_body"] = {"reasoning_effort": "none"}
    return kwargs


async def complete(
    messages: list[dict], *, max_tokens: int, temperature: float,
    only: Collection[str] | None = None,
) -> str:
    """
    The model's answer to a chat. Raises when every model fails.

    `only` limits the models that may answer, for work that just some of them do safely, such
    as translating into a given language.
    """
    return await asyncio.to_thread(_complete, messages, max_tokens, temperature, only)


def _complete(
    messages: list[dict], max_tokens: int, temperature: float, only: Collection[str] | None,
) -> str:
    groq = client()
    last_error: Exception | None = None
    for model in models():
        if only is not None and model not in only:
            continue
        try:
            response = groq.chat.completions.create(
                **_kwargs(model, messages, max_tokens, temperature)
            )
            text = clean(response.choices[0].message.content or "")
            if not text:
                raise ValueError("empty response")
        except (AuthenticationError, PermissionDeniedError) as e:
            _record(ok=False, model=model, error="key rejected")
            logger.error(
                "LLM: Groq rejected the API key (%s). Set a valid GROQ_API_KEY; "
                "until then advisories use the built-in text.", type(e).__name__,
            )
            raise KeyRejected(str(e)) from e
        except Exception as e:  # noqa: BLE001
            last_error = e
            logger.warning(f"LLM: {model} failed ({type(e).__name__}: {str(e)[:160]})")
            continue
        if model != settings.groq_model:
            logger.warning(f"LLM: answered by fallback model {model}")
        _record(ok=True, model=model, error=None)
        return text
    _record(ok=False, model=None, error=type(last_error).__name__ if last_error else "no model")
    raise RuntimeError(f"every model failed; last: {last_error!r}")


def _record(ok: bool, model: str | None, error: str | None) -> None:
    status.update(ok=ok, model=model, error=error, at=time.time())
