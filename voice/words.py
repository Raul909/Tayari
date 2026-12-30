"""The words `spoken.py` puts in place of figures, for each language Tayari speaks."""

# Languages whose digits the speech model reads correctly by itself.
READS_DIGITS = {"en", "fr", "zh", "ja"}

# Hindi and Urdu have a separate word for every number to 99, and num2words
# knows neither language.
TO_99 = {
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
SCALES = {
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
AR_HOURS = (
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
UNIT_NAMES = ("kmh", "m3s", "km", "cm", "mm", "m", "%", "c")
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

# Where a comma marks decimals, a dot groups thousands: "48.000".
DECIMAL_COMMA = {"es", "fr", "id", "pt", "tr", "vi"}
