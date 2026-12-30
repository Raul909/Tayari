"""
Advice read aloud: the accent must follow the country, a clip must only ever
say something Tayari wrote, and a broken voice must never break an advisory.
"""

import asyncio
import json
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import httpx
from fastapi.testclient import TestClient

from app.cache_policy import cache_policy
from app.config import settings
from app.main import app
from app.models.hazards import HazardAdvisory
from app.models.schemas import Language
from app.services import speech

REPO = Path(__file__).resolve().parents[3]


def advisory(language="bn", **changes):
    now = datetime.now(timezone.utc)
    return HazardAdvisory(**{
        "hazard": "flood", "risk_level": "HIGH", "latitude": 24.9, "longitude": 91.9, "role": "general",
        "language": language, "requested_language": language, "title": "সিলেটে বন্যার আশঙ্কা",
        "body": "পানি বাড়ছে। ৫.৮ মিটার হতে পারে।", "actions": ["উঁচু জায়গায় যান।"],
        "generated_at": now, "valid_until": now + timedelta(hours=6), **changes,
    })


class Voices(unittest.TestCase):
    def test_accent_follows_the_country(self):
        self.assertEqual(speech.voice_for("bn", "BD"), "bn-BD")
        self.assertEqual(speech.voice_for("bn", "in"), "bn-IN")
        self.assertEqual(speech.voice_for("es", "hn"), "es-419")
        self.assertEqual(speech.voice_for("es", "CL"), "es-CL")
        self.assertEqual(speech.voice_for("en", "in"), "en-IN")
        self.assertEqual(speech.voice_for("en", None), "en-GB")

    def test_neighbours_share_an_accent(self):
        self.assertEqual(speech.voice_for("es", "uy"), "es-AR")
        self.assertEqual(speech.voice_for("en", "gh"), "en-NG")

    def test_the_phone_speaks_where_our_accent_would_be_wrong(self):
        self.assertIsNone(speech.voice_for("es", "es"))
        self.assertIsNone(speech.voice_for("pt", "mz"))

    def test_no_voice_for_an_untested_language(self):
        self.assertIsNone(speech.voice_for("so", "so"))

    def test_every_voice_exists_in_the_voice_service(self):
        source = (REPO / "voice/accents.py").read_text()
        for language, voices in speech.VOICES.items():
            Language(language)
            for voice in filter(None, voices.values()):
                with self.subTest(voice=voice):
                    self.assertIn(f'"{voice}": Accent("{language}"', source)


class Lines(unittest.TestCase):
    def test_sentences_without_breaking_decimals(self):
        self.assertEqual(speech.lines_of(advisory()), [
            "সিলেটে বন্যার আশঙ্কা", "পানি বাড়ছে।", "৫.৮ মিটার হতে পারে।", "উঁচু জায়গায় যান।"])

    def test_chinese_has_no_spaces_after_full_stops(self):
        self.assertEqual(speech.lines_of(advisory(title="洪水", body="水在涨。快走！", actions=[])), ["洪水", "水在涨。", "快走！"])

    def test_long_text_is_cut_to_what_the_service_accepts(self):
        lines = speech.lines_of(advisory(body="কথা " * 600, actions=["…"]))
        self.assertTrue(all(len(line) <= speech.MAX_LINE for line in lines))
        self.assertEqual(" ".join(lines[1:]).split(), ["কথা"] * 600)


class Clips(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.stored = {}
        self.asked = []

        async def load(key):
            return (self.stored[key], datetime.now(timezone.utc)) if key in self.stored else None

        for target in (
            mock.patch.object(settings, "voice_url", "http://voice"),
            mock.patch.object(speech, "AUDIO_DIR", Path(folder.name) / "speech"),
            mock.patch.object(speech.snapshots, "save", lambda key, kind, body, min_interval=0: self.stored.update({key: body})),
            mock.patch.object(speech.snapshots, "load", load),
        ):
            target.start()
            self.addCleanup(target.stop)
        self.client = TestClient(app)

    def service(self, status=200):
        def answer(request):
            self.asked.append(json.loads(request.content))
            return httpx.Response(status, content=b"mp3")

        client = httpx.AsyncClient
        patch = mock.patch.object(speech.httpx, "AsyncClient", lambda **k: client(transport=httpx.MockTransport(answer)))
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_clip_is_made_once_and_kept(self):
        self.service()
        offer = speech.offer(advisory(), "bd")
        self.assertEqual((offer["locale"], [c["text"] for c in offer["clips"]]), ("bn-BD", speech.lines_of(advisory())))
        for _ in range(2):
            response = self.client.get(offer["clips"][1]["url"])
            self.assertEqual((response.status_code, response.content), (200, b"mp3"))
            self.assertEqual(response.headers["content-type"], "audio/mpeg")
            self.assertIn("immutable", response.headers["cache-control"])
        self.assertEqual(self.asked, [{"text": "পানি বাড়ছে।", "voice": "bn-BD"}])

    def test_the_same_step_is_reused_by_another_advisory(self):
        self.service()
        first, second = speech.offer(advisory(), "bd"), speech.offer(advisory(title="অন্য শিরোনাম"), "bd")
        self.assertNotEqual(first["clips"][3]["url"], second["clips"][3]["url"])
        self.client.get(first["clips"][3]["url"])
        self.client.get(second["clips"][3]["url"])
        self.assertEqual(len(self.asked), 1)

    def test_only_tayaris_own_words_can_be_spoken(self):
        self.service()
        url = speech.offer(advisory(), "bd")["clips"][0]["url"]
        self.assertEqual(self.client.get(f"/api/speech/{'0' * 32}/0.mp3").status_code, 404)
        self.assertEqual(self.client.get(url.replace("/0.mp3", "/4.mp3")).status_code, 404)
        self.assertEqual(self.client.get("/api/speech/..%2f..%2fsecret/0.mp3").status_code in (404, 422), True)
        self.assertEqual(self.asked, [])

    def test_a_broken_voice_is_a_503_that_nothing_caches(self):
        self.service(status=503)
        response = self.client.get(speech.offer(advisory(), "bd")["clips"][0]["url"])
        self.assertEqual((response.status_code, response.headers["cache-control"]), (503, "no-store"))
        self.assertFalse(speech.AUDIO_DIR.exists())

    def prepared(self, *titles):
        async def run():
            for title in titles:
                speech.prepare(speech.offer(advisory(title=title), "bd"))
                await asyncio.sleep(0)
            await speech._preparing

        with mock.patch.object(speech, "_preparing", None):
            asyncio.run(run())
        return [a["text"] for a in self.asked]

    def test_the_whole_advice_is_made_once_it_is_opened(self):
        self.service()
        self.assertEqual(self.prepared("বন্যা"), speech.lines_of(advisory(title="বন্যা")))

    def test_advice_opened_later_is_prepared_instead(self):
        self.service()
        self.assertEqual(self.prepared("এক", "দুই", "তিন"), ["এক", *speech.lines_of(advisory(title="তিন"))])

    def test_a_listener_comes_first(self):
        self.service()

        async def run():
            speech._listening = 1
            speech.prepare(speech.offer(advisory(), "bd"))
            await asyncio.sleep(0.05)
            waited = list(self.asked)
            speech._listening = 0
            await speech._preparing
            return waited

        with mock.patch.multiple(speech, _preparing=None, _listening=0, LISTENER_CHECK_SECONDS=0.01):
            self.assertEqual(asyncio.run(run()), [])
        self.assertEqual(len(self.asked), 4)

    def test_a_broken_voice_does_not_break_preparing(self):
        self.service(status=503)
        self.assertEqual(self.prepared("বন্যা"), ["বন্যা"])

    def test_no_service_means_no_offer(self):
        with mock.patch.object(settings, "voice_url", None):
            self.assertIsNone(speech.offer(advisory(), "bd"))
            self.assertEqual(asyncio.run(speech.health())["status"], "off")

    def test_unplayed_clips_are_deleted(self):
        import os

        speech.AUDIO_DIR.mkdir(parents=True)
        for name, age in (("old.mp3", 40), ("new.mp3", 1)):
            (speech.AUDIO_DIR / name).write_bytes(b"x")
            os.utime(speech.AUDIO_DIR / name, (time.time() - age * 86400,) * 2)
        self.assertEqual(speech.prune(), 1)
        self.assertEqual([p.name for p in speech.AUDIO_DIR.iterdir()], ["new.mp3"])


class Caching(unittest.TestCase):
    def test_clips_are_shared_and_permanent(self):
        self.assertIn("s-maxage=2592000", cache_policy(f"/api/speech/{'a' * 32}/0.mp3"))


if __name__ == "__main__":
    unittest.main()
