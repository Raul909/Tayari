"""
Finds what is wrong with a translation, without knowing the language.

Models leave English words in, drop a Chinese character into Arabic, lose a number, or repeat
one word until they run out of room. A warning with any of those is worse than one in a second
language, so every translation is checked here before anyone reads it.
"""

import re
import unicodedata
from collections import Counter

from app.advice import blocks
from app.advice.scripts import LATIN, SCRIPT_LETTERS, allowed_scripts, is_shared, scripts_for
from app.models.schemas import Language

# English words that should not survive a translation. They only ever cause a second try, never
# a removal, so a wrong hit costs one request.
_ENGLISH_LEAK_WORDS = frozenset({
    "within", "days", "river", "flow", "normal", "water", "people", "flood",
    "warning", "level", "risk", "your", "will", "livestock", "grain", "ground",
    "prepare", "move", "expected", "threshold", "discharge", "between", "flooding",
    "rising", "falling", "evacuate", "evacuation", "immediately", "boats",
    # Days and months are what models forget most often.
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "june", "july", "august",
    "september", "october", "november", "december",
    # Words that matter for safety.
    "imminent", "evacuated", "shelter", "danger", "dangerous", "emergency",
    "rescue", "damage", "elderly", "children", "family", "families", "homes",
    "houses", "safety", "urgent", "secure", "relocate", "harvest", "crops",
    "seeds", "documents", "supplies", "medicine", "hospital", "clinic", "clinics",
    "bridge", "bridges", "drinking", "shelters", "downstream", "upstream",
    # The hazards other than floods.
    "earthquake", "earthquakes", "aftershock", "aftershocks", "magnitude",
    "shaking", "storm", "surge", "winds", "heatwave", "heatstroke", "wildfire",
    "landslide", "landslides", "volcano", "eruption", "ashfall", "drought",
    "waterproof", "strong", "possible",
})

# Some of them are ordinary words in other languages as well: "hospital" is Spanish, "danger" is
# French. Flagging those would tell the model to remove a correct word.
_NATIVE_HOMOGRAPHS: dict[Language, frozenset[str]] = {
    Language.SPANISH: frozenset({"normal", "hospital"}),
    Language.PORTUGUESE: frozenset({"normal", "hospital", "magnitude"}),
    Language.FRENCH: frozenset({
        "normal", "danger", "urgent", "documents", "grain", "imminent", "magnitude", "possible",
    }),
    Language.INDONESIAN: frozenset({"normal", "level"}),
    # Philippine bulletins write "lindol na may magnitude 5.8" and "storm surge".
    Language.FILIPINO: frozenset({"normal", "storm", "surge", "magnitude", "waterproof"}),
    Language.TURKISH: frozenset({"normal"}),
}

# The only words in Latin letters that belong in a text written in other letters.
_UNITS = frozenset({"km", "cm", "mm", "kg", "mph", "kmh", "hpa"})

# One unit of text at least six times in a row.
_REPEAT_RE = re.compile(r"(\S.{1,40}?)(?:\s*\1){5,}", re.DOTALL)


def find_problems(text: str, language: Language, english: str | None = None) -> tuple[list[str], list[str]]:
    """
    What is wrong with `text` as a translation into `language`: (hard, soft), both empty when
    it looks clean.

    Hard means nobody could use it: other letters, still in English, hardly any words, or the
    same words over and over. Soft means it is usable but marked: a stray character, an English
    word, a missing number or step. Pass the English source to compare the two.
    """
    if language == Language.ENGLISH:
        return [], []

    content = blocks.without_labels(text)
    letters = _letters_per_script(content)
    hard, soft = [], []
    if english is not None:
        hard += _wrong_length(letters, language, english)
        hard += _still_english(content, english)
        lost_hard, lost_soft = _lost_parts(text, english)
        hard += lost_hard
        soft += lost_soft
    if repeats_itself(content):
        hard.append("(degenerate: repeated text)")
    hard += _wrong_script(letters, language)

    soft += sorted(set(_foreign_letters(text, language)))
    soft += _english_words(content, language, english)
    if english is not None:
        missing = numbers_in(english) - numbers_in(text)
        soft += [f"(number dropped: {number})" for number in sorted(missing)]
    return hard, soft


def without_foreign_letters(text: str, language: Language) -> str:
    """
    The last cleaning of every translation: removes what is left of scripts that the language
    does not use, and the gaps that leaves. Digits always stay.
    """
    if language == Language.ENGLISH:
        return text
    allowed = allowed_scripts(language)
    for script, letters in SCRIPT_LETTERS.items():
        if script not in allowed:
            text = letters.sub(lambda m: m.group() if is_shared(m.group()) else "", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return re.sub(r" +\n", "\n", text)


def _letters_per_script(text: str) -> dict[str, int]:
    return {
        script: sum(1 for char in letters.findall(text) if not is_shared(char))
        for script, letters in SCRIPT_LETTERS.items()
    }


def _wrong_length(letters: dict[str, int], language: Language, english: str) -> list[str]:
    """A translation is about as long as its source. Bare punctuation, or pages of text, is not one."""
    total = sum(letters.values())
    source = len(re.findall(r"[A-Za-z]", blocks.without_labels(english)))
    if source < 80:
        return []
    # Chinese writes a word in one or two characters.
    shortest = 0.08 if "han" in scripts_for(language) else 0.2
    problems = []
    if total < shortest * source:
        problems.append(f"(content-missing: {total} letters for a {source}-letter source)")
    if total > 4 * source:
        problems.append(f"(runaway: {total} letters for a {source}-letter source)")
    return problems


def _still_english(content: str, english: str) -> list[str]:
    """The source handed back. In a language with Latin letters nothing else here would notice."""
    source_words = set(re.findall(r"[a-z]{4,}", blocks.without_labels(english).lower()))
    words = re.findall(r"[a-z]{4,}", content.lower())
    if len(words) < 10:
        return []
    shared = sum(1 for word in words if word in source_words) / len(words)
    if shared <= 0.5:
        return []
    return [f"(untranslated: {shared:.0%} of the words are the English source's)"]


def _lost_parts(text: str, english: str) -> tuple[list[str], list[str]]:
    """
    A missing body or list of steps, which is hard, and a missing step, which is soft. The
    step that goes missing may be the one that matters: "do not walk through moving water".
    """
    _, source_body, source_actions = blocks.split(english)
    _, body, actions = blocks.split(text)
    hard, soft = [], []
    if source_body and not body:
        hard.append("(body missing)")
    if source_actions and not actions:
        hard.append("(actions missing)")
    elif len(actions) < len(source_actions):
        soft.append(f"(actions dropped: {len(actions)} of {len(source_actions)})")
    return hard, soft


def _wrong_script(letters: dict[str, int], language: Language) -> list[str]:
    total = sum(letters.values())
    if total < 20:
        return []
    expected = scripts_for(language)
    own = sum(letters[script] for script in expected)
    if expected == LATIN:
        if total - own > 0.3 * total:
            return [f"(wrong-script: {letters} but {language} is written in latin)"]
        return []
    # Some Latin is fine (units, names of places). Mostly Latin was not translated, and mostly
    # a third script was translated into some other language.
    foreign = total - own - letters["latin"]
    if own < 0.5 * total or foreign > 0.3 * total:
        return [f"(wrong-script: {letters} but {language} is written in {'/'.join(sorted(expected))})"]
    return []


def _foreign_letters(text: str, language: Language) -> list[str]:
    allowed = allowed_scripts(language)
    return [
        char
        for script, letters in SCRIPT_LETTERS.items() if script not in allowed
        for char in letters.findall(text) if not is_shared(char)
    ]


def _english_words(content: str, language: Language, english: str | None) -> list[str]:
    """English left in the text: known words, and in other scripts any word in Latin letters."""
    native = _NATIVE_HOMOGRAPHS.get(language, frozenset())
    known = sorted({
        word for word in re.findall(r"[a-z]{3,}", content.lower())
        if word in _ENGLISH_LEAK_WORDS and word not in native
    })
    if LATIN <= scripts_for(language):
        return known
    abbreviations = set(re.findall(r"\b[A-Z][A-Z0-9]+\b", english or ""))
    others = [
        word for word in dict.fromkeys(re.findall(r"[A-Za-z]+", content))
        if len(word) > 1 and word.lower() not in _UNITS and word not in abbreviations
        and word.lower() not in known
    ]
    return known + others


def numbers_in(text: str) -> set[str]:
    """Every number, in any script and without its separators, so ١٠٠٬٠٠٠ equals 100,000."""
    digits = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    return {
        re.sub(r"[,.٫٬  ]", "", number) for number in re.findall(r"\d[\d,.٫٬  ]*", digits)
    }


def repeats_itself(text: str) -> bool:
    """One phrase over and over, which is what a model does in a language it cannot write."""
    match = _REPEAT_RE.search(text)
    if match and any(char.isalpha() for char in match.group(1)):
        return True
    words = re.findall(r"\w{4,}", text.lower())
    if len(words) < 30:
        return False
    _, count = Counter(words).most_common(1)[0]
    return count >= 12 and count > 0.2 * len(words)
