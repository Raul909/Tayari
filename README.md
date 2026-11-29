<div align="center">

# Tayari

**Early warnings for floods, earthquakes, storms and six more hazards, for any place on Earth, in plain words and local languages.**

*Tayari* means *ready* in Swahili.

[![Open the web app](https://img.shields.io/badge/Web_app-tayari.pages.dev-1a56a6)](https://tayari.pages.dev)
[![Android app](https://img.shields.io/github/v/release/Raul909/Tayari?label=Android%20app&color=4f7a57)](https://github.com/Raul909/Tayari/releases/latest)
[![Works on any phone](https://img.shields.io/badge/Any_phone-Tayari_Lite-61666e)](https://tayari.pages.dev/lite)

![Tayari showing the hazards for Nairobi, Kenya](docs/screenshots/dashboard.jpg)

</div>

## Why Tayari exists

In November 2023 the Shabelle River displaced half a million people around Beledweyne, Somalia. The forecasts saw it coming days ahead. The warning never reached the people on the riverbank.

That is the usual story. The data exists, but it sits in dashboards, in English, written for scientists. Tayari turns it into a short answer anyone can act on: **what could affect where you are, how much warning you get, and what to do about it**, in your language, on whatever phone you have.

It is free, needs no account, and works for any place on Earth.

## What makes it different

- **Nine hazards, anywhere.** Floods, earthquakes, tsunami, volcanoes, cyclones and severe storms, extreme heat, wildfire weather, drought and landslides, checked against live public data for any town or coordinate.
- **Advice, not just a risk score.** Every hazard comes with clear steps written for who you are: a farmer, a pastoralist, a teacher, a community leader, a county officer, or the general public.
- **In the languages people speak.** English, Somali, Swahili, Amharic, Oromo, Arabic, Afar, Dinka, Daasanach, Luhya and Turkana, offered only where they are actually spoken.
- **Honest about warning time.** Each hazard says how much notice you realistically get. Earthquakes are never presented as predictable. Hazards that cannot happen where you are (a tsunami in a landlocked town) are left out, so the real ones stand out.
- **Never passes old data off as new.** Every answer shows when it was checked. If a data source is down, Tayari shows the last known result and says how old it is.
- **Works offline.** Open the web app once, and it keeps working without a connection, showing what was last saved on your device.
- **Works on any phone.** [Tayari Lite](https://tayari.pages.dev/lite) gives the same check and advice as tiny text pages that load on feature phones, Opera Mini and very slow networks, with no JavaScript needed.
- **Ask about your place.** Ask questions like "is it safe to travel there this week?" and get an answer based on the live data. With a free account, Tayari remembers your situation and your saved places across devices.
- **SMS alerts.** Send a plain-language warning for any hazard and place to a phone by text message.
- **Community reports.** People on the ground post geotagged photo reports, and others reply with advice everyone can see.
- **Calibrated flood forecasts** for eight East African rivers, tested against real historical floods (including Beledweyne 2023), for up to seven days ahead.

## Get Tayari

| | |
|---|---|
| **On the web** | Open **[tayari.pages.dev](https://tayari.pages.dev)**. Nothing to install. On a phone, use your browser's *Add to Home Screen* to keep it like an app. Works on iPhone and Android. |
| **Android app** | Download from **[the latest release](https://github.com/Raul909/Tayari/releases/latest)**. Pick `app-arm64-v8a-release.apk` (most phones from the last several years) or `app-armeabi-v7a-release.apk` (older phones). Open it and allow installing from your browser if Android asks. |
| **Any phone** | Open **[tayari.pages.dev/lite](https://tayari.pages.dev/lite)**. Text only, a few kilobytes per page. |

## How to use it

1. **Choose a place.** Search for a town, tap *Use my location*, or pick an example.
2. **Read the answer.** The top box tells you the overall level and what to do now. Below it, every hazard that applies is listed with how much warning it gives.
3. **Open a hazard** for step-by-step advice. Choose who it is written for and the language.
4. **Save the place** to check it again in one tap, or **ask a question** about it at the bottom of the page.

<div align="center">

<img src="docs/screenshots/advice.jpg" alt="Advice for extreme heat in Nairobi, written for the general public" width="49%"> <img src="docs/screenshots/lite.jpg" alt="Tayari Lite showing Beledweyne, Somalia as a plain text page" width="24%">

*Left: advice for one hazard. Right: the same check in Tayari Lite.*

</div>

## The nine hazards

| Hazard | How much warning you usually get |
|---|---|
| River flooding | 1 to 7 days |
| Cyclone and severe storm | 1 to 5 days |
| Extreme heat | 2 to 7 days |
| Wildfire weather | 1 to 5 days |
| Drought | Weeks to months |
| Volcanic activity | Hours to weeks, where a volcano is monitored |
| Landslide | Hours |
| Tsunami | Minutes after an undersea earthquake |
| Earthquake | None. No one can forecast earthquakes, so Tayari shows how prepared to be instead |

Heat, drought and fire are judged against each place's own normal weather. 38 °C is an ordinary afternoon in Khartoum and an emergency in Glasgow, and Tayari treats them that way.

The data comes from public, well-known sources: the US Geological Survey, the Smithsonian Global Volcanism Program, the Copernicus flood and terrain services, and Open-Meteo.

## Try these places

| Search for | What you will see |
|---|---|
| Yogyakarta, Indonesia | Volcanic activity first, because Merapi is about 30 km away |
| Kathmandu, Nepal | Earthquake readiness at a raised level, without pretending to predict one |
| Phoenix, Arizona | Wildfire weather and drought, while heat stays low because summer heat is normal there |
| Chennai, India | A tsunami card on a quiet coast, because the danger comes from 1,500 km away, as in 2004 |
| Beledweyne, Somalia | One of the eight calibrated rivers |

## Run it yourself

Tayari has three parts: a Python (FastAPI) backend, a Next.js web app, and a Flutter Android app.

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # optional keys are explained inside
uvicorn app.main:app --reload --port 8000

# Web app (in another terminal)
cd frontend
npm install
npm run dev                 # http://localhost:3000

# Android app
cd tayari_mobile
flutter pub get
flutter run
```

Everything runs without any keys: the hazard data is public, and without an AI key Tayari uses its built-in advisories. A free [Groq](https://console.groq.com) key adds written advice in every language and the question-answering feature; [Twilio](https://www.twilio.com) credentials turn on real SMS.

## What is next

- Alerts by SMS shortcode and USSD, for basic phones
- Voice advisories by phone call, for people who cannot read
- Push notifications when the risk changes for a saved place
- Safe-route guidance to the nearest high ground
- Satellite checks of flood reports and active fires

Have an idea that would help your community? [Open an issue](https://github.com/Raul909/Tayari/issues).

## Support the project

If Tayari is useful to you, or you think it should exist, **give it a star**. It helps more people find it.

Found a problem or have feedback? Use the *Feedback* button in the app, or [open an issue](https://github.com/Raul909/Tayari/issues).
