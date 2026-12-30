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
import logging
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from accents import ACCENTS
from speaker import Speaker, WordsMissing

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("voice")

# The model needs about this much memory. The server is shared, so with less
# than this free the service stays silent and phones use their own voices.
NEEDED_MB = int(os.getenv("VOICE_NEEDED_MB", "1200"))
# Lines allowed to wait their turn. Beyond this, saying "busy" at once is
# kinder than an answer that arrives after the listener has given up.
MAX_WAITING = int(os.getenv("VOICE_MAX_WAITING", "24"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.speaker, app.state.error, app.state.waiting = None, None, 0
    app.state.turn = asyncio.Lock()
    free = _free_mb()
    if free is not None and free < NEEDED_MB:
        app.state.error = f"only {free} MB of memory free, {NEEDED_MB} needed"
        logger.warning("Voice is off: %s", app.state.error)
    else:
        try:
            app.state.speaker = await asyncio.to_thread(Speaker.load)
        except Exception as e:  # noqa: BLE001 - whatever it is, /health should say so
            app.state.error = f"{type(e).__name__}: {e}"
            logger.exception("The voice model did not load")
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


def _free_mb() -> int | None:
    try:
        return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) // 1024
    except (OSError, TypeError):
        return None  # not Linux


class Line(BaseModel):
    text: str = Field(min_length=1, max_length=700)
    voice: str


@app.get("/health")
async def health():
    speaker = app.state.speaker
    return {
        "status": "ready" if speaker else "off",
        "error": app.state.error,
        "voices": sorted(ACCENTS),
        "waiting": app.state.waiting,
        "memory_free_mb": _free_mb(),
        "times_real_time": speaker.times_real_time if speaker else None,
        "commit": os.getenv("SOURCE_COMMIT", "unknown"),
    }


@app.post("/speak")
async def speak(line: Line):
    state = app.state
    if line.voice not in ACCENTS:
        raise HTTPException(404, f"No voice called {line.voice}")
    if state.speaker is None:
        raise HTTPException(503, state.error or "The voice is not ready")
    if state.waiting >= MAX_WAITING:
        raise HTTPException(503, "The voice is busy", headers={"Retry-After": "10"})
    state.waiting += 1
    try:
        async with state.turn:  # one at a time: two together would both be late
            audio = await asyncio.to_thread(state.speaker.say, line.text, ACCENTS[line.voice])
    except WordsMissing:
        # The listener's phone reads this line instead.
        raise HTTPException(500, "The voice skipped part of this line")
    finally:
        state.waiting -= 1
    return Response(audio, media_type="audio/mpeg")
