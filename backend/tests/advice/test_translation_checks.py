"""
The checks every translation passes before anyone reads it. Each case is a failure seen in real
model output, or the correct text it must not be confused with.
"""

import unittest

from app.advice.translation_checks import (
    find_problems, numbers_in, repeats_itself, without_foreign_letters,
)
from app.models.schemas import Language

SOURCE = """TITLE: Tana River expected to flood Garsen within 2 days
BODY: The Tana River at Garsen is carrying twice its normal water. It is likely to flood within 2 days. About 48,000 people and 12 schools are inside the 5 km flood zone.
ACTIONS:
- Move grain and livestock to high ground today.
- Do not walk through moving water: 15 cm can knock you down.
- Put documents and medicine in a waterproof bag."""

HINDI = """TITLE: गार्सेन में 2 दिनों के भीतर ताना नदी में बाढ़ की आशंका
BODY: गार्सेन में ताना नदी सामान्य से दोगुना पानी ले जा रही है। 2 दिनों के भीतर बाढ़ आने की संभावना है। लगभग 48,000 लोग और 12 स्कूल 5 km के बाढ़ क्षेत्र में हैं।
ACTIONS:
- आज ही अनाज और पशुओं को ऊँचे स्थान पर ले जाएँ।
- बहते पानी में न चलें: 15 cm पानी आपको गिरा सकता है।
- दस्तावेज़ और दवाइयाँ जलरोधी थैले में रखें।"""

CHINESE = """TITLE: 塔纳河预计2天内在加森泛滥
BODY: 加森的塔纳河水量已是平时的两倍。2天内很可能发生洪水。5 km洪水区内约有48,000人和12所学校。
ACTIONS:
- 今天把粮食和牲畜转移到高处。
- 不要在流动的水中行走：15 cm的水就能把人冲倒。
- 把证件和药品放进防水袋。"""

SPANISH = """TITLE: Se espera que el río Tana inunde Garsen en 2 días
BODY: El río Tana en Garsen lleva el doble de agua de lo normal. Es probable que se desborde en 2 días. Unas 48,000 personas y 12 escuelas están en la zona de inundación de 5 km. Si alguien se enferma, llévelo al hospital.
ACTIONS:
- Lleve hoy el grano y el ganado a terreno alto.
- No camine por agua en movimiento: 15 cm pueden derribarle.
- Ponga documentos y medicinas en una bolsa impermeable."""


class ScriptChecks(unittest.TestCase):
    def test_correct_translations_pass(self):
        for language, text in [
            (Language.HINDI, HINDI),
            (Language.CHINESE, CHINESE),
            (Language.SPANISH, SPANISH),
        ]:
            with self.subTest(language=language):
                self.assertEqual(find_problems(text, language, SOURCE), ([], []))

    def test_dense_script_is_not_mistaken_for_missing_content(self):
        # Chinese carries a word in one or two characters; the floor that
        # catches empty output must not reject a complete Chinese advisory.
        hard, _ = find_problems(CHINESE, Language.CHINESE, SOURCE)
        self.assertEqual(hard, [])

    def test_text_left_in_english_is_rejected_for_a_non_latin_language(self):
        hard, _ = find_problems(SOURCE, Language.HINDI, SOURCE)
        self.assertTrue(any("wrong-script" in h for h in hard), hard)

    def test_wrong_script_for_a_latin_language_is_rejected(self):
        # Ge'ez-script output for a Latin-script language (seen for Afar).
        hard, _ = find_problems(HINDI.replace("गार्सेन", "ጋርሰን"), Language.SPANISH, SOURCE)
        self.assertTrue(any("wrong-script" in h for h in hard), hard)

    def test_japanese_mixes_kanji_and_kana(self):
        text = "TITLE: 洪水の危険\nBODY: タナ川は2日以内に氾濫するおそれがあります。約48,000人と12校が5 kmの浸水区域にいます。\nACTIONS:\n- 今日中に穀物と家畜を高い場所へ移してください。"
        hard, soft = find_problems(text, Language.JAPANESE)
        self.assertEqual(hard, [])
        self.assertEqual([s for s in soft if not s.startswith("(")], [])

    def test_foreign_glyph_is_flagged(self):
        _, soft = find_problems(HINDI.replace("लगभग", "лгбг"), Language.HINDI, SOURCE)
        self.assertTrue(any(c in soft for c in "лгб"), soft)


class EnglishLeaks(unittest.TestCase):
    def test_english_word_left_behind_is_flagged(self):
        _, soft = find_problems(SPANISH.replace("terreno alto", "high ground"), Language.SPANISH, SOURCE)
        self.assertIn("ground", soft)

    def test_native_homographs_are_not_flagged(self):
        # "hospital" and "normal" are Spanish words too.
        _, soft = find_problems(SPANISH, Language.SPANISH, SOURCE)
        self.assertNotIn("hospital", soft)
        self.assertNotIn("normal", soft)

    def test_homographs_still_count_for_other_languages(self):
        _, soft = find_problems("TITLE: Hatari\nBODY: Nenda hospital sasa.", Language.SWAHILI)
        self.assertIn("hospital", soft)


QUAKE_SOURCE = """TITLE: Earthquake readiness for Dhaka residents today
BODY: The largest recorded event was a magnitude 7.1 earthquake about 24 km north of Kishoreganj in 1918, as listed by USGS. Shaking can start without warning.
ACTIONS:
- Fix heavy furniture to the wall today.
- Drop, cover and hold on under a sturdy table."""

# What the live site served for Dhaka: correct Bengali, except one English word.
BENGALI_QUAKE = """TITLE: ঢাকা বাসিন্দাদের জন্য আজকের ভূকম্প প্রস্তুতি
BODY: সর্বোচ্চ রেকর্ডকৃত ঘটনা ছিল ১৯১৮ সালে magnitude 7.1, কিশোরগঞ্জের উত্তরে প্রায় ২৪ km দূরে, USGS অনুযায়ী। কম্পন হঠাৎই শুরু হতে পারে।
ACTIONS:
- আজই ভারী আসবাবপত্র দেয়ালে আটকে দিন।
- একটি মজবুত টেবিলের নিচে বসে মাথা ঢেকে ধরে থাকুন।"""


class UntranslatedLatin(unittest.TestCase):
    """In a non-Latin script, every Latin word but a unit or abbreviation is English."""

    def test_english_word_in_bengali_is_flagged(self):
        _, soft = find_problems(BENGALI_QUAKE, Language.BENGALI, QUAKE_SOURCE)
        self.assertIn("magnitude", soft)

    def test_units_letters_and_source_abbreviations_are_kept(self):
        text = BENGALI_QUAKE.replace("magnitude 7.1", "মাত্রা M7.1, ৩০°C, ১২০ km/h")
        _, soft = find_problems(text, Language.BENGALI, QUAKE_SOURCE)
        self.assertEqual([w for w in soft if not w.startswith("(")], [])

    def test_any_english_word_is_caught_not_only_listed_ones(self):
        # "at" and "waterproof" left in Tamil and Nepali advisories; no word
        # list names "at".
        text = HINDI.replace("जलरोधी", "waterproof").replace("में हैं", "at हैं")
        _, soft = find_problems(text, Language.HINDI, SOURCE)
        self.assertIn("waterproof", soft)
        self.assertIn("at", soft)

    def test_english_headline_left_in_a_translation_is_flagged(self):
        # Swahili and Arabic kept the whole earthquake headline in English.
        title = "TITLE: Strong aftershocks possible after the magnitude 5.8 earthquake near Kathmandu"
        arabic = "TITLE: هزات ارتدادية قوية محتملة\nBODY: قد تحدث هزات قوية خلال الأيام القادمة."
        _, soft = find_problems(arabic.replace("TITLE: هزات ارتدادية قوية محتملة", title), Language.ARABIC)
        self.assertTrue({"aftershocks", "earthquake", "near"} <= set(soft), soft)
        swahili = f"{title}\nBODY: Mitetemeko mikubwa inaweza kutokea siku zijazo."
        _, soft = find_problems(swahili, Language.SWAHILI)
        self.assertTrue({"aftershocks", "earthquake", "magnitude"} <= set(soft), soft)

    def test_chinese_and_japanese_are_covered(self):
        for language, text in [(Language.CHINESE, CHINESE), (Language.JAPANESE, "TITLE: 地震\nBODY: magnitude 5.8の地震。")]:
            with self.subTest(language=language):
                _, soft = find_problems(text.replace("洪水", "flood"), language, SOURCE)
                self.assertTrue(soft, "an English word went unnoticed")

    def test_loanwords_a_language_really_uses_are_not_flagged(self):
        # Philippine bulletins in Filipino: "lindol na may magnitude 5.8".
        _, soft = find_problems(
            "TITLE: Lindol na may magnitude 5.8\nBODY: Ilagay ang gamot sa waterproof na bag.",
            Language.FILIPINO)
        self.assertNotIn("magnitude", soft)
        self.assertNotIn("waterproof", soft)
        # Indonesian writes "magnitudo"; the English spelling is a leak there.
        _, soft = find_problems("TITLE: Gempa magnitude 5.8\nBODY: Gempa susulan.", Language.INDONESIAN)
        self.assertIn("magnitude", soft)
        # French and Portuguese use "magnitude" themselves.
        _, soft = find_problems("TITLE: Séisme de magnitude 5,8\nBODY: Répliques possibles.", Language.FRENCH)
        self.assertNotIn("magnitude", soft)
        self.assertNotIn("possible", soft)


class Numbers(unittest.TestCase):
    def test_digits_in_any_script_match(self):
        self.assertEqual(numbers_in("४८,०००"), {"48000"})
        self.assertEqual(numbers_in("۴۸٬۰۰۰"), {"48000"})
        self.assertEqual(numbers_in("৪৮,০০০"), {"48000"})

    def test_lakh_grouping_matches(self):
        self.assertEqual(numbers_in("1,00,000"), numbers_in("100,000"))

    def test_dropped_number_is_flagged(self):
        _, soft = find_problems(HINDI.replace("48,000", "बहुत से"), Language.HINDI, SOURCE)
        self.assertIn("(number dropped: 48000)", soft)


class BrokenOutput(unittest.TestCase):
    def test_looping_output_is_rejected(self):
        # Afar came back as one word repeated until the token limit.
        looping = "TITLE: Qabiyad\nBODY: Qaraqaa " + "kaadheeyaa " * 300
        hard, _ = find_problems(looping, Language.SOMALI, SOURCE)
        self.assertIn("(degenerate: repeated text)", hard)
        self.assertTrue(any(h.startswith("(runaway") for h in hard), hard)
        self.assertIn("(actions missing)", hard)

    def test_correct_text_is_not_called_degenerate(self):
        for text in (HINDI, CHINESE, SPANISH, SOURCE):
            self.assertFalse(repeats_itself(text))

    def test_dropped_action_is_flagged(self):
        two_actions = SPANISH.rsplit("\n", 1)[0]
        _, soft = find_problems(two_actions, Language.SPANISH, SOURCE)
        self.assertIn("(actions dropped: 2 of 3)", soft)

    def test_english_handed_back_is_rejected(self):
        # Dinka and Luhya came back as the English source, word for word.
        hard, _ = find_problems(SOURCE, Language.SWAHILI, SOURCE)
        self.assertTrue(any(h.startswith("(untranslated") for h in hard), hard)

    def test_place_names_and_shared_words_are_not_untranslated(self):
        for language, text in [(Language.SPANISH, SPANISH), (Language.HINDI, HINDI)]:
            hard, _ = find_problems(text, language, SOURCE)
            self.assertFalse(any(h.startswith("(untranslated") for h in hard), (language, hard))

    def test_empty_output_is_rejected(self):
        hard, _ = find_problems("TITLE: .\nBODY: ... !!\nACTIONS:\n- .", Language.SWAHILI, SOURCE)
        self.assertTrue(any("content-missing" in h for h in hard), hard)


class WithoutForeignLetters(unittest.TestCase):
    def test_keeps_the_language_and_strips_foreign_glyphs(self):
        cleaned = without_foreign_letters("बाढ़ 发生 की चेतावनी", Language.HINDI)
        self.assertEqual(cleaned, "बाढ़ की चेतावनी")

    def test_keeps_the_danda_that_bengali_shares_with_hindi(self):
        text = "বন্যার সতর্কতা। নিরাপদ স্থানে যান।"
        self.assertEqual(without_foreign_letters(text, Language.BENGALI), text)
        self.assertEqual(find_problems(text, Language.BENGALI)[1], [])

    def test_never_strips_digits(self):
        self.assertIn("۹۵", without_foreign_letters("Mto 95 ۹۵", Language.SWAHILI))

    def test_keeps_latin_units_in_non_latin_text(self):
        self.assertIn("5 km", without_foreign_letters("5 km के बाढ़ क्षेत्र", Language.HINDI))

    def test_english_is_untouched(self):
        self.assertEqual(without_foreign_letters("Привет 发生", Language.ENGLISH), "Привет 发生")
