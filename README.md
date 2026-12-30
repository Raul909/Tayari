<div align="center">

# Tayari

**What could hit where you live, how much warning you'd get, and what to do about it.**

[![Web app](https://img.shields.io/badge/Web_app-tayari.pages.dev-1a56a6)](https://tayari.pages.dev)
[![Android app](https://img.shields.io/github/v/release/Raul909/Tayari?label=Android%20app&color=4f7a57)](https://github.com/Raul909/Tayari/releases/latest)
[![Tests](https://github.com/Raul909/Tayari/actions/workflows/test.yml/badge.svg)](https://github.com/Raul909/Tayari/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-17191c)](LICENSE)

[![Tayari showing the hazards for Nairobi, Kenya](docs/screenshots/dashboard.jpg)](https://tayari.pages.dev)

</div>

Search for any town on Earth. Tayari checks it for nine natural hazards and gives you a short list of
things to do, in plain words. It's free and there's no sign-up.

Flood models, earthquake feeds and volcano bulletins are already public, but each has its own site
and most are written for specialists. Tayari reads them for you.

**Try it:**
[Kathmandu](https://tayari.pages.dev/?lat=27.7172&lon=85.324&name=Kathmandu&country=Nepal&country_code=np) ·
[Manila](https://tayari.pages.dev/?lat=14.5995&lon=120.9842&name=Manila&country=Philippines&country_code=ph) ·
[Yogyakarta](https://tayari.pages.dev/?lat=-7.7956&lon=110.3695&name=Yogyakarta&country=Indonesia&country_code=id) ·
[Phoenix](https://tayari.pages.dev/?lat=33.4484&lon=-112.074&name=Phoenix&country=United+States&country_code=us) ·
[your town](https://tayari.pages.dev)

## What it does

- **Shows only the hazards that apply.** An inland town gets no tsunami card.
- **Gives steps for your work.** A fisher and a teacher get different advice for the same cyclone.
- **Writes in 22 languages and reads most of them aloud.** Each is tested before it's offered.
  [Eleven failed, so we took them out](docs/languages.md#languages-that-were-removed).
- **Is honest about warning time.** Days for a flood, minutes for a tsunami, none for an earthquake.
- **Works on a bad connection.** It opens offline after one visit, and
  [Tayari Lite](https://tayari.pages.dev/lite) is plain text for basic phones.
- **Tells you when risk rises** at the places you save, without an account.

<div align="center">

<img src="docs/screenshots/advice.jpg" alt="Step-by-step advice for extreme heat in Nairobi" width="48%"> <img src="docs/screenshots/bengali.jpg" alt="Earthquake advice for Dhaka in Bengali, being read aloud" width="26%"> <img src="docs/screenshots/lite.jpg" alt="The text-only version showing Beledweyne, Somalia" width="23%">

</div>

> Tayari is not an official warning service. In an emergency, follow your local authorities.

## Run it yourself

You need Python 3.12 and Node 24. No API keys.

```bash
git clone https://github.com/Raul909/Tayari.git
cd Tayari/backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload      # the API, on localhost:8000
```

```bash
cd Tayari/frontend                 # in a second terminal
npm install
npm run dev                        # the web app, on localhost:3000
```

To get AI-written advice and translations, put a free [Groq](https://console.groq.com) key in
`backend/.env` as `GROQ_API_KEY=...`. Without one you get the built-in advice.

| Folder | What it is |
|---|---|
| [`frontend/`](frontend) | Web app: Next.js on Cloudflare Pages |
| [`mobile/`](mobile) | Android app: Flutter |
| [`backend/`](backend) | API: FastAPI |
| [`voice/`](voice) | Reads the advice aloud |

Data comes from the US Geological Survey, the Smithsonian Global Volcanism Program, Copernicus and
Open-Meteo.

## More

- [Using Tayari](docs/guide.md): installing it, alerts, advice by job, common questions
- [Languages](docs/languages.md): how they're tested, and how to help with yours
- [Report a problem or suggest something](https://github.com/Raul909/Tayari/issues)

If Tayari is useful to you, a star helps other people find it.

[MIT licensed](LICENSE). *Tayari* means "preparation" in Hindi.
