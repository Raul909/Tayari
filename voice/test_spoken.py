"""Numbers are the part of a warning that must never be misread. Run: python -m unittest"""

import unittest

from spoken import spoken
from words import CLOCK, MINUS, POINT, READS_DIGITS, TO, TO_99, UNITS


class Spoken(unittest.TestCase):
    def test_bengali_flood(self):
        self.assertEqual(spoken("প্রায় ৪৮,০০০ মানুষ ৫ কিমি এলাকায়।", "bn"), "প্রায় আটচল্লিশ হাজার মানুষ পাঁচ কিলোমিটার এলাকায়।")

    def test_bengali_earthquake(self):
        self.assertEqual(spoken("০৩:৪০ মিনিটে ৫.৮ মাত্রা", "bn"), "তিনটা চল্লিশ মিনিটে পাঁচ দশমিক আট মাত্রা")

    def test_time_words_are_not_said_twice(self):
        self.assertEqual(spoken("০৩:৪০টায়", "bn"), "তিনটা চল্লিশ মিনিটে")
        self.assertEqual(spoken("সকাল ৭:০০ টায়", "bn"), "সকাল সাতটায়")
        self.assertEqual(spoken("03:40 बजे", "hi"), "तीन बजकर चालीस मिनट")
        self.assertEqual(spoken("03:40 น.", "th"), "สาม นาฬิกา สี่สิบ นาที")

    def test_misread_in_testing(self):
        self.assertEqual(spoken("الساعة 03:40", "ar"), "الساعة الثالثة وأربعون دقيقة")
        self.assertEqual(spoken("حدود ۴۸٬۰۰۰ نفر", "fa"), "حدود چهل و هشت هزار نفر")

    def test_arabic_afternoon_stays_afternoon(self):
        self.assertEqual(spoken("الساعة 15:20", "ar"), "الساعة الثالثة وعشرون دقيقة بعد الظهر")

    def test_dot_groups_thousands_only_where_comma_is_decimal(self):
        self.assertEqual(spoken("48.000 orang", "id"), "empat puluh delapan ribu orang")
        self.assertEqual(spoken("5,8", "id"), "lima koma delapan")
        self.assertEqual(spoken("5.8", "vi"), "năm phẩy tám")

    def test_units_do_not_eat_words(self):
        self.assertEqual(spoken("5 mil personas", "es"), "cinco mil personas")
        self.assertEqual(spoken("15 cm", "es"), "quince centímetros")
        self.assertEqual(spoken("2 menit", "id"), "dua menit")

    def test_river_flow(self):
        self.assertEqual(spoken("3 m³/s, 13 %", "bn"), "তিন ঘনমিটার প্রতি সেকেন্ড, তেরো শতাংশ")
        self.assertEqual(spoken("120 m³/s", "en"), "120 cubic metres per second")

    def test_lakhs(self):
        self.assertEqual(spoken("১,৫০,০০০ মানুষ", "bn"), "এক লাখ পঞ্চাশ হাজার মানুষ")

    def test_minus_and_ranges(self):
        self.assertEqual(spoken("-5°C", "en"), "minus 5 degrees Celsius")
        self.assertEqual(spoken("৩–৫ দিন", "bn"), "তিন থেকে পাঁচ দিন")
        self.assertEqual(spoken("COVID-19", "en"), "COVID-19")

    def test_hindi_and_urdu_numbers(self):
        for lang, words in TO_99.items():
            self.assertEqual((len(words), len(set(words))), (100, 100), lang)
        self.assertEqual(spoken("48,000", "hi"), "अड़तालीस हज़ार")
        self.assertEqual(spoken("2026", "hi"), "दो हज़ार छब्बीस")
        self.assertEqual(spoken("1,50,000", "ur"), "ایک لاکھ پچاس ہزار")

    def test_unit_before_another_script(self):
        self.assertEqual(spoken("5 kmの", "ja"), "5 キロメートルの")

    def test_percent(self):
        self.assertEqual(spoken("%60", "tr"), "yüzde altmış")
        self.assertEqual(spoken("60%", "bn"), "ষাট শতাংশ")

    def test_no_digit_reaches_the_model(self):
        sample = "48,000 5.8 03:40 15 cm 60% 25 km 999 2026 3 m³/s 120 km/h -5°C 3–5"
        for lang in sorted(set(POINT) - READS_DIGITS):
            self.assertNotRegex(spoken(sample, lang), r"\d", lang)

    def test_every_language_is_complete(self):
        for lang, names in UNITS.items():
            self.assertEqual(len(names), 8, lang)
            self.assertTrue(lang in MINUS and lang in TO, lang)
            self.assertTrue(lang == "en" or lang in CLOCK, lang)

    def test_plain_text_is_untouched(self):
        self.assertEqual(spoken("এখনই উঁচু জমিতে যান।", "bn"), "এখনই উঁচু জমিতে যান।")


if __name__ == "__main__":
    unittest.main()
