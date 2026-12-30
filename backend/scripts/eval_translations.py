#!/usr/bin/env python3
"""
Measure how accurately Tayari's advisory pipeline writes each language.

A translated warning can fail in ways that read perfectly fluently: a "do not
cross" that loses its "not", a "48,000 people" that becomes "4,800", a day
count that drifts. Fluency checks miss all of these, so this script measures
meaning:

  1. TRANSLATE  Fixed English advisories (a flood and an earthquake, with the
                numbers, day counts and prohibitions real advisories carry) go
                through the production translator, `_translate_with_groq`, with
                its leak detection, stricter retry and hard-failure checks.
  2. CHECK      Deterministic checks on the result: did the pipeline reject it
                (wrong script, empty, left in English)? Were all numbers kept?
                Did English words or foreign-script glyphs survive?
  3. BACK       An independent model family translates the result back into
                English, literally. Using a different model matters: a model
                can "understand" its own garbled output and hide the damage.
  4. JUDGE      A strong model compares each back-translation with the source
                and scores meaning fidelity (1-5), listing any critical error:
                a number changed, a prohibition reversed or lost, an action
                dropped, the hazard or place changed.

A language passes when the pipeline never rejected it, no critical error was
found, and the mean fidelity is at least 4.0. Numbers written as words
("two days") count as kept; the judge flags any number that is changed or
lost.

Back-translation is a proxy, and a conservative one: errors in the
back-translation are charged to the translation. It does not replace review by
native speakers, which is still the bar for a language's templates.

    D=../docs/language-accuracy
    python scripts/eval_translations.py run --languages hi,bn,es \
        --translator openai/gpt-oss-20b --out $D/fallback-gpt-oss-20b.json
    python scripts/eval_translations.py run --languages so,ps --samples earthquake \
        --translator openai/gpt-oss-120b --out $D/primary-gpt-oss-120b.json
    python scripts/eval_translations.py report $D/*.json > ../docs/language-accuracy.md
    python scripts/eval_translations.py review $D/*.json > $D/translations.md

The results files hold every translation and back-translation, for review.

Rate limits: every call goes through the key in backend/.env, and Groq limits
are per organization, so the run shares the production budget. Results are
saved after every call and a re-run skips finished work.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.models.schemas import Language  # noqa: E402
from app.services import advisory, llm  # noqa: E402

SAMPLES = {
    "flood": """TITLE: Tana River expected to flood Garsen within 2 days
BODY: The Tana River at Garsen is already carrying twice its normal amount of water and is still rising. It is likely to spill onto the floodplain within 2 days. About 48,000 people, 12 schools and 3 health facilities are inside the 5 km flood zone. Move people, animals and food to high ground before the roads close.
ACTIONS:
- Move stored grain, seeds and livestock to high ground today.
- Do not walk or drive through moving water: 15 cm can knock you down and 60 cm can carry a car away.
- Put documents, cash, phone and medicine in a waterproof bag you can carry.
- Switch off the electricity at the main switch before water reaches the sockets.
- Help elderly and disabled neighbours to leave first.""",
    "earthquake": """TITLE: Strong aftershocks possible after the magnitude 5.8 earthquake near Kathmandu
BODY: A magnitude 5.8 earthquake struck 25 km east of Kathmandu at 03:40 this morning. Earthquakes cannot be predicted, but more aftershocks are likely over the next few days and some may be strong. A building that cracked in the shaking can collapse in an aftershock. Decide tonight where you will sleep and how you will get out.
ACTIONS:
- Do not go back into any building with new cracks until an engineer has checked it.
- When shaking starts, drop to the ground, take cover under a sturdy table and hold on. Do not run outside while the ground is shaking.
- Keep shoes, a torch and drinking water next to your bed tonight.
- Move heavy objects off high shelves and away from where people sleep.""",
}

BACK_MODEL = "qwen/qwen3.8-27b"
# Read the translation again with this model when BACK_MODEL could not read it
# and handed the text back untranslated (it does this with Somali).
BACK_FALLBACK_MODEL = "openai/gpt-oss-120b"
JUDGE_MODEL = "openai/gpt-oss-120b"
JUDGE_BATCH = 10
PASS_FIDELITY = 4.0

BACK_PROMPT = """Translate the text below into English as literally as you can.
- Translate exactly what it says, even if it is wrong, odd or incomplete. Do not correct, improve or complete it.
- Keep every number exactly as written (convert non-Latin digits to 0-9).
- If a part is meaningless or not in a real language, write [unclear] for it.
- Keep the labels TITLE:, BODY: and ACTIONS: as they are.
Reply with the English text only.

TEXT:
{text}"""

JUDGE_PROMPT = """You check translations of life-safety warnings. Below is an English SOURCE warning and several English BACK-TRANSLATIONS, each made from a translation of the source into another language. Judge whether each back-translation still carries the source's meaning.

Score fidelity from 1 to 5:
5 = every fact, number and instruction intact; wording differences only
4 = meaning intact; small loss of nuance that would not change what a reader does
3 = some information blurred or lost (an action vague or partly missing), nothing dangerous
2 = a significant loss or distortion; a reader could act wrongly
1 = unusable: mostly missing, nonsense, or about something else

List CRITICAL errors only when the meaning a reader would act on changed: a number changed or missing; a prohibition reversed or weakened into a suggestion ("do not run outside" lost its "not"); an action missing; the hazard, place or timing changed; an instruction added that could cause harm. Synonyms, reordering, and ordinary wording are NOT errors. Units like km or cm written out are fine. A place name spelled differently because it was written in another script and read back (Garsen as Karasen or Gersen) is minor, not critical, when it is clearly the same place.

SOURCE:
{source}

BACK-TRANSLATIONS:
{items}

Reply with JSON only, a list with one object per back-translation, in order:
[{{"id": "A", "fidelity": 5, "critical": [], "minor": ["..."]}}]"""


# ─── Model calls ──────────────────────────────────────────────────────────────

CALLS: Counter = Counter()


def _call(model: str, messages: list[dict], max_tokens: int, temperature: float) -> str:
    """One completion on one model, waiting out rate limits instead of failing."""
    from groq import RateLimitError

    client = llm.client()
    for attempt in range(8):
        try:
            CALLS[model] += 1
            response = client.chat.completions.create(
                **llm._kwargs(model, messages, max_tokens, temperature)
            )
            text = llm.clean(response.choices[0].message.content or "")
            if not text:
                raise ValueError("empty response")
            return text
        except RateLimitError as e:
            headers = getattr(getattr(e, "response", None), "headers", {}) or {}
            wait = float(headers.get("retry-after", 20)) + 2
            if wait > 300:
                # A daily limit, not a per-minute one. Progress is saved.
                raise SystemExit(f"{model}: limit resets in {wait / 60:.0f} min; re-run then to resume") from e
            print(f"    rate limited on {model}; waiting {wait:.0f}s", file=sys.stderr)
            time.sleep(wait)
        except ValueError:
            if attempt >= 2:
                raise
    raise RuntimeError(f"{model}: still rate limited after retries")


def _patch_translator(model: str) -> list[str]:
    """
    Route the production translator to `model` only (no fallback chain), and
    record every text it returns, so a rejected translation can still be shown.
    """
    outputs: list[str] = []

    def complete(_client, messages, *, max_tokens, temperature):
        text = _call(model, messages, max_tokens, temperature)
        outputs.append(text)
        return text

    llm.complete = complete
    return outputs


# ─── Metrics ──────────────────────────────────────────────────────────────────


def chrf(hypothesis: str, reference: str, n: int = 6, beta: float = 2.0) -> float:
    """chrF (Popović 2015): character n-gram F-score, 0-100."""
    hyp, ref = re.sub(r"\s+", "", hypothesis.lower()), re.sub(r"\s+", "", reference.lower())
    precisions, recalls = [], []
    for k in range(1, n + 1):
        h = Counter(hyp[i:i + k] for i in range(len(hyp) - k + 1))
        r = Counter(ref[i:i + k] for i in range(len(ref) - k + 1))
        if not h or not r:
            continue
        overlap = sum((h & r).values())
        precisions.append(overlap / sum(h.values()))
        recalls.append(overlap / sum(r.values()))
    if not precisions:
        return 0.0
    p, r = sum(precisions) / len(precisions), sum(recalls) / len(recalls)
    if p + r == 0:
        return 0.0
    return 100 * (1 + beta**2) * p * r / (beta**2 * p + r)


# ─── Run ──────────────────────────────────────────────────────────────────────


def _load(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text())
    return {"items": {}, "meta": {}}


def _save(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1))


def _echoed(back: str, translation: str, source: str) -> bool:
    """True when the back-translation is the translation handed back, not English."""
    to_translation = chrf(back, translation)
    return to_translation > 60 and to_translation > chrf(back, source)


async def run(
    languages: list[Language],
    translator: str,
    out: Path,
    samples: list[str],
    judge: bool = True,
    redo: bool = False,
    rejudge: bool = False,
) -> None:
    data = _load(out)
    data["meta"].update(translator=translator, back=BACK_MODEL, judge=JUDGE_MODEL)
    outputs = _patch_translator(translator)
    items = data["items"]

    for language in languages:
        for sample in samples:
            source = SAMPLES[sample]
            key = f"{language.value}|{sample}"
            if redo:
                items.pop(key, None)
            item = items.setdefault(key, {"language": language.value, "sample": sample})

            if "translation" not in item:
                print(f"{key}: translating with {translator}", file=sys.stderr)
                outputs.clear()
                try:
                    text = await advisory._translate_with_groq(None, source, language)
                    item.update(translation=text, rejected=False)
                except advisory.TranslationQualityError as e:
                    item.update(translation=outputs[-1] if outputs else "", rejected=True,
                                rejected_for=e.leaks[:4])
                item["attempts"] = len(outputs)
                hard, soft = advisory._translation_leaks(item["translation"], language, source)
                item.update(
                    hard=hard,
                    numbers_dropped=[s for s in soft if s.startswith("(number dropped")],
                    leaks=[s for s in soft if not s.startswith("(")],
                )
                _save(out, data)

            if "back" not in item and not item["rejected"]:
                print(f"{key}: back-translating with {BACK_MODEL}", file=sys.stderr)
                clean = advisory._sanitize_translation(item["translation"], language)
                prompt = [{"role": "user", "content": BACK_PROMPT.format(text=clean)}]
                item["back"] = _call(BACK_MODEL, prompt, max_tokens=900, temperature=0.0)
                item["back_model"] = BACK_MODEL
                if _echoed(item["back"], clean, source):
                    print(f"{key}: {BACK_MODEL} echoed the text; reading with {BACK_FALLBACK_MODEL}",
                          file=sys.stderr)
                    item["back"] = _call(BACK_FALLBACK_MODEL, prompt, max_tokens=900, temperature=0.0)
                    item["back_model"] = BACK_FALLBACK_MODEL
                item["chrf"] = round(chrf(item["back"], source), 1)
                _save(out, data)

    if rejudge:
        for it in items.values():
            for k in ("fidelity", "critical", "minor"):
                it.pop(k, None)

    # Judge in batches per sample: the source is shared, so one call scores many.
    for sample, source in (SAMPLES.items() if judge else ()):
        pending = [
            it for it in items.values()
            if it["sample"] == sample and it.get("back") and "fidelity" not in it
        ]
        for start in range(0, len(pending), JUDGE_BATCH):
            batch = pending[start:start + JUDGE_BATCH]
            ids = [chr(ord("A") + i) for i in range(len(batch))]
            listing = "\n\n".join(f"[{i}]\n{it['back']}" for i, it in zip(ids, batch))
            print(f"judging {sample}: {', '.join(it['language'] for it in batch)}", file=sys.stderr)
            raw = _call(
                JUDGE_MODEL,
                [{"role": "user", "content": JUDGE_PROMPT.format(source=source, items=listing)}],
                max_tokens=2500, temperature=0.0,
            )
            verdicts = json.loads(raw[raw.find("["): raw.rfind("]") + 1])
            by_id = {v.get("id"): v for v in verdicts}
            for i, it in zip(ids, batch):
                v = by_id.get(i, {})
                it.update(fidelity=v.get("fidelity"), critical=v.get("critical", []),
                          minor=v.get("minor", []))
            _save(out, data)

    data["meta"]["finished"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    data["meta"]["calls"] = dict(CALLS)
    _save(out, data)
    print(f"done; calls: {dict(CALLS)}", file=sys.stderr)


# ─── Report ───────────────────────────────────────────────────────────────────


# Languages measured and retired; Language() now maps their codes elsewhere.
RETIRED_NAMES = {
    "aa": "Afar (Qafar af)", "am": "Amharic (አማርኛ)", "om": "Afaan Oromoo (Oromo)",
    "dsh": "Daasanach", "din": "Dinka (Thuɔŋjäŋ)", "luy": "Luhya (Oluluhya)",
    "tuv": "Turkana (Ŋaturkana)", "ha": "Hausa (Harshen Hausa)", "mg": "Malagasy",
    "my": "Burmese (မြန်မာဘာသာ)", "ny": "Chichewa (Chinyanja)",
}


def summarize(data: dict) -> list[dict]:
    """One row per language, with its verdict."""
    by_lang: dict[str, list[dict]] = {}
    for it in data["items"].values():
        by_lang.setdefault(it["language"], []).append(it)
    rows = []
    served = {lang.value for lang in Language}
    for code, its in by_lang.items():
        # A retired code now resolves to another language, so it keeps its own
        # name and the verdict stored when it was measured.
        language = Language(code) if code in served else None
        for it in its:
            # Re-check stored text with the current guard, so every row is
            # judged by the same rules even if the guard improved mid-run.
            if language is not None and not it["rejected"]:
                hard, soft = advisory._translation_leaks(
                    it["translation"], language, SAMPLES[it["sample"]])
                if hard:
                    it.update(rejected=True, rejected_for=hard[:4])
                it["numbers_dropped"] = [x for x in soft if x.startswith("(number dropped")]
                # English the judge cannot see: a back-translation reads the
                # same whether a word was translated or left in English.
                it["english_left"] = [x for x in soft if not x.startswith("(") and x.isascii()]
        rejected = sum(1 for it in its if it["rejected"])
        scores = [it["fidelity"] if not it["rejected"] else 1 for it in its
                  if it["rejected"] or it.get("fidelity") is not None]
        critical = [c for it in its for c in it.get("critical", [])]
        dropped = [n for it in its for n in it.get("numbers_dropped", [])]
        # chrF of a rejected text means nothing: English handed back scores 99.
        chrfs = [it["chrf"] for it in its if "chrf" in it and not it["rejected"]]
        why = sorted({re.sub(r"[:(].*|\)", "", r.strip("(")).strip()
                      for it in its if it["rejected"] for r in it.get("rejected_for", [])[:2]})
        fidelity = sum(scores) / len(scores) if scores else 0.0
        passed = (not rejected and not critical
                  and len(scores) == len(its) and fidelity >= PASS_FIDELITY)
        rows.append({
            "language": code,
            "name": advisory.LANGUAGE_NAMES[language] if language else RETIRED_NAMES.get(code, code),
            "samples": len(its),
            "fidelity": round(fidelity, 2),
            "chrf": round(sum(chrfs) / len(chrfs), 1) if chrfs else None,
            "rejected": rejected,
            "retries": sum(max(0, it.get("attempts", 1) - 1) for it in its),
            "critical": critical,
            "numbers_dropped": dropped,
            "rejected_why": [w for w in why if w],
            "english_left": {it["sample"]: it["english_left"] for it in its if it.get("english_left")},
            "passed": passed,
        })
    rows.sort(key=lambda r: (not r["passed"], -r["fidelity"], r["language"]))
    return rows


def _table(rows: list[dict]) -> list[str]:
    lines = [
        "| Language | Code | Fidelity (1-5) | chrF | Digits kept | English left | Critical errors | Rejected | Result |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['name']} | `{r['language']}` | {r['fidelity']:.2f} | "
            f"{r['chrf'] if r['chrf'] is not None else '-'} | "
            f"{'yes' if not r['numbers_dropped'] else 'no (' + str(len(r['numbers_dropped'])) + ')'} | "
            f"{len(r.get('english_left', {})) or '-'} | "
            f"{len(r['critical'])} | {r['rejected']} of {r['samples']} | "
            f"{'pass' if r['passed'] else 'fail'} |"
        )
    failures = [r for r in rows if not r["passed"]]
    if failures:
        lines += ["", "Why languages failed:", ""]
        for r in failures:
            reasons = []
            if r["rejected"]:
                why = f" ({', '.join(r['rejected_why'])})" if r.get("rejected_why") else ""
                reasons.append(f"the pipeline rejected {r['rejected']} of {r['samples']} translations as unusable{why}")
            reasons += [c.rstrip(".") for c in r["critical"][:3]]
            if not reasons:
                reasons.append(f"mean fidelity {r['fidelity']:.2f} is below {PASS_FIDELITY:.1f}")
            lines.append(f"- **{r['name']}**: " + "; ".join(reasons))
    leftover = [r for r in rows if r["passed"] and r.get("english_left")]
    if leftover:
        lines += ["", "English left in translations that passed:", ""]
        for r in leftover:
            found = "; ".join(f"{sample}: {', '.join(words[:6])}" for sample, words in r["english_left"].items())
            lines.append(f"- **{r['name']}**: {found}")
    return lines


def report(paths: list[Path]) -> str:
    """
    One results file per translator. The production model is
    settings.groq_model; any other translator is a fallback. A language is
    offered on every model when a fallback passes it, only while the primary
    answers when only the primary passes it, and retired otherwise.
    """
    runs = [json.loads(p.read_text()) for p in paths]
    runs.sort(key=lambda d: d["meta"].get("translator") == settings.groq_model)
    summaries = [(d["meta"], {r["language"]: r for r in summarize(d)}) for d in runs]
    primary = next((rows for meta, rows in summaries if meta.get("translator") == settings.groq_model), {})
    fallbacks = [rows for meta, rows in summaries if meta.get("translator") != settings.groq_model]

    def cell(row):
        return "-" if row is None else f"{'pass' if row['passed'] else 'fail'}, {row['fidelity']:.2f}"

    codes = sorted({c for _, rows in summaries for c in rows})
    decided = []
    for code in codes:
        fb = next((rows[code] for rows in fallbacks if code in rows), None)
        pr = primary.get(code)
        if fb and fb["passed"]:
            outcome, rank = "Offered", 0
        elif pr and pr["passed"]:
            outcome, rank = "Offered, primary model only", 1
        else:
            outcome, rank = "Retired", 2
        name = (fb or pr)["name"]
        decided.append((rank, name, code, fb, pr, outcome))
    decided.sort(key=lambda x: (x[0], x[1]))

    fallback_model = next((m.get("translator") for m, _ in summaries if m.get("translator") != settings.groq_model), "-")
    meta0 = summaries[0][0]
    lines = [
        "# Language accuracy",
        "",
        "How faithfully Tayari's advisory pipeline carries a warning's meaning into each",
        "language, and which languages it therefore offers. Generated by",
        "`backend/scripts/eval_translations.py`; see that file for the method.",
        "",
        "## Result",
        "",
        f"Each language was first translated by the fallback model, `{fallback_model}`, which",
        "answers when the primary model is busy. A language it fails is tried on the primary",
        f"model, `{settings.groq_model}`, on the samples the fallback got wrong.",
        "",
        "| Language | Code | Fallback model | Primary model | Outcome |",
        "|---|---|---|---|---|",
    ]
    for _, name, code, fb, pr, outcome in decided:
        lines.append(f"| {name} | `{code}` | {cell(fb)} | {cell(pr)} | {outcome} |")
    lines += [
        "",
        "- **Offered**: written well by both models that translate. The chain's last fallback",
        "  writes English advice when both are busy but never translates: it was not measured.",
        "- **Offered, primary model only**: the fallback model got these wrong, so they are only",
        "  ever translated by the primary model. While it is unavailable, a reader gets the",
        "  human-written advice where it exists (Somali, on the Somali rivers), the language most also read",
        "  (Haitian Creole as French, Pashto as Persian, Nepali as Hindi), or English, and is told so.",
        "- **Retired**: neither model wrote it safely. Saved settings that name it now resolve to",
        "  the language its readers are served in (see `RETIRED_LANGUAGES` in `app/models/schemas.py`).",
        "",
        "## Method",
        "",
        "- Translation: the production pipeline (leak check, stricter retry, rejection of unusable output)",
        f"- Back-translation: `{meta0.get('back')}`, an independent model family; when it hands the",
        f"  text back untranslated, `{BACK_FALLBACK_MODEL}` reads it instead",
        f"- Judge: `{meta0.get('judge')}`, comparing each back-translation with the English source",
        f"- Samples: {', '.join(SAMPLES)} advisories, with numbers, day counts and prohibitions",
        "",
        f"A language passes with a mean fidelity of at least {PASS_FIDELITY:.1f} out of 5, no critical error,",
        "and no translation rejected by the pipeline as unusable. \"Digits kept\" is shown for",
        "reference: a number written as a word (\"two days\") still carries the meaning.",
    ]
    for meta, rows in summaries:
        role = "Primary model" if meta.get("translator") == settings.groq_model else "Fallback model"
        lines += [
            "",
            f"## {role}: `{meta.get('translator')}`",
            "",
            f"Run finished {meta.get('finished', 'unfinished')}.",
            "",
        ]
        lines += _table(sorted(rows.values(), key=lambda r: (not r["passed"], -r["fidelity"], r["language"])))
    lines += [
        "",
        "## Reading these numbers",
        "",
        "chrF compares the back-translation with the source character by character (0-100);",
        "it is shown for reference and does not decide the result. Back-translation charges",
        "its own mistakes to the translation, so these scores are conservative. Two samples",
        "per language is a screen, not a certification: it catches a model that cannot write",
        "a language, not every error one that can might make. Neither replaces review by",
        "native speakers. To help, see \"Help with your language\" in [languages.md](languages.md).",
        "",
        "\"English left\" counts samples where English words survived translation. The judge",
        "cannot see these: a back-translation reads the same either way. They are found by the",
        "pipeline's own check, which now flags any Latin-letter word in a non-Latin script",
        "(not only listed words) and sends the translation back for the stricter retry. The",
        "translations listed were made before that check and are due to be run again.",
    ]
    return "\n".join(lines) + "\n"


def review(paths: list[Path]) -> str:
    """
    Every translation beside its English source and what it says read back,
    for native speakers to check. Same results files as `report`.
    """
    runs = [json.loads(p.read_text()) for p in paths]
    runs.sort(key=lambda d: d["meta"].get("translator") != settings.groq_model)
    served = {lang.value for lang in Language}
    verdicts = {}
    for d in runs:
        for r in summarize(d):
            verdicts[(d["meta"]["translator"], r["language"])] = r

    def name(code: str) -> str:
        return advisory.LANGUAGE_NAMES[Language(code)] if code in served else RETIRED_NAMES.get(code, code)

    def block(text: str, limit: int = 1800) -> list[str]:
        text = text.strip()
        if len(text) > limit:
            text = text[:limit].rstrip() + "\n[... cut: the output ran on]"
        return ["```text", text, "```"]

    lines = [
        "# Translations for review",
        "",
        "Every test translation Tayari made, with what it says when read back into English.",
        "If you read one of these languages and something would mislead a reader, please",
        "[open an issue](https://github.com/Raul909/Tayari/issues) with the language and the line.",
        "Results and method: [../language-accuracy.md](../language-accuracy.md).",
        "Generated by `backend/scripts/eval_translations.py review`.",
        "",
        "Languages:",
        "",
    ]
    codes = sorted({it["language"] for d in runs for it in d["items"].values()},
                   key=lambda c: (c not in served, name(c)))
    offered = [c for c in codes if c in served]
    retired = [c for c in codes if c not in served]
    lines.append(" · ".join(f"[{name(c)}](#{c})" for c in offered))
    lines += ["", "Retired (no longer offered): " + " · ".join(f"[{name(c)}](#{c})" for c in retired)]
    for code in codes:
        status = "offered" if code in served else "retired"
        lines += ["", f'<a id="{code}"></a>', "", f"## {name(code)} (`{code}`, {status})"]
        for d in runs:
            model = d["meta"]["translator"]
            role = "primary model" if model == settings.groq_model else "fallback model"
            for sample in SAMPLES:
                it = d["items"].get(f"{code}|{sample}")
                if not it:
                    continue
                lines += ["", f"### {sample.capitalize()}, {role} (`{model}`)", ""]
                if it.get("rejected"):
                    lines.append("Rejected by the pipeline as unusable: never shown to a reader.")
                else:
                    crit = it.get("critical") or []
                    left = it.get("english_left") or []
                    note = f"Fidelity {it.get('fidelity', '-')} of 5"
                    note += f"; critical: {'; '.join(c.rstrip('.') for c in crit)}" if crit else "; no critical error"
                    if left:
                        note += f"; English left in: {', '.join(left[:8])}"
                    lines.append(note + ".")
                lines += ["", "Translation:", ""] + block(it.get("translation", ""))
                if it.get("back"):
                    lines += ["", "Read back into English:", ""] + block(it["back"])
    lines += ["", "## The English sources", ""]
    for sample, source in SAMPLES.items():
        lines += [f"### {sample.capitalize()}", ""] + block(source, 5000) + [""]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run")
    r.add_argument("--languages", required=True, help="comma-separated codes, e.g. hi,bn,es")
    r.add_argument("--translator", default=settings.groq_model)
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--no-judge", action="store_true", help="translate and back-translate only")
    r.add_argument("--samples", default=",".join(SAMPLES), help=f"comma-separated, of: {', '.join(SAMPLES)}")
    r.add_argument("--redo", action="store_true", help="discard stored results for these languages and samples")
    r.add_argument("--rejudge", action="store_true",
                   help="discard every stored verdict in the file, so all of it is judged by the current rule")
    p = sub.add_parser("report")
    p.add_argument("results", type=Path, nargs="+", help="one results file per translator")
    v = sub.add_parser("review", help="every translation beside its source, for native speakers")
    v.add_argument("results", type=Path, nargs="+")
    args = parser.parse_args()

    if args.command == "run":
        if not settings.groq_api_key:
            raise SystemExit("GROQ_API_KEY is not set (backend/.env)")
        codes = [code.strip() for code in args.languages.split(",") if code.strip()]
        missing = [c for c in codes if c not in {lang.value for lang in Language}]
        if missing:
            raise SystemExit(
                f"not in the Language enum: {', '.join(missing)}. Add a candidate to Language "
                "and LANGUAGE_NAMES (app/) before measuring it; a retired code would "
                "otherwise measure the language it now maps to."
            )
        languages = [Language(c) for c in codes]
        samples = [s.strip() for s in args.samples.split(",") if s.strip()]
        unknown = set(samples) - set(SAMPLES)
        if unknown:
            raise SystemExit(f"unknown samples: {', '.join(sorted(unknown))}")
        asyncio.run(run(languages, args.translator, args.out, samples,
                        judge=not args.no_judge, redo=args.redo, rejudge=args.rejudge))
    elif args.command == "review":
        sys.stdout.write(review(args.results))
    else:
        sys.stdout.write(report(args.results))


if __name__ == "__main__":
    main()
