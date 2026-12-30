"""
Which letters each language is written in.

The wrong letters are the surest sign of a bad translation, and one that needs no knowledge of
the language: a Somali text in Ethiopic letters is wrong whatever it says.
"""

import re

from app.models.schemas import Language

_SCRIPT_RANGES = {
    "latin": "A-Za-zÀ-ɏɐ-ʯḀ-ỿ",
    "arabic": "\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff",
    "ethiopic": "ሀ-᎟ⶀ-⷟",
    "devanagari": "ऀ-ॿ",
    "bengali": "ঀ-৿",
    "tamil": "஀-௿",
    "thai": "฀-๿",
    "myanmar": "က-႟",
    "han": "㐀-䶿一-鿿",
    "kana": "぀-ヿ",
    "hangul": "가-힯",
    "cyrillic": "Ѐ-ӿ",
    "hebrew": "֐-׿",
    "greek": "Ͱ-Ͽ",
}
SCRIPT_LETTERS = {name: re.compile(f"[{chars}]") for name, chars in _SCRIPT_RANGES.items()}

LATIN = frozenset({"latin"})

# Any language that is not here uses the Latin alphabet.
_LANGUAGE_SCRIPTS: dict[Language, frozenset[str]] = {
    Language.ARABIC: frozenset({"arabic"}),
    Language.URDU: frozenset({"arabic"}),
    Language.PERSIAN: frozenset({"arabic"}),
    Language.PASHTO: frozenset({"arabic"}),
    Language.HINDI: frozenset({"devanagari"}),
    Language.NEPALI: frozenset({"devanagari"}),
    Language.BENGALI: frozenset({"bengali"}),
    Language.TAMIL: frozenset({"tamil"}),
    Language.THAI: frozenset({"thai"}),
    Language.CHINESE: frozenset({"han"}),
    Language.JAPANESE: frozenset({"han", "kana"}),
}

# These marks end sentences in several scripts, though Unicode files them under one: Bengali
# uses the full stop from the Devanagari block. Removing them would remove every full stop.
_SHARED_PUNCTUATION = frozenset("।॥・")


def scripts_for(language: Language) -> frozenset[str]:
    return _LANGUAGE_SCRIPTS.get(language, LATIN)


def allowed_scripts(language: Language) -> frozenset[str]:
    """Its own, and Latin, which every advisory needs for units (km, m³/s) and magnitudes (M5.8)."""
    return scripts_for(language) | LATIN


def is_shared(char: str) -> bool:
    """Digits and shared punctuation are at home in every script. Dropping a digit would drop a number."""
    return char.isdecimal() or char in _SHARED_PUNCTUATION


def script_instruction(language: Language) -> str:
    """The rule given to the translator, such as 'Write in Devanagari script.'"""
    if language == Language.JAPANESE:
        rule = "Write in standard Japanese (kanji and kana)."
    elif language == Language.CHINESE:
        rule = "Write in Simplified Chinese characters (not Traditional)."
    else:
        (script,) = scripts_for(language)
        rule = f"Write in {script.capitalize()} script."
    if scripts_for(language) != LATIN:
        rule += (
            " Use Latin letters only for units (km, cm, °C, km/h) and abbreviations"
            " such as M for magnitude; every other word, technical terms included"
            " (magnitude, aftershock, storm surge), goes in that script."
        )
    return rule
