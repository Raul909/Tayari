# Languages

Tayari writes advice in 22 languages and offers the ones spoken where you are looking: Bengali in
Bangladesh, Haitian Creole and French in Haiti, Pashto and Persian in Afghanistan. English is always
there.

| Where | Languages |
|---|---|
| East Africa and the Horn | Soomaali (Somali), Kiswahili (Swahili), العربية (Arabic) |
| South Asia | हिन्दी (Hindi), বাংলা (Bengali), اردو (Urdu), नेपाली (Nepali), தமிழ் (Tamil) |
| East and South-East Asia | 中文 (Chinese, simplified), 日本語 (Japanese), Bahasa Indonesia, Filipino, Tiếng Việt (Vietnamese), ไทย (Thai) |
| West and Central Asia | Türkçe (Turkish), فارسی (Persian), پښتو (Pashto) |
| The Americas, Africa and Europe | Español (Spanish), Português (Portuguese), Français (French), Kreyòl ayisyen (Haitian Creole), English |

## How a language gets in

Two real advisories, a flood and an earthquake full of numbers, day counts and *do not*
instructions, are translated, then translated back into English by a different AI, and checked for
whether a reader would still do the right thing. A language that changed a number, turned a *do not*
into a *do*, or lost a step is not offered.

- [Results for every language](language-accuracy.md)
- [Every test translation](language-accuracy/translations.md)

## What is checked each time

A translation in the wrong script, one that loses a number, or one with English left in it is sent
back for a second, stricter try. One that is still unusable is never shown: you get the advice in
another language you read, or in English, with a note saying so.

Tayari translates with two AI models, a strong one and a backup for when it is busy. Somali,
Indonesian, Pashto, Nepali, Thai and Haitian Creole passed only with the strong one, so only it
writes them. While it is busy you get a language you also read (French for Haitian Creole, Persian
for Pashto, Hindi for Nepali, the hand-written Somali advice on the Somali rivers, otherwise
English). If both are busy, every language gets the English advice, or the hand-written Somali or
Swahili advice on the Somali and Kenyan rivers.

## Languages that were removed

Afar, Amharic, Oromo, Daasanach, Dinka, Luhya, Turkana, Hausa, Malagasy, Burmese and Chichewa were
removed in December 2026 (Android app 1.15.0), because the AI could not write them safely. Read back
into English, one Amharic test told readers to "throw the electric switch on the line to a high
place", and a Hausa one turned "do not walk or drive through flowing water" into "do not walk or
swim".

Anyone who chose one of these now gets Swahili, Arabic, French or English instead. A language comes
back when it passes.

## Reading aloud

*Listen* uses a voice from the country, or the nearest one we have:

| Language | Voice from |
|---|---|
| Bengali | Bangladesh, India |
| English | Britain, the United States, Australia, India, Nigeria, South Africa |
| Spanish | Argentina, Chile, Colombia, Peru, Puerto Rico, Venezuela; one for the rest of Latin America |
| Portuguese | Brazil |
| Arabic | Modern Standard, as on the news |
| French, Turkish, Persian | France, Türkiye, Iran |
| Hindi, Urdu | India, Pakistan |
| Indonesian, Thai, Vietnamese | Indonesia, Thailand, Vietnam |
| Chinese, Japanese | Mainland China, Japan |

Each voice read real advice and was checked for clear words, with every number, time and unit spoken
in full. For other languages, with no signal, or when our server is busy, your device's own voice
reads it if it has one.

The voices are open source and run on Tayari's own server, so nothing is sent to a speech company.
How they were tested, and whose recordings they come from: [voices.md](voices.md).

## Help with your language

If you read one of these languages, look through
[its test translations](language-accuracy/translations.md). Each shows the English, Tayari's
translation, and what that says when read back into English. If something would mislead a reader,
[open an issue](https://github.com/Raul909/Tayari/issues) with the language and the line.

Or just listen: open a place in your country, tap *Listen*, and
[tell us](https://github.com/Raul909/Tayari/issues) if the voice sounds foreign or says a word or a
number wrong.

### Run the test yourself

You need Python 3.12 and a free [Groq](https://console.groq.com) API key in `backend/.env` as
`GROQ_API_KEY=...`:

```bash
cd backend
pip install -r requirements.txt
python scripts/eval_translations.py run --languages bn,ne --out results.json
python scripts/eval_translations.py report results.json
python scripts/eval_translations.py review results.json > review.md
```

To try a language Tayari does not offer yet, first add it to `Language` in
`backend/app/models/schemas.py` and to `LANGUAGE_NAMES` in `backend/app/services/advisory.py`. Each
test advisory takes two or three requests per language, and Groq's free tier limits requests per
model per day.
