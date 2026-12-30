"""
Advice read aloud, in the accent of the place it is about.

The words come from the advisory and the sound from Tayari's voice service
(`voice/` in this repository), an open model on our own server. This module
decides which voice suits a place, hands clients a list of clips, and keeps
every clip it has made: a step like "Turn off the electricity" is spoken once
and then reused for everyone it applies to.

Clients ask for a clip by the id of an advisory, never by sending text, so the
endpoint cannot be used to make our server say something Tayari did not write.
Everything here is optional. With no voice service, or none for a language, the
apps use the phone's own voices as they always have.
"""

import asyncio
import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Optional

import httpx

from app.config import settings
from app.hazards.cache import coalesce
from app.models.hazards import HazardAdvisory
from app.services import snapshots

logger = logging.getLogger(__name__)

AUDIO_DIR = Path(__file__).resolve().parents[2] / "static" / "audio" / "speech"

# Change when a voice or the way text is read changes, so old clips are remade.
VERSION = 2

# For each language, the voice for a country and, under "", for anywhere else.
# None leaves it to the phone, whose voice there is closer to home than ours.
# A voice is listed only once it has been tested: see docs/voices.md.
VOICES: dict[str, dict[str, Optional[str]]] = {
    "ar": {"": "ar-001"},
    "bn": {"bd": "bn-BD", "": "bn-IN"},
    "en": {
        **dict.fromkeys(("us", "ca", "pr", "ph"), "en-US"),
        **dict.fromkeys(("au", "nz"), "en-AU"),
        **dict.fromkeys(("in", "pk", "bd", "np", "lk", "bt"), "en-IN"),
        **dict.fromkeys(("ng", "gh"), "en-NG"),
        **dict.fromkeys(("za", "na", "bw", "zw", "ls", "sz"), "en-ZA"),
        "": "en-GB",
    },
    "es": {
        **dict.fromkeys(("ar", "uy"), "es-AR"),
        **dict.fromkeys(("pe", "bo"), "es-PE"),
        **dict.fromkeys(("pr", "do", "cu"), "es-PR"),
        "cl": "es-CL", "co": "es-CO", "ve": "es-VE",
        "es": None, "gq": None, "": "es-419",
    },
    "fa": {"": "fa-IR"},
    "fr": {"ca": None, "": "fr-FR"},
    "hi": {"": "hi-IN"},
    "id": {"": "id-ID"},
    "ja": {"": "ja-JP"},
    "pt": {"br": "pt-BR", "": None},
    "th": {"": "th-TH"},
    "tr": {"": "tr-TR"},
    "ur": {"": "ur-PK"},
    "vi": {"": "vi-VN"},
    "zh": {"": "zh-CN"},
}

MAX_LINE = 600
KEEP_DAYS = 30
KEEP_BYTES = 400 * 1024 * 1024
LISTENER_CHECK_SECONDS = 0.5

_listening = 0  # clips someone is waiting for right now
_opened: Optional[dict] = None  # the advice opened last, if not yet prepared
_preparing: Optional[asyncio.Future] = None


class SpeechUnavailable(Exception):
    """The voice service is off, busy or unreachable."""


def voice_for(language: str, country_code: Optional[str]) -> Optional[str]:
    """The tested voice for a language as spoken in a country, or None."""
    voices = VOICES.get(language, {})
    return voices.get((country_code or "").lower(), voices.get(""))


def lines_of(advisory: HazardAdvisory) -> list[str]:
    """
    The advisory as short lines: the title, each sentence, each step. Short
    lines start playing sooner, and the steps are the same in many advisories.
    """
    lines: list[str] = []
    for text in [advisory.title, advisory.body, *advisory.actions]:
        # A full stop ends a sentence only before a space, so "5.8" stays whole.
        for sentence in re.split(r"(?<=[.!?।॥۔؟])\s+|(?<=[。！？])", text or ""):
            sentence = " ".join(sentence.split())
            while len(sentence) > MAX_LINE:
                cut = sentence.rfind(" ", 0, MAX_LINE)
                cut = cut if cut > 0 else MAX_LINE
                lines.append(sentence[:cut])
                sentence = sentence[cut:].strip()
            if any(c.isalnum() for c in sentence):
                lines.append(sentence)
    return lines


def _digest(*parts) -> str:
    return hashlib.sha256(json.dumps([VERSION, *parts], ensure_ascii=False).encode()).hexdigest()[:32]


def offer(advisory: HazardAdvisory, country_code: Optional[str]) -> Optional[dict]:
    """What a client needs to play this advisory: the accent and the clips, in order."""
    language = advisory.language.value
    voice = voice_for(language, country_code) if settings.voice_url else None
    lines = lines_of(advisory) if voice else []
    if not lines:
        return None
    speech_id = _digest(voice, lines)
    # Kept in the database so a clip can still be made after a restart.
    snapshots.save(
        f"speech:{speech_id}", "speech",
        json.dumps({"voice": voice, "lines": lines}, ensure_ascii=False), min_interval=86400,
    )
    return {
        "locale": voice,
        # The words too, so a phone that loses its connection halfway can carry
        # on from the same line in its own voice.
        "clips": [{"text": line, "url": f"/api/speech/{speech_id}/{n}.mp3"} for n, line in enumerate(lines)],
    }


async def clip(speech_id: str, number: int) -> Optional[bytes]:
    """One line as an MP3, from disk or newly spoken. None if there is no such line."""
    stored = await snapshots.load(f"speech:{speech_id}")
    if stored is None:
        return None
    speech = json.loads(stored[0])
    if number >= len(speech["lines"]):
        return None
    global _listening
    _listening += 1
    try:
        return await _audio(speech["voice"], speech["lines"][number])
    finally:
        _listening -= 1


async def _audio(voice: str, line: str) -> bytes:
    path = AUDIO_DIR / f"{_digest(voice, line)}.mp3"
    try:
        audio = await asyncio.to_thread(path.read_bytes)
        os.utime(path)  # still wanted: see prune()
        return audio
    except OSError:
        return await coalesce(f"speech:{path.name}", lambda: _speak(voice, line, path))


def prepare(offered: Optional[dict]) -> None:
    """
    Start speaking the advice as soon as it is opened. Our server speaks about
    as fast as people listen, so by the time someone has read it, or pressed
    Listen, the lines keep ahead of them.

    One line at a time, and only for the advice opened last: people often open
    it in English and then switch to their own language.
    """
    global _opened, _preparing
    if not offered:
        return
    _opened = offered
    if _preparing is None or _preparing.done():
        _preparing = asyncio.ensure_future(_prepare())


async def _prepare() -> None:
    global _opened
    while _opened:
        offered, _opened = _opened, None
        for line in offered["clips"]:
            # Someone who has pressed Listen comes first. If it is this advice
            # they are hearing, this then goes on with the lines after theirs.
            while _listening and not _opened:
                await asyncio.sleep(LISTENER_CHECK_SECONDS)
            if _opened:
                break
            try:
                await _audio(offered["locale"], line["text"])
            except SpeechUnavailable:
                break  # already logged; the listener's phone will read it


async def _speak(voice: str, line: str, path: Path) -> bytes:
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(45, connect=3)) as client:
            response = await client.post(f"{settings.voice_url.rstrip('/')}/speak", json={"text": line, "voice": voice})
            response.raise_for_status()
    except httpx.HTTPError as e:
        logger.warning(f"Voice service failed for {voice} ({type(e).__name__}: {e})")
        raise SpeechUnavailable from e
    await asyncio.to_thread(_store, path, response.content)
    return response.content


def _store(path: Path, audio: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Written aside and renamed, so a reader never meets half a clip.
        partial = path.with_suffix(f".{os.getpid()}.part")
        partial.write_bytes(audio)
        partial.replace(path)
    except OSError as e:
        logger.warning(f"Could not keep a clip ({type(e).__name__}: {e})")


def prune() -> int:
    """Delete clips nobody has played in a month, and the oldest if they outgrow their space."""
    if not AUDIO_DIR.is_dir():
        return 0
    files = sorted(((p.stat(), p) for p in AUDIO_DIR.iterdir() if p.is_file()), key=lambda f: -f[0].st_mtime)
    oldest = time.time() - KEEP_DAYS * 86400
    total = removed = 0
    for info, path in files:
        total += info.st_size
        if info.st_mtime < oldest or total > KEEP_BYTES:
            path.unlink(missing_ok=True)
            removed += 1
    return removed


async def health() -> dict:
    """The voice service's own report, or why there is none."""
    if not settings.voice_url:
        return {"status": "off", "error": "VOICE_URL is not set"}
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            report = (await client.get(f"{settings.voice_url.rstrip('/')}/health")).json()
        return {k: report.get(k) for k in ("status", "error", "waiting", "times_real_time", "commit")}
    except (httpx.HTTPError, ValueError) as e:
        return {"status": "unreachable", "error": type(e).__name__}
