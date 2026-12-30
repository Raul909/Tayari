"""The speech model: one line of advice in, an MP3 out."""

import io
import logging
import os
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from accents import ACCENTS, Accent
from spoken import spoken

logger = logging.getLogger("voice")

VOICE_DIR = Path(__file__).parent / "voices"

# Heard after each line, as a person would breathe.
PAUSE_SECONDS = 0.35
# Nobody reads this many letters a second. Our quickest voice, the French one,
# says 23, so a clip that seems to is one with words missing.
TOO_MANY_LETTERS_PER_SECOND = 28
# Quieter than this is silence.
AUDIBLE = 0.01


class WordsMissing(Exception):
    """The model skipped some or all of a line, however it was asked."""


class Speaker:
    def __init__(self, model):
        self._model = model
        self._voices = {a.voice: np.load(VOICE_DIR / a.voice) for a in ACCENTS.values() if a.voice.endswith(".npy")}
        self._spoken_seconds = 0.0
        self._busy_seconds = 0.0

    @classmethod
    def load(cls) -> "Speaker":
        from pokka import PokkaTTS  # slow, and not needed by the tests

        started = time.monotonic()
        model = PokkaTTS.from_pretrained("bgub/pokka", variant="pokka", backend="cpu", revision=os.getenv("POKKA_REVISION"))
        logger.info("Voice ready in %.1f s", time.monotonic() - started)
        return cls(model)

    @property
    def times_real_time(self) -> float | None:
        """Above 1, speech is made faster than it is listened to."""
        return round(self._spoken_seconds / self._busy_seconds, 2) if self._busy_seconds else None

    def say(self, text: str, accent: Accent) -> bytes:
        started = time.monotonic()
        wave = self._whole_line(spoken(text, accent.language), accent)
        wave = np.concatenate([wave, np.zeros(int(PAUSE_SECONDS * self._model.SAMPLE_RATE), dtype=np.float32)])
        self._spoken_seconds += len(wave) / self._model.SAMPLE_RATE
        self._busy_seconds += time.monotonic() - started
        return self._mp3(wave)

    def _whole_line(self, words: str, accent: Accent) -> np.ndarray:
        """
        The line as sound, with every word in it.

        The model now and then skips a line, and skips the same one each time it
        is asked. In testing it was a Hindi step about the family's emergency
        plan. Without its last mark, the line was read in full.
        """
        for attempt in (words, words.rstrip(" .!?।॥۔؟。！？")):
            wave, _info = self._model.generate(
                attempt, lang=accent.language, voice=self._voices.get(accent.voice, accent.voice), variety=accent.variety
            )
            if self._audible_seconds(wave) >= len(attempt) / TOO_MANY_LETTERS_PER_SECOND:
                return wave
            logger.warning("Words missing from a line in %s", accent.language)
        raise WordsMissing

    def _audible_seconds(self, wave: np.ndarray) -> float:
        sound = np.flatnonzero(np.abs(wave) > AUDIBLE)
        return (sound[-1] - sound[0]) / self._model.SAMPLE_RATE if len(sound) else 0.0

    def _mp3(self, wave: np.ndarray) -> bytes:
        out = io.BytesIO()
        # About 28 kbit/s: a minute of advice is some 200 KB on a paid connection.
        sf.write(out, np.clip(wave, -1, 1), self._model.SAMPLE_RATE, format="MP3", subtype="MPEG_LAYER_III",
                 compression_level=0.8, bitrate_mode="VARIABLE")
        return out.getvalue()
