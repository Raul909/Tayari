<div align="center">

# Tayari

**Know what could hit where you live, how much warning you get, and what to do about it.**

Floods, earthquakes, tsunami, volcanoes, storms, heat, wildfire, drought and landslides.<br>
Any place on Earth. Plain words. Local languages. Free.

[![Open the web app](https://img.shields.io/badge/Web_app-tayari.pages.dev-1a56a6)](https://tayari.pages.dev)
[![Android app](https://img.shields.io/github/v/release/Raul909/Tayari?label=Android%20app&color=4f7a57)](https://github.com/Raul909/Tayari/releases/latest)
[![Works on any phone](https://img.shields.io/badge/Any_phone-Tayari_Lite-61666e)](https://tayari.pages.dev/lite)
[![License: MIT](https://img.shields.io/badge/License-MIT-17191c)](LICENSE)

**[Open Tayari](https://tayari.pages.dev)** · **[Download for Android](https://github.com/Raul909/Tayari/releases/latest)** · **[Text-only version](https://tayari.pages.dev/lite)**

![Tayari showing the hazards for Nairobi, Kenya](docs/screenshots/dashboard.jpg)

</div>

*Tayari* means *ready* in Swahili.

## Why it exists

In November 2023 the Shabelle River flooded Beledweyne, Somalia, and half a million people had to leave their homes. Forecasts had seen it coming days earlier. The warning never reached the people who needed it.

This happens again and again. The data exists, but it is stuck in technical dashboards, in English, written for experts. Tayari turns it into a short, clear answer that anyone can act on, on any phone.

## What only Tayari does

| | A typical weather app | Tayari |
|---|---|---|
| **What it covers** | Weather | Nine natural hazards, including earthquakes, volcanoes and tsunami |
| **What it tells you** | Numbers and icons | What is happening and the exact steps to take |
| **Who it is written for** | Everyone the same | You: farmer, pastoralist, teacher, community leader, county officer or general public |
| **Languages** | Major world languages | Also Somali, Swahili, Amharic, Oromo, Arabic, Afar, Dinka, Daasanach, Luhya and Turkana |
| **Warning time** | Rarely mentioned | Always shown, and honest: earthquakes are never presented as predictable |
| **Bad or no internet** | Usually needs a connection | Works offline after one visit, and a text-only version loads on feature phones |
| **Old data** | Not always labelled | Always labelled with when it was checked |

### Highlights

- **Any place on Earth.** Search a town, share your location, or tap an example. No sign-up.
- **Only the hazards that matter there.** A landlocked town gets no tsunami card. What remains is what you actually need to watch.
- **Advice you can follow.** Open any hazard for three or four clear steps, written for your role and in your language.
- **Ask about your place.** Type a question such as *"Is it safe to travel there this week?"* and get an answer based on the latest data.
- **Remembers you, if you want.** A free account keeps your saved places and your situation across phone and computer. Everything else works without one.
- **Built for weak networks.** Opens offline, and the text-only version uses a few kilobytes per page.
- **Text-message alerts.** Send a plain-language warning about any hazard and place by SMS.
- **Community reports.** People on the ground share photo reports, and others reply with advice everyone can see.
- **Tested flood forecasts** for eight East African rivers, checked against real past floods, up to seven days ahead.

## Get Tayari

| Where | How |
|---|---|
| **Web (any computer or phone)** | Open **[tayari.pages.dev](https://tayari.pages.dev)**. Nothing to install. On a phone, choose *Add to Home Screen* in your browser menu to use it like an app. |
| **Android** | Download the latest APK from **[Releases](https://github.com/Raul909/Tayari/releases/latest)**. Most phones: `app-arm64-v8a-release.apk`. Older phones: `app-armeabi-v7a-release.apk`. If Android asks, allow installing apps from your browser. |
| **Basic phones and slow connections** | Open **[tayari.pages.dev/lite](https://tayari.pages.dev/lite)**. Text only, no JavaScript needed. |

## How to use it

1. **Pick a place.** Search for a town or tap *Use my location*.
2. **Read the top box.** It shows the overall level and the one thing to do now.
3. **Tap a hazard** for step-by-step advice. Choose who it is for and the language.
4. **Save the place** to check it in one tap next time, or **ask a question** at the bottom.

<div align="center">

<img src="docs/screenshots/advice.jpg" alt="Step-by-step advice for extreme heat in Nairobi" width="49%"> <img src="docs/screenshots/lite.jpg" alt="The text-only version showing Beledweyne, Somalia" width="24%">

*Left: advice for one hazard. Right: the text-only version.*

</div>

## The nine hazards

| Hazard | Usual warning time |
|---|---|
| River flooding | 1 to 7 days |
| Cyclone and severe storm | 1 to 5 days |
| Extreme heat | 2 to 7 days |
| Wildfire weather | 1 to 5 days |
| Drought | Weeks to months |
| Volcanic activity | Hours to weeks, where the volcano is monitored |
| Landslide | Hours |
| Tsunami | Minutes after an undersea earthquake |
| Earthquake | None. Tayari shows how prepared to be instead |

Heat, drought and fire are judged against what is normal for each place: 38 °C is a usual afternoon in Khartoum and an emergency in Glasgow.

Data comes from trusted public sources: the US Geological Survey, the Smithsonian Global Volcanism Program, the Copernicus flood and terrain services, and Open-Meteo.

## Try these places

| Search for | What you will see |
|---|---|
| Yogyakarta, Indonesia | Volcanic activity first: Merapi is about 30 km away |
| Kathmandu, Nepal | Earthquake readiness, without pretending to predict one |
| Phoenix, Arizona | Wildfire weather and drought; heat stays low because summer heat is normal there |
| Chennai, India | A tsunami card on a quiet coast, because the danger is 1,500 km away, as in 2004 |
| Beledweyne, Somalia | One of the eight tested flood rivers |

## Questions

**Is it free?** Yes, completely, with no ads.

**Do I need an account?** No. An account only adds saved places and an assistant that remembers your situation across devices.

**Does it work on iPhone?** Yes, through the web app. Add it to your home screen from Safari.

**Is this an official warning service?** No. Tayari helps you understand risk and prepare. Always follow instructions from your local authorities and emergency services.

**Something looks wrong.** Use the *Feedback* button in the app, or [open an issue](https://github.com/Raul909/Tayari/issues).

## Run it yourself

Tayari has three parts: a Python backend, a Next.js web app and a Flutter Android app.

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # all keys are optional; see the comments inside
uvicorn app.main:app --reload --port 8000

# Web app (second terminal)
cd frontend && npm install && npm run dev      # http://localhost:3000

# Android app
cd tayari_mobile && flutter pub get && flutter run
```

It runs without any keys. A free [Groq](https://console.groq.com) key adds written advice in every language and the question feature; [Twilio](https://www.twilio.com) details turn on real text messages.

## Coming next

- Alerts by SMS shortcode and USSD for basic phones
- Voice advisories by phone call, for people who cannot read
- Notifications when the risk changes for a saved place
- Directions to the nearest safe high ground
- Satellite checks of flood reports and active fires

Ideas are welcome: [open an issue](https://github.com/Raul909/Tayari/issues).

## Support Tayari

If you find Tayari useful, or believe early warnings should reach everyone, **please star this repository**. It helps more people discover it.

## License

[MIT](LICENSE). Free to use, change and share.
