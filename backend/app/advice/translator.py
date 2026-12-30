"""
Translating an advisory with the language model, and checking what comes back.

A translation with small faults gets one more try, with those faults listed. If it is still
unusable, or no model that was measured in this language answers, people get the advice in a
second language they read, or in English. Something readable is safer than nonsense in the
right language.
"""

import logging
from typing import Optional

from app.advice import llm
from app.advice.languages import (
    FALLBACK_LANGUAGE, FLOOD_GLOSSARY, LANGUAGE_NAMES, translators_for,
)
from app.advice.scripts import script_instruction
from app.advice.translation_checks import find_problems, without_foreign_letters
from app.models.schemas import Language

logger = logging.getLogger(__name__)


class UnusableTranslation(RuntimeError):
    """The model cannot write this language, even when told what was wrong."""

    def __init__(self, language: Language, problems: list[str]):
        super().__init__(f"unusable translation into {language}: {problems[:8]}")
        self.problems = problems


class TranslatorUnavailable(UnusableTranslation):
    """No model that was measured in this language answered."""

    def __init__(self, language: Language):
        super().__init__(language, ["(no measured translator available)"])


async def translate_or_fall_back(
    english: str, language: Language, has_template: bool = False,
) -> tuple[str, Language]:
    """
    The advisory in `language` or, failing that, one its readers know; and which it is.

    `has_template` says there is reviewed text in this language. Then an unavailable translator
    raises instead, because that text is better than the English one.
    """
    try:
        return await translate(english, language), language
    except UnusableTranslation as e:
        if has_template and isinstance(e, TranslatorUnavailable):
            raise
        fallback = FALLBACK_LANGUAGE.get(language, Language.ENGLISH)
        logger.warning(
            f"Unusable {language} translation ({e.problems[:4]}); delivering {fallback} instead"
        )
    if fallback != Language.ENGLISH:
        try:
            return await translate(english, fallback), fallback
        except UnusableTranslation:
            pass
    return english, Language.ENGLISH


async def translate(english: str, language: Language) -> str:
    """The advisory in `language`. Raises when the result is not safe to read."""
    text = await _ask(english, language)
    hard, soft = find_problems(text, language, english)
    if hard or soft:
        logger.warning(f"Translation into {language} has {(hard + soft)[:8]}; retrying stricter")
        text = await _ask(english, language, rejected_for=hard + soft)
        hard, _ = find_problems(text, language, english)
        if hard:
            raise UnusableTranslation(language, hard)
    return without_foreign_letters(text, language)


async def _ask(english: str, language: Language, rejected_for: Optional[list[str]] = None) -> str:
    try:
        return await llm.complete(
            [{"role": "user", "content": _prompt(english, language, rejected_for)}],
            max_tokens=1024,
            # A translation should be faithful and not creative, and a second try even more so.
            temperature=0.1 if rejected_for else 0.2,
            only=translators_for(language),
        )
    except llm.KeyRejected:
        raise
    except Exception as e:
        raise TranslatorUnavailable(language) from e


def _prompt(english: str, language: Language, rejected_for: Optional[list[str]]) -> str:
    name = LANGUAGE_NAMES[language]
    prompt = f"""You are a professional translator. Translate the following hazard advisory into natural, fluent {name}, the way a careful local newspaper or radio station would write it. This is a life-safety message, so accuracy matters more than style.
RULES:
1. Translate the MEANING faithfully and completely. Do not add, remove, exaggerate, or change any fact. Do not paraphrase freely — stay true to the source.
2. Leave NO English word in the output — not one (e.g. "Thursday", "imminent", "evacuate", "river" must all become {name} words).
3. Keep every number exactly as given, as digits (e.g. 50,000; 126%; 95%). Never spell numbers out, drop them, round them, or regroup them into other units (no 万, lakh or crore).
4. Weekday and month names: use the correct, standard {name} name. If you are not certain of it, instead write the number of days already given in the text — never invent, transliterate, or guess a date word (writing a wrong day is dangerous).
5. Write place names and river/basin names the way they are normally written in {name}; never translate a proper name into an unrelated word.
6. Keep the labels "TITLE:", "BODY:", and "ACTIONS:" in English exactly as shown, and translate ALL the text after each of them, including the whole title line (it is a headline, not a name).
7. {script_instruction(language)} Never emit a character from any other writing system.
8. Keep every "do not" and "never" as a clear prohibition. A reversed instruction is the most dangerous possible error."""
    glossary = FLOOD_GLOSSARY.get(language)
    if glossary:
        prompt += f"""
9. Use this exact, life-critical vocabulary (using a wrong word here can cost lives): {glossary}"""
    prompt += "\n"
    if rejected_for:
        prompt += f"""
Your previous attempt was REJECTED: it left these non-{name} tokens in the output: {', '.join(rejected_for[:8])}.
Re-translate the ENTIRE advisory into {name}. Every one of those tokens must be gone. Keep only the digits, units, and the English labels TITLE:/BODY:/ACTIONS:.
"""
    prompt += f"""

Source Advisory in English:
{english}"""
    return prompt
