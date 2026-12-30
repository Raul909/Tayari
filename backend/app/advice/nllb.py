"""
Translation by NLLB-200, Meta's model for languages with little written text (Hugging Face).

Off unless a Hugging Face token is set, and production has none. It has not been through the
accuracy evaluation: run scripts/eval_translations.py against it before turning it on, so that
nobody reads a language no one has checked. When it is on, basin advice in these languages goes
here first, and to the usual translator when it fails.
"""

import asyncio
import os

import requests

from app.advice import blocks
from app.config import settings
from app.models.schemas import Language

NLLB_MODEL = os.getenv("HF_NLLB_MODEL", "facebook/nllb-200-distilled-600M")
HF_ROUTER_URL = f"https://router.huggingface.co/hf-inference/models/{NLLB_MODEL}"

# The languages sent to NLLB, under its own names for them.
NLLB_LANG_CODES = {
    Language.SOMALI: "som_Latn",
    Language.SWAHILI: "swh_Latn",
    Language.ARABIC: "arb_Arab",
}

SRC_LANG = "eng_Latn"
# Short, because there is another translator to turn to.
_TIMEOUT_SECONDS = 8


def _token() -> str | None:
    return os.environ.get("HF_API_TOKEN") or os.environ.get("HF_TOKEN") or settings.hf_api_token


def supports(language: Language) -> bool:
    """Whether it knows this language, and a token is set."""
    return language in NLLB_LANG_CODES and bool(_token())


async def translate(english: str, language: Language) -> str:
    """
    A whole advisory. Each part goes on its own, because NLLB translates sentences and would
    mangle the labels. Raises on any failure.
    """
    title, body, actions = blocks.split(english)
    if not title and not body:
        raise RuntimeError("Could not parse English advisory for NLLB translation")
    title, body, *actions = await asyncio.to_thread(
        _call_nllb, [title, body, *actions], NLLB_LANG_CODES[language]
    )
    return blocks.join(title, body, actions)


def _call_nllb(texts: list[str], tgt_lang: str) -> list[str]:
    """The translation of each text, in the same order."""
    headers = {
        "Authorization": f"Bearer {_token()}",
        "Content-Type": "application/json",
    }
    payload = {
        "inputs": texts,
        "parameters": {"src_lang": SRC_LANG, "tgt_lang": tgt_lang},
    }
    resp = requests.post(
        HF_ROUTER_URL, headers=headers, json=payload, timeout=_TIMEOUT_SECONDS
    )
    if resp.status_code != 200:
        raise RuntimeError(f"HF NLLB returned {resp.status_code}: {resp.text[:200]}")

    data = resp.json()
    if isinstance(data, dict):
        data = [data]

    out: list[str] = []
    for item in data:
        # Some providers wrap each result in a list of its own.
        if isinstance(item, list) and item:
            item = item[0]
        if isinstance(item, dict) and "translation_text" in item:
            out.append(item["translation_text"].strip())
        else:
            raise RuntimeError(f"Unexpected NLLB response item: {str(item)[:120]}")

    if len(out) != len(texts):
        raise RuntimeError(f"NLLB returned {len(out)} items for {len(texts)} inputs")
    return out
