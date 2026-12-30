"""A line of a warning must be read in full or not at all. The model is replaced by a script."""

import io
import unittest

import numpy as np
import soundfile as sf

from accents import ACCENTS
from speaker import VOICE_DIR, Speaker, WordsMissing

LINE = "परिवार की आपातकालीन योजना देखें।"


class Model:
    """Speaks at 15 letters a second, except for the texts it skips."""

    SAMPLE_RATE = 24000

    def __init__(self, *skips):
        self.skips = skips
        self.asked = []

    def generate(self, text, **options):
        self.asked.append((text, options))
        seconds = 0.1 if text in self.skips else len(text) / 15
        return np.full(int(seconds * self.SAMPLE_RATE), 0.3, dtype=np.float32), {}


class Lines(unittest.TestCase):
    def test_a_line_becomes_an_mp3_with_a_pause_after_it(self):
        audio, rate = sf.read(io.BytesIO(Speaker(Model()).say(LINE, ACCENTS["hi-IN"])))
        self.assertEqual(rate, 24000)
        self.assertGreater(len(audio) / rate, len(LINE) / 15 + 0.3)
        self.assertLess(np.abs(audio[-2400:]).max(), 0.01)

    def test_a_skipped_line_is_asked_for_without_its_last_mark(self):
        model = Model(LINE)
        Speaker(model).say(LINE, ACCENTS["hi-IN"])
        self.assertEqual([text for text, _ in model.asked], [LINE, LINE.rstrip("।")])

    def test_a_line_that_cannot_be_read_in_full_is_not_read(self):
        with self.assertRaises(WordsMissing):
            Speaker(Model(LINE, LINE.rstrip("।"))).say(LINE, ACCENTS["hi-IN"])


class Accents(unittest.TestCase):
    def test_every_recording_is_there_and_credited(self):
        credits = (VOICE_DIR / "README.md").read_text(encoding="utf-8")
        recordings = {a.voice for a in ACCENTS.values() if a.voice.endswith(".npy")}
        self.assertEqual(recordings, {p.name for p in VOICE_DIR.glob("*.npy")})
        for name in recordings:
            self.assertIn(name.removesuffix(".npy"), credits)

    def test_an_accent_is_of_the_language_it_is_named_after(self):
        for name, accent in ACCENTS.items():
            self.assertEqual(name.split("-")[0], accent.language)


if __name__ == "__main__":
    unittest.main()
