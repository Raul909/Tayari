"""
The languages Tayari writes in: their names, who may translate into them, and what to use instead.

The rules here come from measurements (docs/language-accuracy.md). Read that before changing one.
"""

from app.models.schemas import Language

# How each language is named to the model. With its own name beside it, the model cannot take
# Filipino for one of the other languages of the Philippines.
LANGUAGE_NAMES = {
    Language.ENGLISH: "English",
    Language.SOMALI: "Somali",
    Language.SWAHILI: "Swahili",
    Language.ARABIC: "Arabic",
    Language.HINDI: "Hindi (हिन्दी)",
    Language.BENGALI: "Bengali (বাংলা)",
    Language.URDU: "Urdu (اردو)",
    Language.NEPALI: "Nepali (नेपाली)",
    Language.TAMIL: "Tamil (தமிழ்)",
    Language.CHINESE: "Simplified Chinese (简体中文)",
    Language.JAPANESE: "Japanese (日本語)",
    Language.INDONESIAN: "Indonesian (Bahasa Indonesia)",
    Language.FILIPINO: "Filipino (Tagalog)",
    Language.VIETNAMESE: "Vietnamese (Tiếng Việt)",
    Language.THAI: "Thai (ภาษาไทย)",
    Language.TURKISH: "Turkish (Türkçe)",
    Language.PERSIAN: "Persian (فارسی)",
    Language.PASHTO: "Pashto (پښتو)",
    Language.SPANISH: "Spanish (español)",
    Language.PORTUGUESE: "Portuguese (português)",
    Language.FRENCH: "French (français)",
    Language.HAITIAN_CREOLE: "Haitian Creole (Kreyòl ayisyen)",
}

# The right words for floods, given to the translator. Models have used unrelated words for
# "flood" and "people" in East African languages. The Somali and Swahili ones are from the
# advice people reviewed (flood_templates.py).
FLOOD_GLOSSARY = {
    Language.ARABIC: "flood = 'فيضان'; people = 'أشخاص'; boats = 'قوارب'; schools = 'مدارس'; health facilities = 'مرافق صحية'; markets = 'أسواق'",
    Language.SOMALI: "flood = 'daad'; people = 'dad'; river = 'webi'; livestock = 'xoolo'; boats = 'doonyo'; schools = 'dugsiyo'; health facilities = 'xarumo caafimaad'; markets = 'suuqyo'; high ground = 'dhul sare'",
    Language.SWAHILI: "flood = 'mafuriko'; people = 'watu'; river = 'mto'; livestock = 'mifugo'; boats = 'mashua'; schools = 'shule'; health facilities = 'vituo vya afya'; markets = 'masoko'; high ground = 'ardhi ya juu'",
}

# When there is no safe translation, advice goes out in a second language that the same people
# read. A language that is not here falls back to English.
FALLBACK_LANGUAGE = {
    Language.HAITIAN_CREOLE: Language.FRENCH,
    Language.PASHTO: Language.PERSIAN,  # Dari, Afghanistan's other national language
    Language.NEPALI: Language.HINDI,  # same script, and widely read in Nepal
}

# The two models that were measured as translators. The other fallback model may write English,
# but never translates: it sometimes handed the text back untranslated.
PRIMARY_TRANSLATOR = "openai/gpt-oss-120b"
FALLBACK_TRANSLATOR = "openai/gpt-oss-20b"

# The smaller model got these dangerously wrong. In Somali "more aftershocks are likely" became
# "strong earthquakes are possible", and in Nepali 15 cm of moving water "can make you feel safe".
PRIMARY_MODEL_ONLY = frozenset({
    Language.SOMALI,
    Language.INDONESIAN,
    Language.PASHTO,
    Language.NEPALI,
    Language.THAI,
    Language.HAITIAN_CREOLE,
})


def translators_for(language: Language) -> frozenset[str]:
    """The models that may translate into this language."""
    if language in PRIMARY_MODEL_ONLY:
        return frozenset({PRIMARY_TRANSLATOR})
    return frozenset({PRIMARY_TRANSLATOR, FALLBACK_TRANSLATOR})
