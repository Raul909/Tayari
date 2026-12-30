"""
A short spoken headline for a basin advisory, in English and Arabic (Groq's Orpheus voices).

In any other language `requires_recording` asks for a person to record it: a robot speaking the
wrong language is worse than no voice. Hazard advice is read aloud by Tayari's own voice
service instead (services/speech.py).
"""

import asyncio
import hashlib
import logging
import re

import requests

from app.config import settings
from app.models.schemas import Advisory, Language
from app.paths import AUDIO

logger = logging.getLogger(__name__)

# The model and the voice for each language.
GROQ_TTS_MODELS = {
    Language.ENGLISH: ("canopylabs/orpheus-v1-english", "austin"),
    Language.ARABIC: ("canopylabs/orpheus-arabic-saudi", "abdullah"),
}

GROQ_TTS_URL = "https://api.groq.com/openai/v1/audio/speech"
_TIMEOUT_SECONDS = 30
_MAX_TTS_CHARS = 195  # Orpheus refuses more than 200


async def attach_voice_note(advisory: Advisory) -> Advisory:
    """Sets the address of the voice note, or asks for a recording when there is none."""
    advisory.voice_note_url = await _voice_note_url(advisory)
    advisory.requires_recording = advisory.voice_note_url is None
    return advisory


async def _voice_note_url(advisory: Advisory) -> str | None:
    voice = GROQ_TTS_MODELS.get(advisory.language)
    if voice is None or not settings.groq_api_key:
        return None

    text = _headline(advisory)
    # Named after its words, so the same advice is never paid for twice.
    digest = hashlib.sha1(f"{advisory.language}|{text}".encode("utf-8")).hexdigest()[:20]
    path = AUDIO / f"voice_{digest}.wav"
    try:
        if not path.exists():
            audio = await asyncio.to_thread(_call_groq_tts, *voice, text)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(audio)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"TTS generation failed, will require manual recording: {e}")
        return None
    return f"/static/audio/{path.name}"


def _headline(advisory: Advisory) -> str:
    """The title, and as many sentences of the body as Orpheus takes."""
    text = advisory.title.rstrip(".!؟?")
    for sentence in re.split(r"(?<=[.!؟?])\s+", advisory.body):
        sentence = sentence.strip().rstrip(".!؟?")
        if not sentence:
            continue
        longer = f"{text}. {sentence}"
        if len(longer) > _MAX_TTS_CHARS - 1:
            break
        text = longer
    return f"{text}."[:_MAX_TTS_CHARS]


def _call_groq_tts(model: str, voice: str, text: str) -> bytes:
    response = requests.post(
        GROQ_TTS_URL,
        headers={
            "Authorization": f"Bearer {settings.groq_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "voice": voice,
            "input": text[:_MAX_TTS_CHARS],
            "response_format": "wav",
        },
        timeout=_TIMEOUT_SECONDS,
    )
    if response.status_code != 200:
        raise RuntimeError(
            f"Groq TTS returned {response.status_code}: {response.text[:200]}"
        )
    return response.content
