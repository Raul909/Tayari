"""
AI Advisory Generator — uses Groq (fast LLM inference) or falls back to template-based generation.

Generates plain-language, role-specific, multilingual advisories that tell people
what to DO, not just what the forecast IS. This is the "communicated" layer —
closing the gap between information generated and information acted upon.
"""

import asyncio
import logging
import re
import unicodedata
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.config import settings
from app.models.schemas import (
    Advisory, FloodRiskScore, ImpactAssessment, RiskLevel, UserRole, Language
)

from app.services import llm

logger = logging.getLogger(__name__)

# Try importing Groq
try:
    from groq import Groq
    HAS_GROQ = True
except ImportError:
    HAS_GROQ = False
    logger.warning("Groq SDK not installed — using template-based advisories")

# Advisory cache (risk_level + role + language → advisory)
_advisory_cache: dict[str, tuple[Advisory, datetime]] = {}
CACHE_TTL_HOURS = 6
# English-base cache (basin + risk_level + role → raw TITLE/BODY/ACTIONS block).
# Every language for the same situation translates from ONE English base, so a
# multilingual burst pays for the English generation once instead of per language
# — roughly halving Groq token use on translations (fewer quota-exhaustion
# template fallbacks) and keeping all language versions mutually consistent. Kept
# separate from _advisory_cache so it never interferes with the user-facing
# English advisory (which also carries a voice note).
_english_base_cache: dict[str, tuple[str, datetime]] = {}
# Template fallbacks are served only while Groq is unavailable. Cache them for a
# short window (not the full 6 h) so a transient outage or rate-limit doesn't
# poison the cache with a degraded template long after the LLM has recovered.
TEMPLATE_CACHE_TTL_MINUTES = 20


# How each language is named to the model. The native name rides along so the
# model cannot confuse, say, Filipino with a Philippine regional language.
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

# Correct, safety-critical flood vocabulary, handed to the translator up front.
# General models have rendered "flood" and "people" as unrelated words in East
# African languages, so the words a native reader expects are given, not hoped for.
FLOOD_GLOSSARY = {
    Language.ARABIC: "flood = 'فيضان'; people = 'أشخاص'; boats = 'قوارب'; schools = 'مدارس'; health facilities = 'مرافق صحية'; markets = 'أسواق'",
    # Somali & Swahili terms are taken from the repo's human-reviewed advisory
    # templates below, so the model is steered to the exact vocabulary a native
    # reader expects rather than a plausible-but-wrong synonym.
    Language.SOMALI: "flood = 'daad'; people = 'dad'; river = 'webi'; livestock = 'xoolo'; boats = 'doonyo'; schools = 'dugsiyo'; health facilities = 'xarumo caafimaad'; markets = 'suuqyo'; high ground = 'dhul sare'",
    Language.SWAHILI: "flood = 'mafuriko'; people = 'watu'; river = 'mto'; livestock = 'mifugo'; boats = 'mashua'; schools = 'shule'; health facilities = 'vituo vya afya'; markets = 'masoko'; high ground = 'ardhi ya juu'",
}

# Who the reader is, for the model. Hazard-neutral on purpose: these are shared
# by every hazard, the assistant and the basin chat, and an earthquake advisory
# written for "a resident of the river floodplain" is advice for someone else.
# The flood prompt adds the river itself.
ROLE_DESCRIPTIONS = {
    UserRole.GENERAL: "a resident of the area",
    UserRole.FARMER: "a small-scale farmer who grows crops and keeps some livestock",
    UserRole.PASTORALIST: "a pastoralist herder who moves livestock between grazing land and water points",
    UserRole.FISHER: "a fisher or boat operator who works on the sea, a lake or a river and keeps a boat and gear at the shore",
    UserRole.OUTDOOR_WORKER: "a daily-wage outdoor worker (construction, farm labour, street vending or delivery) who cannot easily stop work",
    UserRole.DRIVER: "a bus, truck, taxi, motorbike-taxi or delivery driver who spends the day on the roads",
    UserRole.TRADER: "a shopkeeper or market trader with stock, a stall or a small shop to protect",
    UserRole.HEALTH_WORKER: "a nurse, doctor or community health worker at a clinic or hospital",
    UserRole.TEACHER: "a teacher or head teacher responsible for students' safety and school property",
    UserRole.STUDENT: "a student or young person",
    UserRole.CAREGIVER: "a parent or carer responsible for young children, elderly relatives or someone with a disability at home",
    UserRole.TRAVELLER: "a visitor or traveller who does not know the area, its warning signs or its evacuation routes",
    UserRole.COMMUNITY_LEADER: "a village or neighbourhood leader who informs and organises their community",
    UserRole.COUNTY_OFFICER: "a local government or disaster management officer (district, county or municipality) who coordinates emergency response",
}


# ── Translation quality guard ────────────────────────────────────────────────
# The general translation LLM occasionally leaks the source language or a stray
# foreign-script token into the output — e.g. dropping a Chinese "发生" into an
# Arabic advisory, or leaving "within 2 days" untranslated in Somali. HF no
# longer serves NLLB through any inference provider, so every non-English
# advisory depends on the Groq translator. These helpers detect such leaks (to
# trigger a stricter re-translation) and, as a last resort, strip any character
# from a script the target language does not use — so a foreign glyph can never
# reach a reader at the moment it matters most.
#
# Which scripts are "foreign" depends on the target: Devanagari is the whole
# point of a Hindi advisory and noise in a Spanish one. So the guard knows the
# writing system of every language Tayari serves, and every script a model has
# been seen to leak.

_SCRIPT_RANGES = {
    "latin": "A-Za-zÀ-ɏɐ-ʯḀ-ỿ",
    "arabic": "؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿",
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
_SCRIPT_RE = {name: re.compile(f"[{chars}]") for name, chars in _SCRIPT_RANGES.items()}

# The writing system(s) each language is written in. Anything not listed is
# written in Latin script. The general LLM has produced Ge'ez-script
# pseudo-Tigrinya when asked for a Latin-script language, so the script itself
# is a strong, deterministic correctness signal.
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
_LATIN = frozenset({"latin"})

# How the script rule is phrased to the translator.
_SCRIPT_NAMES = {
    "latin": "Latin",
    "arabic": "Arabic",
    "ethiopic": "Ge'ez (Ethiopic)",
    "devanagari": "Devanagari",
    "bengali": "Bengali",
    "tamil": "Tamil",
    "thai": "Thai",
    "myanmar": "Myanmar",
    "han": "Simplified Chinese characters",
}


def scripts_for(language: Language) -> frozenset[str]:
    """The script(s) an advisory in `language` is written in."""
    return _LANGUAGE_SCRIPTS.get(language, _LATIN)


def _script_instruction(language: Language) -> str:
    """The translator's script rule, e.g. 'Write in Devanagari script.'"""
    if language == Language.JAPANESE:
        rule = "Write in standard Japanese (kanji and kana)."
    elif language == Language.CHINESE:
        rule = "Write in Simplified Chinese characters (not Traditional)."
    else:
        (script,) = scripts_for(language)
        rule = f"Write in {_SCRIPT_NAMES.get(script, script)} script."
    if scripts_for(language) != _LATIN:
        rule += (
            " Use Latin letters only for units (km, cm, °C, km/h) and abbreviations"
            " such as M for magnitude; every other word, technical terms included"
            " (magnitude, aftershock, storm surge), goes in that script."
        )
    return rule


def _allowed_scripts(language: Language) -> frozenset[str]:
    """
    Scripts that may appear in an advisory in `language`: its own, plus Latin,
    which every advisory needs for units (km, m³/s) and magnitudes (M5.8).
    Latin words beyond those are flagged by `_untranslated_latin`, not removed:
    deleting a word would change the sentence.
    """
    return scripts_for(language) | _LATIN


# Punctuation Unicode files under one script but several scripts share. The
# danda ends sentences in Bengali as well as Hindi, yet lives in the
# Devanagari block; stripping it would remove every full stop from Bengali.
_SHARED_PUNCTUATION = frozenset("।॥・")


def _is_shared(char: str) -> bool:
    """Digits and shared punctuation belong to every script."""
    return char.isdecimal() or char in _SHARED_PUNCTUATION


def _foreign_chars(text: str, language: Language) -> list[str]:
    """
    Characters from a script `language` does not use. Digits are never foreign:
    an Urdu advisory may write 95 as ۹۵, and stripping digits would drop a
    number from a safety message.
    """
    allowed = _allowed_scripts(language)
    found: list[str] = []
    for name, rx in _SCRIPT_RE.items():
        if name in allowed:
            continue
        found += [c for c in rx.findall(text) if not _is_shared(c)]
    return found


def _letter_census(text: str) -> dict[str, int]:
    """Letters per script, ignoring digits."""
    return {
        name: sum(1 for c in rx.findall(text) if not _is_shared(c))
        for name, rx in _SCRIPT_RE.items()
    }


# Logographic scripts carry a word in one or two characters, so a complete
# Chinese translation has far fewer characters than its English source has
# letters. The content-missing floor has to know that, or every Chinese
# advisory would be rejected as empty.
_DENSE_SCRIPTS = frozenset({"han"})


# When a translation is unusable even after the stricter retry (wrong script,
# looping, English left in), or the only model that writes the language well is
# unavailable, the advisory is delivered in a second language the same readers
# commonly read. Without an entry here, that is English. An unreadable
# "translation" in a warning is worse than a readable second language.
FALLBACK_LANGUAGE = {
    Language.HAITIAN_CREOLE: Language.FRENCH,
    Language.PASHTO: Language.PERSIAN,      # Dari is Afghanistan's other national language
    Language.NEPALI: Language.HINDI,        # same script; widely read in Nepal
}

# Languages only the primary model writes safely. The fallback models failed
# them in the accuracy evaluation (docs/language-accuracy.md): Somali turned
# "more aftershocks are likely" into "strong earthquakes are possible", Nepali
# told readers 15 cm of moving water "can make you feel safe". When the primary
# model is unavailable these get a human-written template or FALLBACK_LANGUAGE.
PRIMARY_MODEL_ONLY = frozenset({
    Language.SOMALI,
    Language.INDONESIAN,
    Language.PASHTO,
    Language.NEPALI,
    Language.THAI,
    Language.HAITIAN_CREOLE,
})

# The models docs/language-accuracy.md measured as translators. The chain's last
# fallback (Qwen) only ever translated back into English, and sometimes handed
# the text back untranslated, so it writes English advice but never translates.
PRIMARY_TRANSLATOR = "openai/gpt-oss-120b"
FALLBACK_TRANSLATOR = "openai/gpt-oss-20b"


def translators_for(language: Language) -> frozenset[str]:
    """The models allowed to translate into `language`, per the evaluation."""
    if language in PRIMARY_MODEL_ONLY:
        return frozenset({PRIMARY_TRANSLATOR})
    return frozenset({PRIMARY_TRANSLATOR, FALLBACK_TRANSLATOR})


# The only languages the offline template fallback is actually written in. Every
# other language, when the LLM is unavailable, is delivered in one of these.
TEMPLATE_LANGUAGES = {Language.ENGLISH, Language.SOMALI, Language.SWAHILI}


def _delivered_template_language(language: Language) -> Language:
    """
    Which language the template fallback can *honestly* deliver for a request.

    Templates exist only in English, Somali and Swahili. For any other language
    we prefer its fallback language when we have a template for it, otherwise
    English. The returned language is what the Advisory is *labelled* with, so
    the UI shows the right language, picks the right text direction, and the
    voice layer picks the right TTS voice — instead of, say, English text
    tagged "Bengali".
    """
    if language in TEMPLATE_LANGUAGES:
        return language
    regional = FALLBACK_LANGUAGE.get(language)
    if regional in TEMPLATE_LANGUAGES:
        return regional
    return Language.ENGLISH


class TranslationQualityError(RuntimeError):
    """Raised when a translation is unusable even after a corrective retry."""

    def __init__(self, language: Language, leaks: list[str]):
        super().__init__(f"unusable translation into {language}: {leaks[:8]}")
        self.language = language
        self.leaks = leaks


class TranslatorUnavailable(TranslationQualityError):
    """No model measured as safe for this language answered."""

    def __init__(self, language: Language):
        super().__init__(language, ["(no measured translator available)"])


# Distinctive English words that should never survive translation into another
# language. Used ONLY to decide whether to retry (never to strip), so an
# occasional false positive costs one extra API call, not a corrupted advisory.
_ENGLISH_LEAK_WORDS = frozenset({
    "within", "days", "river", "flow", "normal", "water", "people", "flood",
    "warning", "level", "risk", "your", "will", "livestock", "grain", "ground",
    "prepare", "move", "expected", "threshold", "discharge", "between", "flooding",
    "rising", "falling", "evacuate", "evacuation", "immediately", "boats",
    # Weekday and month names are the most common untranslated leak in the danger
    # window ("between Thursday and Saturday"). The translation prompt explicitly
    # forbids them, so catching them here triggers the corrective retry it expects.
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "june", "july", "august",
    "september", "october", "november", "december",
    # High-value safety words that have leaked in real output ("imminent" survived
    # into a Somali advisory).
    "imminent", "evacuated", "shelter", "danger", "dangerous", "emergency",
    "rescue", "damage", "elderly", "children", "family", "families", "homes",
    "houses", "safety", "urgent", "secure", "relocate", "harvest", "crops",
    "seeds", "documents", "supplies", "medicine", "hospital", "clinic", "clinics",
    "bridge", "bridges", "drinking", "shelters", "downstream", "upstream",
    # The other hazards' vocabulary, which leaked once the advisories covered
    # more than floods ("magnitude 7.1" survived into a Bengali advisory).
    "earthquake", "earthquakes", "aftershock", "aftershocks", "magnitude",
    "shaking", "storm", "surge", "winds", "heatwave", "heatstroke", "wildfire",
    "landslide", "landslides", "volcano", "eruption", "ashfall", "drought",
    "waterproof", "strong", "possible",
})

# Latin-letter tokens an advisory in a non-Latin script keeps: units. Anything
# else in Latin letters is English left untranslated, which a word list can
# only ever partly catch, except the abbreviations the English source uses.
_LATIN_UNITS = frozenset({"km", "cm", "mm", "kg", "mph", "kmh", "hpa"})

# Words on that list that are also ordinary words in a Latin-script target
# language ("hospital" is Spanish, "danger" is French, "level" is how
# Indonesia names its volcano alert levels). Flagging them would send a correct
# translation back with an order to remove a correct word.
_NATIVE_HOMOGRAPHS: dict[Language, frozenset[str]] = {
    Language.SPANISH: frozenset({"normal", "hospital"}),
    Language.PORTUGUESE: frozenset({"normal", "hospital", "magnitude"}),
    Language.FRENCH: frozenset({
        "normal", "danger", "urgent", "documents", "grain", "imminent", "magnitude", "possible",
    }),
    Language.INDONESIAN: frozenset({"normal", "level"}),
    # Filipino borrows these as ordinary words: Philippine bulletins write
    # "lindol na may magnitude 5.8", "storm surge", "waterproof na bag".
    Language.FILIPINO: frozenset({"normal", "storm", "surge", "magnitude", "waterproof"}),
    Language.TURKISH: frozenset({"normal"}),
}

_LABELS_RE = re.compile(r"^\s*(TITLE|BODY|ACTIONS)\s*:", re.IGNORECASE | re.MULTILINE)


def _ascii_digits(text: str) -> str:
    """Every decimal digit, in any script (٩, ९, ৯, ๙, ９…), as its ASCII digit."""
    return "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


def _digit_groups(text: str) -> set[str]:
    """
    Normalized digit groups ("100,000" → "100000") for number preservation.
    Handles digits in every script and the Arabic thousands/decimal separators
    (U+066C/U+066B), so "١٠٠٬٠٠٠" equals "100,000" and "१००" equals "100".
    """
    normalized = _ascii_digits(text)
    return {re.sub(r"[,.٫٬  ]", "", g)
            for g in re.findall(r"\d[\d,.٫٬  ]*", normalized)}


# A model that cannot write a language often loops: Afar came back as one word
# repeated hundreds of times ("kaadheeyaa kaadheeyaa kaadheeyaa…") until the
# token limit cut the advice off. Fluent-looking at a glance, useless to read.
_REPEAT_RE = re.compile(r"(\S.{1,40}?)(?:\s*\1){5,}", re.DOTALL)


def _looks_degenerate(text: str) -> bool:
    """True for looping output: one unit repeated back to back, or one word everywhere."""
    match = _REPEAT_RE.search(text)
    if match and any(c.isalpha() for c in match.group(1)):
        return True
    words = re.findall(r"\w{4,}", text.lower())
    if len(words) >= 30:
        _, count = Counter(words).most_common(1)[0]
        if count >= 12 and count > 0.2 * len(words):
            return True
    return False


def _untranslated_latin(
    content: str, language: Language, english_source: Optional[str] = None
) -> list[str]:
    """
    Latin-letter words left in an advisory written in another script: in
    Bengali, Hindi or Arabic text every such word is English the model did not
    translate. Units (km, cm), single letters (M in M7.1, C in °C) and
    abbreviations the English source itself uses (USGS) are expected.
    """
    if _LATIN <= scripts_for(language):
        return []
    abbreviations = set(re.findall(r"\b[A-Z][A-Z0-9]+\b", english_source or ""))
    found: list[str] = []
    for word in re.findall(r"[A-Za-z]+", content):
        if len(word) == 1 or word.lower() in _LATIN_UNITS or word in abbreviations:
            continue
        if word not in found:
            found.append(word)
    return found


def _translation_leaks(
    text: str, language: Language, english_source: Optional[str] = None
) -> tuple[list[str], list[str]]:
    """
    Inspect a translation into `language` and return `(hard, soft)` problem
    lists — both empty when the text looks clean.

    HARD problems mean the text is unusable and retrying is pointless (the model
    simply can't write this language): the content is written in the wrong
    script, it was left in English, or it has almost no words at all (Daasanach
    came back as bare punctuation). The caller should fall back to another
    language.

    SOFT problems are fixable blemishes worth one corrective retry: characters
    from a script the language does not use, distinctive English words
    surviving in the content, or numbers from the source that went missing. The
    English TITLE/BODY/ACTIONS labels are stripped first — those stay by design.

    English targets are never flagged — there is nothing to translate into.
    """
    if language == Language.ENGLISH:
        return [], []

    content = _LABELS_RE.sub("", text)
    hard: list[str] = []
    soft: list[str] = []

    counts = _letter_census(content)
    total_letters = sum(counts.values())
    own = scripts_for(language)
    own_letters = sum(counts[s] for s in own)

    if english_source is not None:
        src_letters = len(re.findall(r"[A-Za-z]", _LABELS_RE.sub("", english_source)))
        # A real translation has letters in the same order of magnitude as its
        # source. Bare punctuation/digits (what "Daasanach" actually produced)
        # falls far below any reasonable floor, and a model that runs on and
        # on far above it.
        floor = 0.08 if own & _DENSE_SCRIPTS else 0.2
        if src_letters >= 80 and total_letters < floor * src_letters:
            hard.append(f"(content-missing: {total_letters} letters for a {src_letters}-letter source)")
        if src_letters >= 80 and total_letters > 4 * src_letters:
            hard.append(f"(runaway: {total_letters} letters for a {src_letters}-letter source)")

        # Output that is the English source handed back. The model did this
        # for Dinka and Luhya even after the stricter retry, and for a
        # Latin-script language nothing else here notices: the script is
        # right, and the leaked words only ever asked for a retry.
        src_words = set(re.findall(r"[a-z]{4,}", _LABELS_RE.sub("", english_source).lower()))
        out_words = re.findall(r"[a-z]{4,}", content.lower())
        if len(out_words) >= 10:
            shared = sum(1 for w in out_words if w in src_words) / len(out_words)
            if shared > 0.5:
                hard.append(f"(untranslated: {shared:.0%} of the words are the English source's)")

        # The actions are the part a reader acts on. Losing all of them leaves
        # a warning with no advice; losing one can drop the one that matters
        # ("do not walk through moving water").
        _, src_body, src_actions = _split_advisory_text(english_source)
        _, body, actions = _split_advisory_text(text)
        if src_body and not body:
            hard.append("(body missing)")
        if src_actions and not actions:
            hard.append("(actions missing)")
        elif len(actions) < len(src_actions):
            soft.append(f"(actions dropped: {len(actions)} of {len(src_actions)})")

    if _looks_degenerate(content):
        hard.append("(degenerate: repeated text)")

    if total_letters >= 20:
        if own == _LATIN:
            # A Latin-script language written mostly in another script.
            if total_letters - own_letters > 0.3 * total_letters:
                hard.append(f"(wrong-script: {counts} but {language} is written in latin)")
        else:
            # A non-Latin language may carry some Latin (units, place names),
            # but a text that is mostly Latin was not translated, and one that
            # is mostly a third script was translated into the wrong language.
            foreign = total_letters - own_letters - counts["latin"]
            if own_letters < 0.5 * total_letters or foreign > 0.3 * total_letters:
                hard.append(f"(wrong-script: {counts} but {language} is written in {'/'.join(sorted(own))})")

    soft += sorted(set(_foreign_chars(text, language)))
    lowered = content.lower()
    native = _NATIVE_HOMOGRAPHS.get(language, frozenset())
    english = sorted({
        w for w in re.findall(r"[a-z]{3,}", lowered)
        if w in _ENGLISH_LEAK_WORDS and w not in native
    })
    soft += english
    soft += [w for w in _untranslated_latin(content, language, english_source)
             if w.lower() not in english]

    if english_source is not None:
        missing = _digit_groups(english_source) - _digit_groups(text)
        soft += [f"(number dropped: {n})" for n in sorted(missing)]

    return hard, soft


def _sanitize_translation(text: str, language: Language) -> str:
    """
    Last-resort cleanup applied to every non-English advisory: drop any
    character from a script the language does not use that survived
    translation (and any retry), then tidy the whitespace the removal leaves
    behind. Digits are always kept.
    """
    if language == Language.ENGLISH:
        return text
    allowed = _allowed_scripts(language)
    cleaned = text
    for name, rx in _SCRIPT_RE.items():
        if name not in allowed:
            cleaned = rx.sub(lambda m: m.group(0) if _is_shared(m.group(0)) else "", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r" +\n", "\n", cleaned)
    return cleaned


async def generate_advisory(
    risk: FloodRiskScore,
    impact: ImpactAssessment,
    basin_name: str,
    river_name: str,
    country: str,
    role: UserRole = UserRole.GENERAL,
    language: Language = Language.ENGLISH,
) -> Advisory:
    """
    Generate an AI-powered advisory for a specific audience.

    Tries the Groq API first, falls back to templates if unavailable.

    Args:
        risk: Current flood risk score
        impact: Impact assessment data
        basin_name: Human-readable basin name
        river_name: River name
        country: Country name
        role: Target audience role
        language: Target language

    Returns:
        Advisory with title, body, and specific actions
    """
    # Check the in-memory cache first (fastest), then the database-backed one —
    # the memory cache dies with every restart, and on the free Render tier the
    # process restarts at least daily, so without the DB layer every morning's
    # first user would pay the full two-step LLM pipeline per language and role.
    cache_key = f"{risk.basin_id}_{risk.risk_level}_{role}_{language}"
    if cache_key in _advisory_cache:
        cached_advisory, cached_time = _advisory_cache[cache_key]
        # AI advisories get the full window; a cached template gets a short one so
        # the next request after Groq recovers regenerates a real AI advisory.
        max_age = (
            timedelta(hours=CACHE_TTL_HOURS) if cached_advisory.ai_generated
            else timedelta(minutes=TEMPLATE_CACHE_TTL_MINUTES)
        )
        if datetime.utcnow() - cached_time < max_age:
            return cached_advisory

    persisted = await _load_persisted_advisory(cache_key)
    if persisted is not None:
        advisory_db, age = persisted
        if age < timedelta(hours=CACHE_TTL_HOURS):
            _advisory_cache[cache_key] = (advisory_db, datetime.utcnow() - age)
            return advisory_db

    # Try Groq API (fast LLM inference)
    if HAS_GROQ and settings.groq_api_key:
        try:
            advisory = await _generate_with_groq(
                risk, impact, basin_name, river_name, country, role, language
            )
            _advisory_cache[cache_key] = (advisory, datetime.utcnow())
            await _store_persisted_advisory(cache_key, advisory)
            return advisory
        except Exception as e:
            logger.error(f"Groq advisory generation failed: {e}")
            # Stale-if-error: a previously generated advisory for the SAME risk
            # level (it's part of the key) beats a generic template. Capped at
            # 7 days so we never serve something truly ancient.
            if persisted is not None and persisted[1] < timedelta(days=7):
                logger.warning(f"Serving stale persisted advisory for {cache_key}")
                return persisted[0]

    # Fall back to templates
    advisory = _generate_template_advisory(
        risk, impact, basin_name, river_name, country, role, language
    )
    _advisory_cache[cache_key] = (advisory, datetime.utcnow())
    return advisory


async def _load_persisted_advisory(
    cache_key: str,
) -> Optional[tuple[Advisory, timedelta]]:
    """
    Load an advisory from the database cache, returning it with its age, or
    None. Any DB problem is swallowed — the cache is an accelerator, and a
    broken table must never break advisory generation itself.
    """
    try:
        from app.db import SessionLocal
        from app.models.db_models import AdvisoryCacheORM

        async with SessionLocal() as session:
            row = await session.get(AdvisoryCacheORM, cache_key)
            if row is None:
                return None
            advisory = Advisory.model_validate_json(row.advisory_json)
            created = row.created_at
            if created.tzinfo is None:  # SQLite returns naive datetimes
                created = created.replace(tzinfo=timezone.utc)
            age = datetime.now(timezone.utc) - created
            return advisory, age
    except Exception as e:
        logger.warning(f"Advisory DB cache read failed ({e}); ignoring")
        return None


async def _store_persisted_advisory(cache_key: str, advisory: Advisory) -> None:
    """Upsert an AI-generated advisory into the database cache (best-effort)."""
    if not advisory.ai_generated:
        return  # templates are instant to regenerate; no point persisting them
    try:
        from app.db import SessionLocal
        from app.models.db_models import AdvisoryCacheORM

        async with SessionLocal() as session:
            row = await session.get(AdvisoryCacheORM, cache_key)
            if row is None:
                row = AdvisoryCacheORM(cache_key=cache_key)
                session.add(row)
            row.advisory_json = advisory.model_dump_json()
            row.created_at = datetime.now(timezone.utc)
            await session.commit()
    except Exception as e:
        logger.warning(f"Advisory DB cache write failed ({e}); ignoring")


def _english_base_key(risk: FloodRiskScore, role: UserRole) -> str:
    """Cache key for the English base shared by every language of one situation."""
    return f"{risk.basin_id}_{risk.risk_level}_{role}"


def _advisory_to_block(advisory: Advisory) -> str:
    """Render a parsed Advisory back into the TITLE/BODY/ACTIONS block a translator expects."""
    lines = [f"TITLE: {advisory.title}", f"BODY: {advisory.body}", "ACTIONS:"]
    lines += [f"- {a}" for a in advisory.actions]
    return "\n".join(lines)


async def _get_cached_english_block(risk: FloodRiskScore, role: UserRole) -> Optional[str]:
    """
    Return a cached AI English advisory (as a TITLE/BODY/ACTIONS block) to reuse
    as a translation source, or None. Checks the in-memory base cache first, then
    reuses any English advisory a user already requested (persisted in the DB, so
    the base survives process restarts). Only AI-generated English is reused — a
    template base would translate its label-style title oddly.
    """
    key = _english_base_key(risk, role)
    hit = _english_base_cache.get(key)
    if hit and datetime.utcnow() - hit[1] < timedelta(hours=CACHE_TTL_HOURS):
        return hit[0]
    en_key = f"{risk.basin_id}_{risk.risk_level}_{role}_{Language.ENGLISH}"
    persisted = await _load_persisted_advisory(en_key)
    if persisted is not None:
        advisory_db, age = persisted
        if advisory_db.ai_generated and age < timedelta(hours=CACHE_TTL_HOURS):
            block = _advisory_to_block(advisory_db)
            _english_base_cache[key] = (block, datetime.utcnow() - age)
            return block
    return None


async def _generate_with_groq(
    risk: FloodRiskScore,
    impact: ImpactAssessment,
    basin_name: str,
    river_name: str,
    country: str,
    role: UserRole,
    language: Language,
) -> Advisory:
    """Generate advisory using Groq API (fast LLM inference) with a Two-Step Pipeline."""
    client = llm.client()

    features = risk.model_features or {}
    hydrology_lines = []
    if features.get("discharge_current"):
        hydrology_lines.append(f"- River flow now: {features['discharge_current']:.0f} m³/s")
    if features.get("discharge_flood_ratio"):
        hydrology_lines.append(f"- Water is at {features['discharge_flood_ratio'] * 100:.0f}% of the level that floods the plain")
    if features.get("discharge_anomaly"):
        hydrology_lines.append(f"- Flow vs normal for this time of year: {features['discharge_anomaly']:.1f}× the historical median")
    if features.get("discharge_trend_3d") is not None:
        trend = features["discharge_trend_3d"]
        direction = "RISING" if trend > 0 else ("FALLING" if trend < 0 else "STEADY")
        hydrology_lines.append(f"- 3-day trend: {direction} ({trend:+.0f} m³/s per day)")
    if features.get("discharge_forecast_max"):
        hydrology_lines.append(f"- Highest forecast flow in next 7 days: {features['discharge_forecast_max']:.0f} m³/s")
    hydrology = "\n".join(hydrology_lines) if hydrology_lines else "- (no gauge detail available)"

    peak_day = (
        max(range(len(risk.probabilities_7day)), key=lambda i: risk.probabilities_7day[i]) + 1
        if risk.probabilities_7day else None
    )

    # STEP 1: Obtain the English base advisory. For a non-English request, reuse a
    # cached English base for this basin/risk/role when one exists — so a
    # multilingual burst generates the English once and every language translates
    # from the same source (halves translation token cost; keeps versions
    # consistent). Falls through to a fresh generation when nothing is cached.
    english_text = None
    if language != Language.ENGLISH:
        try:
            english_text = await _get_cached_english_block(risk, role)
        except Exception as e:
            logger.warning(f"English-base cache lookup failed ({e}); regenerating")

    if english_text is None:
        english_prompt = f"""You are the advisory writer for Tayari, a flood early-warning system for East Africa.
SITUATION — {basin_name} ({river_name}, {country}), {datetime.utcnow():%d %b %Y}:
- Risk level: {risk.risk_level.value} | Probability of flooding (next 3 days): {risk.probability * 100:.0f}%
- Day-by-day probability (next 7 days): {', '.join(f'D{i+1}: {p*100:.0f}%' for i, p in enumerate(risk.probabilities_7day))}
- Highest-risk day: {'Day ' + str(peak_day) if peak_day else 'unknown'} | Estimated days until flood threshold is crossed: {risk.threshold_exceedance_days if risk.threshold_exceedance_days is not None else 'not expected in forecast window'}

RIVER BEHAVIOUR:
{hydrology}

EXPOSURE (within the {impact.flood_zone_km} km flood zone):
- {impact.estimated_population_at_risk:,} people, {impact.schools_at_risk} schools, {impact.clinics_at_risk + impact.hospitals_at_risk} health facilities, {impact.markets_at_risk} markets

READER: {ROLE_DESCRIPTIONS[role]}, living or working near the {river_name}. Write in English.
RULES:
1. TITLE — max 10 words, specific to this river and moment, not a generic label.
2. BODY — 3–5 short sentences. Lead with the single most important fact. Give the danger window primarily as a concrete number of days from today ("within 2 days", "over the next 3 days"), not vague soon-language; you may add the weekday in brackets, but the day-count is the main phrasing (numbers stay accurate in every translation, weekday names often do not). Translate one or two numbers into meaning a non-expert feels (e.g. "the river is already carrying twice its normal water"). Never dump all the statistics. No jargon, no panic, no exclamation marks, no emoji.
3. ACTIONS — 3 to 5, ordered by urgency. Each starts with a verb, is doable within 24–48 hours with local resources, and is tailored to the reader's role (a farmer moves grain and livestock; an officer pre-positions boats and alerts clinics). At most ONE information-type action. Banned phrases: "stay informed", "be prepared", "monitor the situation", "stay tuned", "remain vigilant".
4. Tone must match risk. If the trend is FALLING or the risk is easing, say so honestly.

Format your response EXACTLY as:
TITLE: [title]
BODY: [body paragraph]
ACTIONS:
- [action 1]
- [action 2]
- [action 3]
"""
        english_text = await asyncio.to_thread(
            llm.complete, client, [{"role": "user", "content": english_prompt}],
            max_tokens=1024, temperature=0.7,
        )
        # Cache this English base so sibling-language requests for the same
        # situation reuse it instead of regenerating it.
        _english_base_cache[_english_base_key(risk, role)] = (
            english_text, datetime.utcnow()
        )

    # The language the reader actually receives. Usually the requested one, but
    # for languages the model provably cannot write (see FALLBACK_LANGUAGE) it
    # becomes the basin's regional lingua franca rather than gibberish.
    delivered = language

    if language == Language.ENGLISH:
        final_text = english_text
    else:
        final_text = None

        # STEP 2a: Prefer HF NLLB-200 for the languages it covers — it's built
        # for these low-resource languages and avoids the cross-language token
        # leaks the general LLM occasionally produces. Any failure falls through
        # to the Groq translator below, so behaviour never regresses. Imported
        # lazily (like voice) so `requests` never becomes a startup dependency.
        from app.services import hf_translate

        if hf_translate.supports(language):
            try:
                final_text = await _translate_via_nllb(english_text, language)
            except Exception as e:
                logger.warning(
                    f"NLLB translation failed for {language}; falling back to Groq: {e}"
                )
                final_text = None

        # STEP 2b: Groq translation — the path every language takes while no
        # Hugging Face token is configured, and the one the accuracy
        # evaluation (docs/language-accuracy.md) measured.
        if final_text is None:
            try:
                final_text = await _translate_with_groq(client, english_text, language)
            except TranslationQualityError as e:
                # The written template in the reader's own language (Somali)
                # beats the English the model wrote for the same situation.
                if isinstance(e, TranslatorUnavailable) and language in TEMPLATE_LANGUAGES:
                    raise
                # Unusable after the retry (looping, wrong script), or the only
                # model that writes this language well is unavailable. Deliver
                # the second language its readers read instead: accurate and
                # readable beats mother-tongue nonsense in a flood warning.
                delivered = FALLBACK_LANGUAGE.get(language, Language.ENGLISH)
                logger.warning(
                    f"Unusable {language} translation ({e.leaks[:4]}); "
                    f"delivering {delivered} instead"
                )
                if delivered == Language.ENGLISH:
                    final_text = english_text
                else:
                    try:
                        final_text = await _translate_with_groq(
                            client, english_text, delivered
                        )
                    except TranslationQualityError:
                        delivered = Language.ENGLISH
                        final_text = english_text

        # STEP 3: Final scrub — strip any forbidden-script glyph that slipped
        # through translation and the retry, guarding every path above at once.
        final_text = _sanitize_translation(final_text, delivered)

    advisory = _parse_advisory_response(final_text, risk, role, delivered, ai_generated=True)
    
    # Check for custom voice note or generate TTS
    from app.services.voice import get_or_generate_voice_note
    advisory = await get_or_generate_voice_note(advisory)

    return advisory


def _split_advisory_text(text: str) -> tuple[str, str, list[str]]:
    """
    Pull the title, body, and action lines out of a TITLE/BODY/ACTIONS block.

    Shares the parsing rules of _parse_advisory_response but returns the raw
    strings so each can be translated on its own (NLLB is a sentence-level model
    and mangles the structured labels if handed the whole block at once).
    """
    title, body, actions = "", "", []
    current = None
    for line in text.strip().split("\n"):
        line = line.strip()
        if line.upper().startswith("TITLE:"):
            title = line[6:].strip()
            current = "title"
        elif line.upper().startswith("BODY:"):
            body = line[5:].strip()
            current = "body"
        elif line.upper().startswith("ACTIONS:"):
            current = "actions"
        elif current == "body" and line and not line.startswith("-"):
            body += " " + line
        elif current == "actions" and line.startswith("-"):
            actions.append(line[1:].strip())
        elif current == "actions" and line:
            actions.append(line)
    return title, body, actions


async def _translate_via_nllb(english_text: str, language: Language) -> str:
    """
    Translate an English advisory into `language` with NLLB, field by field,
    then rebuild the TITLE/BODY/ACTIONS block (labels stay English so the
    downstream parser still works). Raises if the English text can't be parsed
    or NLLB fails — the caller then falls back to the Groq translator.
    """
    from app.services import hf_translate

    title, body, actions = _split_advisory_text(english_text)
    if not title and not body:
        raise RuntimeError("Could not parse English advisory for NLLB translation")

    fields = [title, body, *actions]
    translated = await hf_translate.translate_fields(fields, language)
    t_title, t_body, t_actions = translated[0], translated[1], translated[2:]

    lines = [f"TITLE: {t_title}", f"BODY: {t_body}", "ACTIONS:"]
    lines += [f"- {a}" for a in t_actions]
    return "\n".join(lines)


async def _translate_with_groq(client, english_text: str, language: Language) -> str:
    """
    Translate an English advisory into `language` via the Groq LLM, checking the
    result for source-language / foreign-script leaks and retrying once with a
    stricter prompt if any are found. A general LLM occasionally leaves English
    words in or drops a stray foreign glyph; one corrective pass clears almost
    all of these before the sanitizer (in the caller) catches the rest.
    """
    translated = await _run_groq_translation(client, english_text, language)
    hard, soft = _translation_leaks(translated, language, english_source=english_text)
    if hard or soft:
        logger.warning(
            f"Groq translation into {language} leaked {(hard + soft)[:8]}; retrying stricter"
        )
        translated = await _run_groq_translation(
            client, english_text, language, leaked=hard + soft
        )
        hard, _ = _translation_leaks(translated, language, english_source=english_text)
        # Soft blemishes after a retry are tolerated (the sanitizer still strips
        # forbidden glyphs); a persistent HARD failure means the model cannot
        # write this language and the caller must fall back.
        if hard:
            raise TranslationQualityError(language, hard)
    return translated


async def _run_groq_translation(
    client, english_text: str, language: Language, leaked: Optional[list[str]] = None
) -> str:
    """One Groq translation call. `leaked` marks a corrective retry (see caller)."""
    lang_name = LANGUAGE_NAMES[language]
    glossary = FLOOD_GLOSSARY.get(language, "")
    translate_prompt = f"""You are a professional translator. Translate the following hazard advisory into natural, fluent {lang_name}, the way a careful local newspaper or radio station would write it. This is a life-safety message, so accuracy matters more than style.
RULES:
1. Translate the MEANING faithfully and completely. Do not add, remove, exaggerate, or change any fact. Do not paraphrase freely — stay true to the source.
2. Leave NO English word in the output — not one (e.g. "Thursday", "imminent", "evacuate", "river" must all become {lang_name} words).
3. Keep every number exactly as given, as digits (e.g. 50,000; 126%; 95%). Never spell numbers out, drop them, round them, or regroup them into other units (no 万, lakh or crore).
4. Weekday and month names: use the correct, standard {lang_name} name. If you are not certain of it, instead write the number of days already given in the text — never invent, transliterate, or guess a date word (writing a wrong day is dangerous).
5. Write place names and river/basin names the way they are normally written in {lang_name}; never translate a proper name into an unrelated word.
6. Keep the labels "TITLE:", "BODY:", and "ACTIONS:" in English exactly as shown, and translate ALL the text after each of them, including the whole title line (it is a headline, not a name).
7. {_script_instruction(language)} Never emit a character from any other writing system.
8. Keep every "do not" and "never" as a clear prohibition. A reversed instruction is the most dangerous possible error."""
    if glossary:
        translate_prompt += f"""
9. Use this exact, life-critical vocabulary (using a wrong word here can cost lives): {glossary}"""
    translate_prompt += "\n"
    if leaked:
        translate_prompt += f"""
Your previous attempt was REJECTED: it left these non-{LANGUAGE_NAMES[language]} tokens in the output: {', '.join(leaked[:8])}.
Re-translate the ENTIRE advisory into {LANGUAGE_NAMES[language]}. Every one of those tokens must be gone. Keep only the digits, units, and the English labels TITLE:/BODY:/ACTIONS:.
"""
    translate_prompt += f"""

Source Advisory in English:
{english_text}"""

    try:
        return await asyncio.to_thread(
            llm.complete, client, [{"role": "user", "content": translate_prompt}],
            max_tokens=1024,
            # Translation is a faithfulness task, not a creative one, so both passes
            # run cool — the model sticks to a literal, leak-free rendering instead of
            # paraphrasing. The corrective retry runs cooler still.
            temperature=0.1 if leaked else 0.2,
            only=translators_for(language),
        )
    except llm.KeyRejected:
        raise
    except Exception as e:
        # No measured translator answered: never hand the language to a model
        # nobody checked. Callers deliver a second language, the English, or
        # a human-written template in the language where one exists.
        raise TranslatorUnavailable(language) from e


def _parse_advisory_response(
    text: str,
    risk: FloodRiskScore,
    role: UserRole,
    language: Language,
    ai_generated: bool = False,
) -> Advisory:
    """Parse the LLM response into an Advisory object."""
    title = ""
    body = ""
    actions = []

    lines = text.strip().split("\n")
    current_section = None

    for line in lines:
        line = line.strip()
        if line.upper().startswith("TITLE:"):
            title = line[6:].strip()
            current_section = "title"
        elif line.upper().startswith("BODY:"):
            body = line[5:].strip()
            current_section = "body"
        elif line.upper().startswith("ACTIONS:"):
            current_section = "actions"
        elif current_section == "body" and line and not line.startswith("-"):
            body += " " + line
        elif current_section == "actions" and line.startswith("-"):
            actions.append(line[1:].strip())
        elif current_section == "actions" and line:
            actions.append(line)

    if not title:
        title = f"Flood Warning — {risk.risk_level.value}"
    if not body:
        body = text[:500]
    if not actions:
        actions = ["Monitor official channels for updates"]

    return Advisory(
        basin_id=risk.basin_id,
        risk_level=risk.risk_level,
        role=role,
        language=language,
        title=title,
        body=body.strip(),
        actions=actions,
        generated_at=datetime.utcnow(),
        valid_until=datetime.utcnow() + timedelta(hours=CACHE_TTL_HOURS),
        ai_generated=ai_generated,
    )


def _generate_template_advisory(
    risk: FloodRiskScore,
    impact: ImpactAssessment,
    basin_name: str,
    river_name: str,
    country: str,
    role: UserRole,
    language: Language,
) -> Advisory:
    """
    Template-based advisory fallback when the LLM is unavailable.
    Supports English, Somali, and Swahili with pre-written templates.

    A language without a template is delivered, and honestly labelled, in a
    second language that has one, or in English, rather than as English text
    mislabelled as the requested language.
    """
    language = _delivered_template_language(language)
    days = risk.threshold_exceedance_days or 3

    # Role-specific actions
    role_actions = {
        UserRole.FARMER: {
            Language.ENGLISH: [
                f"Move stored grain and seeds to high ground immediately",
                f"Relocate livestock away from the {river_name} floodplain",
                "Harvest any crops that are ready — do not wait",
                "Stock clean drinking water for your family (3-day supply)",
                "Keep important documents in a waterproof bag",
            ],
            Language.SOMALI: [
                f"Dhaqso u guur hadhuudhka iyo abuurka meel sare",
                f"Xoolaha ka fogee bannaanka daadka ee {river_name}",
                "Soo gooso wixii beeraha ah ee diyaar ah — ha sugin",
                "Kaydi biyo nadiif ah oo qoyskiina ku filan 3 maalmood",
                "Dokumiintiyada muhiimka ah ku kaydi boorso biyo diidda ah",
            ],
            Language.SWAHILI: [
                f"Hamishia nafaka na mbegu kwenye ardhi ya juu mara moja",
                f"Ondoa mifugo mbali na eneo la mafuriko la {river_name}",
                "Vuna mazao yoyote yaliyo tayari — usisubiri",
                "Hifadhi maji safi ya kunywa kwa familia yako (siku 3)",
                "Weka nyaraka muhimu kwenye mfuko usioweza kupenyeza maji",
            ],
        },
        UserRole.PASTORALIST: {
            Language.ENGLISH: [
                f"Move your herds now to known high-ground grazing away from the {river_name}",
                f"Do not cross the {river_name} or flooded crossings with livestock",
                "Water and rest animals early, and keep the herd together as water rises",
                "Store fodder and veterinary supplies on raised ground",
                "Pass the warning to other herders sharing your grazing route",
            ],
            Language.SOMALI: [
                f"Hadda xoolahaaga u guuri daaqsin dhul sare oo ka fog {river_name}",
                f"Ha kula gudbin xoolaha {river_name} ama meelaha daadku qabtay",
                "Waraabi oo nasi xoolaha goor hore, xeradana isku hay marka biyuhu kordhayaan",
                "Kaydi cunto xoolaad iyo daawooyin xoolaad meel sarreysa",
                "U gudbi digniinta xoolo-dhaqatada kale ee daaqa kula wadaaga",
            ],
            Language.SWAHILI: [
                f"Hamisha mifugo yako sasa kwenye malisho ya ardhi ya juu mbali na {river_name}",
                f"Usivuke {river_name} au vivuko vilivyofurika ukiwa na mifugo",
                "Nywesha na pumzisha wanyama mapema, na weka kundi pamoja maji yanapopanda",
                "Hifadhi malisho na dawa za mifugo kwenye sehemu iliyoinuka",
                "Peleka onyo kwa wafugaji wengine mnaoshiriki njia ya malisho",
            ],
        },
        UserRole.COMMUNITY_LEADER: {
            Language.ENGLISH: [
                f"Alert every household near the {river_name}, starting with elderly, disabled and pregnant residents",
                "Agree an assembly point on high ground and the safest route to reach it",
                "Identify who has boats, vehicles or radios and put them on standby",
                "Relay the warning through mosque/church announcements and local FM radio",
                "Keep a simple list of who has moved and who still needs help",
            ],
            Language.SOMALI: [
                f"Ogeysii qoys kasta oo u dhow {river_name}, laga bilaabo waayeelka, naafada iyo dumarka uurka leh",
                "Ku heshiiya meel lagu kulmo oo dhul sare ah iyo jidka ugu ammaan badan ee loo maro",
                "Ogow cida haysata doonyo, gawaari ama raadiyayaal, oo diyaar u ah",
                "Ku gudbi digniinta dhawaaqa masaajidka/kaniisadda iyo raadiyaha FM-ka degaanka",
                "Hayso liis fudud oo ah cida guurtay iyo cida weli caawimaad u baahan",
            ],
            Language.SWAHILI: [
                f"Arifu kila kaya iliyo karibu na {river_name}, ukianza na wazee, walemavu na wajawazito",
                "Kubalianeni sehemu ya kukusanyika kwenye ardhi ya juu na njia salama ya kufika",
                "Tambua wenye mashua, magari au redio na uwaweke tayari",
                "Peleka onyo kupitia matangazo ya msikiti/kanisa na redio za FM za eneo",
                "Weka orodha rahisi ya waliohama na wanaohitaji msaada",
            ],
        },
        UserRole.COUNTY_OFFICER: {
            Language.ENGLISH: [
                f"Activate the county emergency operations center",
                f"Pre-position evacuation boats and supplies at {basin_name}",
                f"Alert health facilities to prepare for waterborne disease surge",
                f"Coordinate with ICPAC and national disaster authority",
                f"Issue public advisory through local FM radio and community leaders",
            ],
            Language.SOMALI: [
                "Hawlgeli xarunta qorshaha gurmadka degmada",
                f"Diyaari doonyaha qaxootiga iyo saadkaaga {basin_name}",
                "Dig xarumaha caafimaadka inay u diyaargaroobaan cudurrada biyaha",
                "La wadaag ICPAC iyo hay'adda qaran ee masiibada",
                "Soo saar digniin dadweyne oo ku dhex mar raadiyaha FM-ka",
            ],
            Language.SWAHILI: [
                "Anzisha kituo cha operesheni za dharura cha kaunti",
                f"Weka mashua ya uokoaji na vifaa katika {basin_name}",
                "Arifu vituo vya afya kujiandaa kwa magonjwa ya maji",
                "Wasiliana na ICPAC na mamlaka ya kitaifa ya maafa",
                "Toa ushauri wa umma kupitia redio za FM na viongozi wa jamii",
            ],
        },
        UserRole.TEACHER: {
            Language.ENGLISH: [
                "Dismiss students early so they can walk home safely before waters rise",
                "Move school records, books, and computers to the highest floor or shelves",
                f"Keep children away from the {river_name} and flooded drainage ditches",
                "Communicate with parents about emergency pickup points",
                "Turn off main electricity switches before leaving the school building",
            ],
            Language.SOMALI: [
                "Ardayda xilli hore sii daa si ay ammaan ugu gaaraan guryahooda",
                "Diiwaanka iskuulka, buugaagta, iyo kombiyuutarada gee dabaqa ugu sarreeya",
                f"Carruurta ka fogee {river_name} iyo meelaha daadku maro",
                "Waalidiinta la socodsii meelaha carruurta loogu yimaado xilliga gurmadka",
                "Dami korontada guud ee iskuulka inta aadan bixin",
            ],
            Language.SWAHILI: [
                "Waruhusu wanafunzi waende nyumbani mapema kabla ya maji kupanda",
                "Hamishia rekodi za shule, vitabu, na kompyuta kwenye ghorofa ya juu au rafu za juu",
                f"Waweke watoto mbali na {river_name} na mitaro iliyofurika",
                "Wasiliana na wazazi kuhusu maeneo salama ya kuwachukua watoto",
                "Zima swichi kuu ya umeme kabla ya kuondoka shuleni",
            ],
        },
        UserRole.STUDENT: {
            Language.ENGLISH: [
                "Walk home in groups and do not stop to play near the floodwaters",
                f"Never try to cross the {river_name} or flooded roads — water is stronger than it looks",
                "Tell your parents or teacher immediately if you see the water rising quickly",
                "Help carry important light items like documents when your family moves",
                "Stay on high ground and do not drink or swim in floodwater",
            ],
            Language.SOMALI: [
                "Idinkoo koox ah guryaha aada oo ha ku ciyaarina biyaha daadka agtooda",
                f"Weligaa ha isku dayin inaad ka gudubto {river_name} — biyuhu way ka xoog badan yihiin sida ay u muuqdaan",
                "Isla markiiba u sheeg waalidkaa ama macalinkaaga haddii aad aragto biyaha oo kor u kacaya",
                "Caawi qoyskaaga inaad qaado waraaqaha muhiimka ah marka aad guuraysaan",
                "Dhul sare joog oo ha cabin hana ku dabbaalan biyaha daadka",
            ],
            Language.SWAHILI: [
                "Tembeeni kwa vikundi kwenda nyumbani na msicheze karibu na mafuriko",
                f"Usijaribu kuvuka {river_name} — maji yana nguvu sana",
                "Mjulishe mzazi au mwalimu mara moja ukiona maji yakipanda haraka",
                "Saidia kubeba vitu vyepesi na muhimu wakati familia inahama",
                "Kaa kwenye ardhi ya juu na usinywe wala kuogelea kwenye maji ya mafuriko",
            ],
        },
        UserRole.GENERAL: {
            Language.ENGLISH: [
                f"Stay away from the {river_name} banks — water can rise suddenly",
                "Prepare an emergency bag with food, water, medicine, and documents",
                "Know your evacuation route to the nearest high ground",
                "Listen to local FM radio for official updates",
                "Help elderly and disabled neighbors prepare to move",
            ],
            Language.SOMALI: [
                f"Ka fogow xeebaha {river_name} — biyuhu si kedis ah bay u kor kacaan",
                "Diyaari boorso gurmad oo ay ku jiraan cunto, biyo, daawo, iyo dokumiintiyada",
                "Ogow wadada qaxootiga ee ugu dhow dhulka sare",
                "Dhageyso raadiyaha FM-ka ee degaanka wixii war cusub ah",
                "Caawi jaarka waayeelka ah iyo naafada inay u diyaargaroobaan guuritaanka",
            ],
            Language.SWAHILI: [
                f"Kaa mbali na kingo za {river_name} — maji yanaweza kupanda ghafla",
                "Andaa mfuko wa dharura wenye chakula, maji, dawa na nyaraka",
                "Jua njia yako ya uokoaji hadi sehemu ya juu iliyo karibu",
                "Sikiliza redio za FM za eneo lako kwa taarifa rasmi",
                "Wasaidie majirani wazee na walemavu kujiandaa kuondoka",
            ],
        },
    }

    # Get actions for the role, falling back to GENERAL if the role has no
    # template, then to English if the language has no translation.
    actions_dict = role_actions.get(role, role_actions[UserRole.GENERAL])
    actions = actions_dict.get(language, actions_dict.get(Language.ENGLISH, []))

    # Build title and body
    titles = {
        Language.ENGLISH: {
            RiskLevel.EXTREME: f"EXTREME FLOOD WARNING — {river_name}",
            RiskLevel.HIGH: f"HIGH FLOOD RISK — {river_name}",
            RiskLevel.MODERATE: f"FLOOD WATCH — {river_name}",
            RiskLevel.LOW: f"Normal Conditions — {river_name}",
        },
        Language.SOMALI: {
            RiskLevel.EXTREME: f"DIGNIIN DAAD AH OO AADKA AH — {river_name}",
            RiskLevel.HIGH: f"KHATAR DAAD SARE — {river_name}",
            RiskLevel.MODERATE: f"FEEJIGNAAN DAAD — {river_name}",
            RiskLevel.LOW: f"Xaalad Caadi — {river_name}",
        },
        Language.SWAHILI: {
            RiskLevel.EXTREME: f"ONYO KALI LA MAFURIKO — {river_name}",
            RiskLevel.HIGH: f"HATARI KUBWA YA MAFURIKO — {river_name}",
            RiskLevel.MODERATE: f"TAHADHARI YA MAFURIKO — {river_name}",
            RiskLevel.LOW: f"Hali ya Kawaida — {river_name}",
        },
    }

    bodies = {
        Language.ENGLISH: (
            f"The {river_name} at {basin_name} has a {risk.probability * 100:.0f}% probability of flooding "
            f"within the next {days} days. Approximately {impact.estimated_population_at_risk:,} people, "
            f"{impact.schools_at_risk} schools, and {impact.clinics_at_risk + impact.hospitals_at_risk} "
            f"health facilities are in the projected {impact.flood_zone_km} km flood zone. "
            f"Take protective action now."
        ),
        Language.SOMALI: (
            f"Webiga {river_name} ee {basin_name} wuxuu leeyahay {risk.probability * 100:.0f}% "
            f"suurtagalnimo in daad yimaado {days} maalmood gudahood. Qiyaas ahaan "
            f"{impact.estimated_population_at_risk:,} qof, {impact.schools_at_risk} dugsiyo, iyo "
            f"{impact.clinics_at_risk + impact.hospitals_at_risk} xarumo caafimaad ayaa ku jira "
            f"aagga daadka ee {impact.flood_zone_km} km. Hadda tallaabo qaad."
        ),
        Language.SWAHILI: (
            f"Mto {river_name} katika {basin_name} una uwezekano wa {risk.probability * 100:.0f}% wa mafuriko "
            f"ndani ya siku {days} zijazo. Takriban watu {impact.estimated_population_at_risk:,}, "
            f"shule {impact.schools_at_risk}, na vituo {impact.clinics_at_risk + impact.hospitals_at_risk} "
            f"vya afya viko katika eneo la mafuriko la km {impact.flood_zone_km}. "
            f"Chukua hatua sasa."
        ),
    }

    title = titles.get(language, titles[Language.ENGLISH]).get(
        risk.risk_level, f"Flood Advisory — {river_name}"
    )
    body = bodies.get(language, bodies[Language.ENGLISH])

    return Advisory(
        basin_id=risk.basin_id,
        risk_level=risk.risk_level,
        role=role,
        language=language,
        title=title,
        body=body,
        actions=actions,
        generated_at=datetime.utcnow(),
        valid_until=datetime.utcnow() + timedelta(hours=CACHE_TTL_HOURS),
    )
