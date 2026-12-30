"""
The languages offered in each country, besides English.

A language is listed only where it is widely read: a Somali advisory is no help in Peru, and
would push the English one down. Every one of them passed the accuracy evaluation
(docs/language-accuracy.md). A country that is not here gets English alone.
"""

from typing import Optional

from app.models.schemas import Language

# By ISO 3166 code.
COUNTRY_LANGUAGES: dict[str, list[Language]] = {
    # East Africa and the Horn. Ethiopia is not here: Amharic and Oromo failed the evaluation.
    "so": [Language.SOMALI, Language.ARABIC],
    "ke": [Language.SWAHILI],
    "tz": [Language.SWAHILI],
    "ug": [Language.SWAHILI],
    "cd": [Language.FRENCH, Language.SWAHILI],
    "rw": [Language.FRENCH, Language.SWAHILI],
    "bi": [Language.FRENCH, Language.SWAHILI],
    "dj": [Language.FRENCH, Language.ARABIC, Language.SOMALI],
    "er": [Language.ARABIC],
    "sd": [Language.ARABIC],
    "ss": [Language.ARABIC],
    "km": [Language.FRENCH, Language.ARABIC],
    # North Africa and the Arab states
    "eg": [Language.ARABIC],
    "sa": [Language.ARABIC],
    "ae": [Language.ARABIC],
    "ye": [Language.ARABIC],
    "iq": [Language.ARABIC],
    "jo": [Language.ARABIC],
    "ly": [Language.ARABIC],
    "sy": [Language.ARABIC],
    "om": [Language.ARABIC],
    "kw": [Language.ARABIC],
    "qa": [Language.ARABIC],
    "bh": [Language.ARABIC],
    "ps": [Language.ARABIC],
    "ma": [Language.ARABIC, Language.FRENCH],
    "dz": [Language.ARABIC, Language.FRENCH],
    "tn": [Language.ARABIC, Language.FRENCH],
    "lb": [Language.ARABIC, Language.FRENCH],
    "mr": [Language.ARABIC, Language.FRENCH],
    "td": [Language.FRENCH, Language.ARABIC],
    # South Asia
    "in": [Language.HINDI, Language.BENGALI, Language.TAMIL, Language.URDU],
    "bd": [Language.BENGALI],
    "pk": [Language.URDU],
    "np": [Language.NEPALI, Language.HINDI],
    "lk": [Language.TAMIL],
    "af": [Language.PASHTO, Language.PERSIAN],
    "ir": [Language.PERSIAN],
    # East and South-East Asia. Taiwan and Hong Kong write Traditional Chinese, which Tayari
    # does not produce, and Burmese failed the evaluation.
    "cn": [Language.CHINESE],
    "sg": [Language.CHINESE, Language.TAMIL],
    "my": [Language.CHINESE, Language.TAMIL],
    "jp": [Language.JAPANESE],
    "id": [Language.INDONESIAN],
    "ph": [Language.FILIPINO],
    "vn": [Language.VIETNAMESE],
    "th": [Language.THAI],
    "tl": [Language.PORTUGUESE],
    # West Asia
    "tr": [Language.TURKISH],
    # The Americas
    "mx": [Language.SPANISH],
    "gt": [Language.SPANISH],
    "hn": [Language.SPANISH],
    "sv": [Language.SPANISH],
    "ni": [Language.SPANISH],
    "cr": [Language.SPANISH],
    "pa": [Language.SPANISH],
    "cu": [Language.SPANISH],
    "do": [Language.SPANISH],
    "pr": [Language.SPANISH],
    "co": [Language.SPANISH],
    "ve": [Language.SPANISH],
    "ec": [Language.SPANISH],
    "pe": [Language.SPANISH],
    "bo": [Language.SPANISH],
    "cl": [Language.SPANISH],
    "ar": [Language.SPANISH],
    "py": [Language.SPANISH],
    "uy": [Language.SPANISH],
    "us": [Language.SPANISH],
    "br": [Language.PORTUGUESE],
    "ht": [Language.HAITIAN_CREOLE, Language.FRENCH],
    "ca": [Language.FRENCH],
    "gf": [Language.FRENCH],
    "gp": [Language.FRENCH],
    "mq": [Language.FRENCH],
    # French- and Portuguese-speaking Africa, and Europe
    "sn": [Language.FRENCH],
    "ml": [Language.FRENCH],
    "bf": [Language.FRENCH],
    "ne": [Language.FRENCH],
    "ci": [Language.FRENCH],
    "gn": [Language.FRENCH],
    "bj": [Language.FRENCH],
    "tg": [Language.FRENCH],
    "cm": [Language.FRENCH],
    "ga": [Language.FRENCH],
    "cg": [Language.FRENCH],
    "cf": [Language.FRENCH],
    "mg": [Language.FRENCH],
    "re": [Language.FRENCH],
    "yt": [Language.FRENCH],
    "sc": [Language.FRENCH],
    "mz": [Language.PORTUGUESE],
    "ao": [Language.PORTUGUESE],
    "cv": [Language.PORTUGUESE],
    "gw": [Language.PORTUGUESE],
    "st": [Language.PORTUGUESE],
    "gq": [Language.SPANISH, Language.FRENCH, Language.PORTUGUESE],
    "es": [Language.SPANISH],
    "pt": [Language.PORTUGUESE],
    "fr": [Language.FRENCH],
    "be": [Language.FRENCH],
    "ch": [Language.FRENCH],
    "lu": [Language.FRENCH],
    "mc": [Language.FRENCH],
}


def languages_for(country_code: Optional[str]) -> list[Language]:
    """English, then the country's own."""
    return [Language.ENGLISH] + COUNTRY_LANGUAGES.get((country_code or "").lower(), [])
