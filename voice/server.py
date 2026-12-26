"""
Tayari's voice: a small internal service that reads one line of advice aloud.

It runs Pokka (Apache-2.0), an open text-to-speech model that is light enough
for the CPU of a shared server, and is kept apart from the API on purpose: a
warning must still go out when the voice is busy, restarting or out of memory.
Nothing here is reachable from the internet; only the API calls it.

    POST /speak  {"text": "...", "voice": "bn-BD"}  ->  audio/mpeg
    GET  /health
"""

import asyncio
import io
import logging
import os
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from spoken import spoken

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("voice")

VOICE_DIR = Path(__file__).parent / "voices"

# voice id -> (language, Pokka preset or a file in voices/, variety). The id is
# the accent a listener hears, so it names a place wherever the voice does.
VOICES = {
    "ar-001": ("ar", "ar", "ar-MSA"),  # Modern Standard, as on the news
    "bn-BD": ("bn", "bn-BD.npy", None),
    "bn-IN": ("bn", "bn", None),
    "en-AU": ("en", "en-au-m", "en-AU"),
    "en-GB": ("en", "en-gb-f", "en-GB"),
    "en-US": ("en", "en-us-f", "en-US"),
    "es-419": ("es", "es", None),  # Latin America
    "fa-IR": ("fa", "fa", None),
    "fr-FR": ("fr", "fr", None),
    "hi-IN": ("hi", "hi", None),
    "id-ID": ("id", "id", None),
    "ja-JP": ("ja", "ja-f", None),
    "pt-BR": ("pt", "pt", "pt-BR"),
    "th-TH": ("th", "th", None),
    "tr-TR": ("tr", "tr", None),
    "ur-PK": ("ur", "ur", None),
    "vi-VN": ("vi", "vi", None),
    "zh-CN": ("zh", "zh", None),
}

# The model needs about this much memory. The server is shared, so with less
# than this free the service stays silent and phones use their own voices.
NEEDED_MB = int(os.getenv("VOICE_NEEDED_MB", "1200"))
# Lines allowed to wait their turn. Beyond this, saying "busy" at once is
# kinder than an answer that arrives after the listener has given up.
MAX_WAITING = int(os.getenv("VOICE_MAX_WAITING", "24"))
PAUSE_SECONDS = 0.35

_tts = None
_loaded_voices: dict[str, object] = {}
_error: str | None = None
_turn = asyncio.Lock()
_waiting = 0
_spoken_seconds = 0.0
_busy_seconds = 0.0


def _free_mb() -> int | None:
    try:
        return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) // 1024
    except (OSError, TypeError):
        return None  # not Linux


def _load() -> None:
    global _tts, _error
    free = _free_mb()
    if free is not None and free < NEEDED_MB:
        _error = f"only {free} MB of memory free, {NEEDED_MB} needed"
        logger.warning("Voice is off: %s", _error)
        return
    from pokka import PokkaTTS

    started = time.time()
    tts = PokkaTTS.from_pretrained("bgub/pokka", variant="pokka", backend="cpu", revision=os.getenv("POKKA_REVISION"))
    for name, (_, source, _variety) in VOICES.items():
        _loaded_voices[name] = np.load(VOICE_DIR / source) if source.endswith(".npy") else source
    _tts, _error = tts, None
    logger.info("Voice ready in %.1f s", time.time() - started)


def _say(text: str, voice: str) -> bytes:
    global _spoken_seconds, _busy_seconds
    lang, _, variety = VOICES[voice]
    started = time.time()
    wave, _info = _tts.generate(spoken(text, lang), lang=lang, voice=_loaded_voices[voice], variety=variety)
    wave = np.concatenate([wave, np.zeros(int(PAUSE_SECONDS * _tts.SAMPLE_RATE), dtype=np.float32)])
    out = io.BytesIO()
    # About 28 kbit/s: a minute of advice is some 200 KB on a paid connection.
    sf.write(out, np.clip(wave, -1, 1), _tts.SAMPLE_RATE, format="MP3", subtype="MPEG_LAYER_III",
             compression_level=0.8, bitrate_mode="VARIABLE")
    _spoken_seconds += len(wave) / _tts.SAMPLE_RATE
    _busy_seconds += time.time() - started
    return out.getvalue()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _error
    try:
        await asyncio.to_thread(_load)
    except Exception as e:  # noqa: BLE001
        _error = f"{type(e).__name__}: {e}"
        logger.exception("The voice model did not load")
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class Line(BaseModel):
    text: str = Field(min_length=1, max_length=700)
    voice: str


@app.get("/health")
async def health():
    return {
        "status": "ready" if _tts else "off",
        "error": _error,
        "voices": sorted(VOICES),
        "waiting": _waiting,
        "memory_free_mb": _free_mb(),
        # Above 1, speech is made faster than it is listened to.
        "times_real_time": round(_spoken_seconds / _busy_seconds, 2) if _busy_seconds else None,
        "commit": os.getenv("SOURCE_COMMIT", "unknown"),
    }


@app.post("/speak")
async def speak(line: Line):
    global _waiting
    if line.voice not in VOICES:
        raise HTTPException(404, f"No voice called {line.voice}")
    if _tts is None:
        raise HTTPException(503, _error or "The voice is not ready")
    if _waiting >= MAX_WAITING:
        raise HTTPException(503, "The voice is busy", headers={"Retry-After": "10"})
    _waiting += 1
    try:
        async with _turn:
            audio = await asyncio.to_thread(_say, line.text, line.voice)
    finally:
        _waiting -= 1
    return Response(audio, media_type="audio/mpeg")
