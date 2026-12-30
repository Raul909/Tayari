"""
Advice as it should be said aloud: numbers, times and units written out.

A speech model reads words well and digits badly. In testing, "03:40" in Arabic
came out as "43" and "48,000" in Persian as noise, and a wrong number in a
warning can hurt someone. So every figure becomes words before the model sees it.
"""

import re
import unicodedata

from num2words import num2words

from words import AR_HOURS, CLOCK, DECIMAL_COMMA, MINUS, POINT, READS_DIGITS, SCALES, TIDY, TO, TO_99, UNIT_NAMES, UNITS

# Short forms as they appear after a number, longest first.
_SHORT = [
    ("kmh", r"km\s*/\s*h|kmh|km/jam|km/giờ|km/sa(?:at)?|কিমি/ঘণ্টা|কিমি/ঘন্টা|কিমি/ঘ|किमी/घंटा|كم/س|كم/ساعة|กม\./ชม\."),
    ("m3s", r"m(?:³|\^?3)\s*/\s*(?:s|sn|saniye|detik|giây|সে(?:কেন্ড)?|से(?:कंड)?|ث|ثانية|ثانیه)|م³/(?:ث|ثانية|ثانیه)|(?:মি|ঘনমিটার)³?/সে(?:কেন্ড)?"),
    ("km", r"km|কি\.?\s?মি\.?|किमी|कि\.मी\.|كم|کم|กม\.?"),
    ("cm", r"cm|সে\.?\s?মি\.?|सेमी|से\.मी\.|سم|ซม\.?"),
    ("mm", r"mm|মি\.?\s?মি\.?|मिमी|मि\.मी\.|مم|มม\.?"),
    ("c", r"°\s?C|°\s?সে\.?|℃"),
    ("%", r"%|٪"),
    ("m", r"m(?!\s*[/²³^\d])"),
]

# A short form ends where its own script does: "5 kmの" is 5 km, "5 mil" is not 5 m.
_END = r"(?:(?<=[A-Za-z])(?![A-Za-zÀ-ɏ])|(?<![A-Za-z])(?![^\W\d_]))"

_NUMBER = r"\d+(?:\.\d+)?"


def spoken(text: str, lang: str) -> str:
    """`text` with every number, time and unit spelled out for `lang`."""
    text = _plain_digits(unicodedata.normalize("NFC", text), lang)
    text = _dashes(text, lang)
    text = _units(text, lang)
    if lang in CLOCK:
        text = _times(text, lang)
    if lang in POINT:
        text = _numbers(text, lang)
    return re.sub(r"\s+", " ", text).strip()


def _plain_digits(text: str, lang: str) -> str:
    """Digits of any script as 0-9, with nothing between thousands and a dot for decimals."""
    text = "".join(str(unicodedata.digit(c)) if unicodedata.category(c) == "Nd" else c for c in text).replace("٫", ".")
    # 48,000 · 48 000 · 48٬000, and lakhs: 1,50,000.
    text = re.sub(r"(?<=\d)[,٬،\u00a0\u202f](?=(?:\d{2,3}[,٬،\u00a0\u202f])*\d{3}(?!\d))", "", text)
    text = re.sub(r"(?<=\d) (?=000(?!\d))", "", text)
    if lang in DECIMAL_COMMA:  # 48.000 and 5,8
        text = re.sub(r"(?<!\d)(\d{1,3})((?:\.\d{3})+)(?!\d)", lambda m: m[1] + m[2].replace(".", ""), text)
        text = re.sub(r"(?<=\d),(?=\d)", ".", text)
    return text


def _dashes(text: str, lang: str) -> str:
    """"3-5" as "3 to 5", and "-5" as "minus 5"."""
    text = re.sub(rf"(?<![\d:/.–-])({_NUMBER})\s?[-–—]\s?({_NUMBER})(?![\d:/–-])", rf"\1 {TO[lang]} \2", text)
    return re.sub(r"(?<![^\s(])[-−–](?=\d)", f"{MINUS[lang]} ", text)


def _units(text: str, lang: str) -> str:
    names = dict(zip(UNIT_NAMES, UNITS[lang]))
    for unit, short in _SHORT:
        if unit == "%" and lang == "tr":  # the word comes first: "%60" is "yüzde 60"
            text = re.sub(rf"%\s*({_NUMBER})|({_NUMBER})\s*%", lambda m: f"{names['%']} {m[1] or m[2]}", text)
        else:
            text = re.sub(rf"(?<=\d)\s*(?:{short}){_END}", f" {names[unit]}", text)
    return text


def _times(text: str, lang: str) -> str:
    """"03:40" as people say it."""
    say = _arabic_time if lang == "ar" else _time
    text = re.sub(r"(?<![\d:])([01]?\d|2[0-4]):([0-5]\d)(?![\d:])", lambda m: say(int(m[1]), int(m[2]), lang), text)
    for twice, once in TIDY.get(lang, ()):
        text = text.replace(unicodedata.normalize("NFC", twice), once)
    return text


def _time(hour: int, minute: int, lang: str) -> str:
    sharp, past = CLOCK[lang]
    return (past if minute else sharp).format(h=hour, m=minute)


def _arabic_time(hour: int, minute: int, lang: str) -> str:
    # The hours are ordinals, which only go to twelve, so the part of the day is named.
    part = " ليلاً" if hour == 0 else " مساءً" if hour >= 18 else " بعد الظهر" if hour > 12 else ""
    return _time(AR_HOURS[hour % 12], minute, lang) + part


def _numbers(text: str, lang: str) -> str:
    def decimal(m):
        return f"{_whole(m[1], lang)} {POINT[lang]} " + " ".join(_whole(d, lang) for d in m[2])

    text = re.sub(r"(\d+)\.(\d+)", decimal, text)
    return re.sub(r"\d+", lambda m: _whole(m[0], lang), text)


def _whole(digits: str, lang: str) -> str:
    # A leading zero means a code or phone number: read each digit.
    if len(digits) > 2 and digits[0] == "0":
        return " ".join(_whole(d, lang) for d in digits)
    number = int(digits)
    if lang in TO_99:
        words = []
        for size, name in SCALES[lang]:
            count, number = divmod(number, size)
            if count:
                words += [_whole(str(count), lang), name]
        if number or not words:
            words.append(TO_99[lang][number])
        return " ".join(words)
    return str(number) if lang in READS_DIGITS else num2words(number, lang=lang)
