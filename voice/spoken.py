"""
Advice as it should be said aloud: numbers, times and units written out.

A speech model reads words well and digits badly. In testing, "03:40" in Arabic
came out as "43" and "48,000" in Persian as noise, and a wrong number in a
warning can hurt someone. So every figure becomes words before the model sees it.
"""

import re
import unicodedata

from num2words import num2words

# Languages whose digits the speech model reads correctly by itself.
READS_DIGITS = {"en", "fr", "zh", "ja"}

# Hindi and Urdu have a separate word for every number to 99, and num2words
# knows neither language.
_TO_99 = {
    "hi": """शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस
        बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस
        चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ
        साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी
        अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे""".split(),
    "ur": """صفر ایک دو تین چار پانچ چھ سات آٹھ نو دس گیارہ بارہ تیرہ چودہ پندرہ سولہ سترہ اٹھارہ انیس
        بیس اکیس بائیس تئیس چوبیس پچیس چھبیس ستائیس اٹھائیس انتیس تیس اکتیس بتیس تینتیس چونتیس پینتیس چھتیس سینتیس اڑتیس انتالیس
        چالیس اکتالیس بیالیس تینتالیس چوالیس پینتالیس چھیالیس سینتالیس اڑتالیس انچاس پچاس اکیاون باون ترپن چون پچپن چھپن ستاون اٹھاون انسٹھ
        ساٹھ اکسٹھ باسٹھ ترسٹھ چونسٹھ پینسٹھ چھیاسٹھ سڑسٹھ اڑسٹھ انہتر ستر اکہتر بہتر تہتر چوہتر پچہتر چھہتر ستتر اٹھہتر اناسی
        اسی اکیاسی بیاسی تراسی چوراسی پچاسی چھیاسی ستاسی اٹھاسی نواسی نوے اکیانوے بانوے ترانوے چورانوے پچانوے چھیانوے ستانوے اٹھانوے ننانوے""".split(),
}
_SCALES = {
    "hi": ((10_000_000, "करोड़"), (100_000, "लाख"), (1000, "हज़ार"), (100, "सौ")),
    "ur": ((10_000_000, "کروڑ"), (100_000, "لاکھ"), (1000, "ہزار"), (100, "سو")),
}

# "-5" and "3-5", for which a dash is not a word.
MINUS = {
    "ar": "سالب", "bn": "মাইনাস", "en": "minus", "es": "menos", "fa": "منفی", "fr": "moins", "hi": "माइनस", "id": "minus",
    "ja": "マイナス", "pt": "menos", "th": "ลบ", "tr": "eksi", "ur": "منفی", "vi": "âm", "zh": "负",
}
TO = {
    "ar": "إلى", "bn": "থেকে", "en": "to", "es": "a", "fa": "تا", "fr": "à", "hi": "से", "id": "sampai",
    "ja": "から", "pt": "a", "th": "ถึง", "tr": "ila", "ur": "سے", "vi": "đến", "zh": "到",
}

# The word between a whole number and its decimals.
POINT = {
    "ar": "فاصلة", "bn": "দশমিক", "es": "punto", "fa": "ممیز", "hi": "दशमलव", "id": "koma",
    "pt": "vírgula", "th": "จุด", "tr": "virgül", "ur": "اعشاریہ", "vi": "phẩy",
}

# "3:40". A time on the hour drops the minutes.
CLOCK = {
    "ar": ("{h}", "{h} و{m} دقيقة"),
    "bn": ("{h}টা", "{h}টা {m} মিনিট"),
    "es": ("{h}", "{h} y {m}"),
    "fa": ("{h}", "{h} و {m} دقیقه"),
    "fr": ("{h} heures", "{h} heures {m}"),
    "hi": ("{h} बजे", "{h} बजकर {m} मिनट"),
    "id": ("{h}", "{h} lewat {m} menit"),
    "ja": ("{h}時", "{h}時{m}分"),
    "pt": ("{h}", "{h} e {m}"),
    "th": ("{h} นาฬิกา", "{h} นาฬิกา {m} นาที"),
    "tr": ("{h}", "{h} {m}"),
    "ur": ("{h} بجے", "{h} بج کر {m} منٹ"),
    "vi": ("{h} giờ", "{h} giờ {m} phút"),
    "zh": ("{h}点", "{h}点{m}分"),
}

# Arabic counts units before tens, so "three and forty minutes" means 43
# minutes. The hour is said as an ordinal instead: "the third, and forty minutes".
_AR_HOURS = (
    "الثانية عشرة", "الواحدة", "الثانية", "الثالثة", "الرابعة", "الخامسة", "السادسة", "السابعة", "الثامنة",
    "التاسعة", "العاشرة", "الحادية عشرة", "الثانية عشرة",
)

# The text often names the unit after the time as well ("03:40 মিনিটে",
# "3:40 बजे"), which would otherwise be said twice.
TIDY = {
    "bn": (("মিনিট মিনিট", "মিনিট"), ("মিনিট টায়", "মিনিটে"), ("মিনিটটায়", "মিনিটে"), ("টা টায়", "টায়"), ("টাটায়", "টায়")),
    "hi": (("मिनट बजे", "मिनट"), ("बजे बजे", "बजे")),
    "id": (("menit menit", "menit"),),
    "th": (("นาที น.", "นาที"), ("นาฬิกา น.", "นาฬิกา")),
    "ur": (("منٹ بجے", "منٹ"), ("بجے بجے", "بجے")),
}

# km/h, m³/s, km, cm, mm, metres, per cent, degrees Celsius: every unit the
# hazard engine writes.
_UNITS = ("kmh", "m3s", "km", "cm", "mm", "m", "%", "c")
UNITS = {
    "ar": ("كيلومتر في الساعة", "متر مكعب في الثانية", "كيلومتر", "سنتيمتر", "مليمتر", "متر", "بالمئة", "درجة مئوية"),
    "bn": ("কিলোমিটার প্রতি ঘণ্টা", "ঘনমিটার প্রতি সেকেন্ড", "কিলোমিটার", "সেন্টিমিটার", "মিলিমিটার", "মিটার", "শতাংশ", "ডিগ্রি সেলসিয়াস"),
    "en": ("kilometres per hour", "cubic metres per second", "kilometres", "centimetres", "millimetres", "metres", "percent", "degrees Celsius"),
    "es": ("kilómetros por hora", "metros cúbicos por segundo", "kilómetros", "centímetros", "milímetros", "metros", "por ciento", "grados Celsius"),
    "fa": ("کیلومتر بر ساعت", "متر مکعب بر ثانیه", "کیلومتر", "سانتی‌متر", "میلی‌متر", "متر", "درصد", "درجه سانتی‌گراد"),
    "fr": ("kilomètres par heure", "mètres cubes par seconde", "kilomètres", "centimètres", "millimètres", "mètres", "pour cent", "degrés Celsius"),
    "hi": ("किलोमीटर प्रति घंटा", "घन मीटर प्रति सेकंड", "किलोमीटर", "सेंटीमीटर", "मिलीमीटर", "मीटर", "प्रतिशत", "डिग्री सेल्सियस"),
    "id": ("kilometer per jam", "meter kubik per detik", "kilometer", "sentimeter", "milimeter", "meter", "persen", "derajat Celsius"),
    "ja": ("キロメートル毎時", "立方メートル毎秒", "キロメートル", "センチメートル", "ミリメートル", "メートル", "パーセント", "度"),
    "pt": ("quilômetros por hora", "metros cúbicos por segundo", "quilômetros", "centímetros", "milímetros", "metros", "por cento", "graus Celsius"),
    "th": ("กิโลเมตรต่อชั่วโมง", "ลูกบาศก์เมตรต่อวินาที", "กิโลเมตร", "เซนติเมตร", "มิลลิเมตร", "เมตร", "เปอร์เซ็นต์", "องศาเซลเซียส"),
    "tr": ("kilometre saatte", "metreküp saniyede", "kilometre", "santimetre", "milimetre", "metre", "yüzde", "santigrat derece"),
    "ur": ("کلومیٹر فی گھنٹہ", "مکعب میٹر فی سیکنڈ", "کلومیٹر", "سینٹی میٹر", "ملی میٹر", "میٹر", "فیصد", "ڈگری سینٹی گریڈ"),
    "vi": ("ki lô mét trên giờ", "mét khối trên giây", "ki lô mét", "xăng ti mét", "mi li mét", "mét", "phần trăm", "độ C"),
    "zh": ("公里每小时", "立方米每秒", "公里", "厘米", "毫米", "米", "%", "摄氏度"),
}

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

# Where a comma marks decimals, a dot groups thousands: "48.000".
_DECIMAL_COMMA = {"es", "fr", "id", "pt", "tr", "vi"}


def _ascii_digits(text: str) -> str:
    return "".join(str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() and unicodedata.category(c) == "Nd" else c
                   for c in text)


def _whole(digits: str, lang: str) -> str:
    # A leading zero means a code or phone number: read each digit.
    if len(digits) > 2 and digits[0] == "0":
        return " ".join(_whole(d, lang) for d in digits)
    number = int(digits)
    if lang in _TO_99:
        words = []
        for size, name in _SCALES[lang]:
            count, number = divmod(number, size)
            if count:
                words += [_whole(str(count), lang), name]
        if number or not words:
            words.append(_TO_99[lang][number])
        return " ".join(words)
    return str(number) if lang in READS_DIGITS else num2words(number, lang=lang)


def spoken(text: str, lang: str) -> str:
    """`text` with every number, time and unit spelled out for `lang`."""
    text = _ascii_digits(unicodedata.normalize("NFC", text)).replace("٫", ".")
    # Thousands: 48,000 · 48 000 · 48٬000, lakhs (1,50,000), and 48.000 where the
    # comma is decimal.
    text = re.sub(r"(?<=\d)[,٬،\u00a0\u202f](?=(?:\d{2,3}[,٬،\u00a0\u202f])*\d{3}(?!\d))", "", text)
    text = re.sub(r"(?<=\d) (?=000(?!\d))", "", text)
    if lang in _DECIMAL_COMMA:
        text = re.sub(r"(?<!\d)(\d{1,3})((?:\.\d{3})+)(?!\d)", lambda m: m[1] + m[2].replace(".", ""), text)
        text = re.sub(r"(?<=\d),(?=\d)", ".", text)

    text = re.sub(r"(?<![\d:/.–-])(\d+(?:\.\d+)?)\s?[-–—]\s?(\d+(?:\.\d+)?)(?![\d:/–-])", rf"\1 {TO[lang]} \2", text)
    text = re.sub(r"(?<![^\s(])[-−–](?=\d)", f"{MINUS[lang]} ", text)

    names = dict(zip(_UNITS, UNITS[lang]))
    for unit, short in _SHORT:
        # Turkish puts the word first: "%60" is "yüzde 60".
        if unit == "%" and lang == "tr":
            text = re.sub(r"%\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*%", lambda m: f"yüzde {m[1] or m[2]}", text)
            continue
        text = re.sub(rf"(?<=\d)\s*(?:{short}){_END}", f" {names[unit]}", text)

    if lang in CLOCK:
        sharp, past = CLOCK[lang]

        def clock(m):
            hour, minute = str(int(m[1])), int(m[2])
            if lang == "ar":
                # Ordinals only go to twelve, so afternoon and evening are named.
                part = " ليلاً" if m[1] in ("0", "00") else " مساءً" if int(hour) >= 18 else " بعد الظهر" if int(hour) > 12 else ""
                return (past if minute else sharp).format(h=_AR_HOURS[int(hour) % 12], m=minute) + part
            return past.format(h=hour, m=minute) if minute else sharp.format(h=hour)

        text = re.sub(r"(?<![\d:])([01]?\d|2[0-4]):([0-5]\d)(?![\d:])", clock, text)
        for twice, once in TIDY.get(lang, ()):
            text = text.replace(unicodedata.normalize("NFC", twice), once)

    if lang in POINT:
        text = re.sub(
            r"(\d+)\.(\d+)",
            lambda m: f"{_whole(m[1], lang)} {POINT[lang]} " + " ".join(_whole(d, lang) for d in m[2]),
            text,
        )
        text = re.sub(r"\d+", lambda m: _whole(m[0], lang), text)
    return re.sub(r"\s+", " ", text).strip()
