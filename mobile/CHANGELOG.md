# Changelog

All notable changes to the Tayari Mobile App will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Each version corresponds to a `v*` git tag; pushing a tag builds and publishes the
split-per-ABI release APKs via the "Build and Release APK" workflow.

## [1.16.3] - 2026-12-30
### Fixed
- A long first sentence no longer hands the whole reading to the phone's own
  voice. The title waits up to ten seconds for it, then starts.

## [1.16.2] - 2026-12-30
### Fixed
- Listen no longer goes silent after the title. It starts once the first
  sentence is ready too, and if that cannot be fetched your phone's voice reads
  everything, not only the rest.

## [1.16.1] - 2026-12-30
### Fixed
- Every saved place now shows its risk level. Places whose coordinates end in a
  zero, such as Beledweyne, were left blank.
- Community reports show the time where you are, not UTC.
- Refreshing the basins says so when the server could not be reached, instead of
  "up to date".
- Creating an account asks for 8 characters in the password from the start, as
  the server does.
- Rows in lists show your tap again.

### Changed
- The code is reorganised by feature, with more tests. mobile/README.md
  describes where things are.

## [1.16.0] - 2026-12-26
### Changed
- **Listen now has the accent of the country the advice is for.** Bengali for
  Bangladesh sounds Bangladeshi, and Hindi, Urdu, Arabic, Spanish and others
  have tested, natural voices too. They are open source and run on Tayari's own
  server. The full list is in docs/voices.md.
- With no signal, or for a language without a tested voice, your phone's voice
  reads the advice. It is now chosen for the country and for how natural it is.
- Numbers, times and units are read out in full.

## [1.15.0] - 2026-12-22
### Added
- **21 languages besides English, each tested before it is offered:** Somali,
  Swahili, Arabic, Hindi, Bengali, Urdu, Nepali, Tamil, Chinese, Japanese,
  Indonesian, Filipino, Vietnamese, Thai, Turkish, Persian, Pashto, Spanish,
  Portuguese, French and Haitian Creole. A place offers the ones spoken there.
  Results are in docs/language-accuracy.md.
- **Advice for more kinds of work:** fisher or boat operator, outdoor or
  construction worker, driver, shopkeeper or trader, health worker, parent or
  carer, and visitor or traveller, alongside the existing roles.
- The app starts in your phone's language when Tayari writes it, and languages
  are listed in their own script (বাংলা, हिन्दी, Español).
- Listen reads aloud in every language your phone has a voice for.
- Urdu, Persian and Pashto advice reads right to left.

### Removed
- **Afar, Amharic, Oromo, Daasanach, Dinka, Luhya and Turkana.** In testing,
  the AI could not write them safely: it reversed instructions, looped, or
  handed back the English. If you chose one, the app now shows Swahili, Arabic
  or English instead. The Ethiopian rivers are in English for now.

## [1.14.0] - 2026-11-30
### Changed
- **Updates now install over the previous version.** Releases are signed with
  Tayari's permanent key. Earlier versions were each signed with a throwaway
  key, so every update needed the old app removed first. Install this version
  once (uninstall older Tayari apps first); from now on, new versions install
  straight over it and keep your saved places.
- Alerts use a new, restricted Firebase key.

## [1.13.0] - 2026-11-30
### Added
- **Alerts when the risk rises.** Turn on "Notify me when risk rises" above
  Your places, and your phone is alerted when the level at any of your saved
  places goes up to moderate or higher. Tap the alert to open that place. No
  account needed.

### Changed
- **New app ID (`in.launchpixel.tayari`).** If you have an earlier version,
  this one installs as a separate app: open it once, then uninstall the old
  Tayari. Saved places on the phone do not carry over; signed-in places do.

## [1.12.0] - 2026-11-30
### Added
- **Your places.** Save any place with one tap and see its current level at
  the top of My area. A place whose risk has gone up since you last opened it
  is marked "risen". No account needed; with one, your places follow you to
  the website and other phones.
- **Ask about this place.** Ask questions such as "is it safe to travel there
  this week?" and get an answer from the latest data. Signed in, Tayari
  remembers what you told it, so later answers fit your situation.
- **Listen.** Advice can be read aloud by your phone, in any language your
  phone has a voice for.
- **Nearest higher ground.** Flood and tsunami screens show the nearest
  clearly higher spot, how far and which way, with walking directions.

### Changed
- **Clearer recent events**: magnitude, how long ago, distance and depth,
  newest first; tap one for its official page.
- **Feedback has two modes**: share feedback with a rating, or report a
  problem (the app version and phone model are attached so it can be fixed).
  You can leave an email for a reply.
- Your role and language follow your account, so advice is written for you
  on every device.
- A new app icon, and a plainer look that matches the website.

## [1.11.0] - 2026-11-29
### Changed
- **Sign-in works again.** Accounts now live on Tayari's own server instead of
  an outside service that was paused, which had stopped sign-in for everyone.
  Accounts made before this release are gone with that service, so sign up
  again; it takes a few seconds and there is no confirmation email to wait for.
- **Faster and always on.** The app talks to Tayari's new server, which no
  longer sleeps when idle. If the edge network is unavailable, the app goes to
  that server directly.
- You stay signed in when you are offline; the app only signs you out if the
  server says your session has ended.

### Removed
- The outside sign-in library, which also makes the app a little smaller.

## [1.10.0] - 2026-10-13
### Changed
- **Faster, and up when the server is asleep.** The app now reaches Tayari
  through its edge network, which answers from a nearby copy for places people
  have checked recently. When the server is waking up or down, you get the last
  saved answer straight away, with how old it is, instead of a long wait. If the
  edge network itself is unavailable, the app goes to the server directly.
- **Clear icons instead of emoji.** Each hazard has its own line icon in its
  colour (flood, earthquake, tsunami, volcano, storm, heat, wildfire, drought,
  landslide), and they look the same as on the website.
- **Simpler feedback rating.** Rate from 1 to 5 (*Very poor* to *Very good*)
  instead of picking a face.

### Fixed
- Feedback is delivered straight from the phone and recorded once, instead of
  first waiting on a server that could not send it.

## [1.9.0] - 2026-10-04
### Added
- **My area — nine hazards, anywhere.** The app now opens on the same question
  as the web dashboard: *what threatens where I am?* Use your location or search
  any town, and Tayari checks flooding, earthquakes, tsunami, volcanoes, storms,
  heat, wildfire, drought and landslides there. The answer leads in plain words
  (*All clear for now*, *Stay alert*, *Take action*), with one tap to what to do
  about the most urgent hazard.
- **Hazard details, advice first.** Opening a hazard shows the advice for your
  role and language before the readings it is based on.
- **Works offline.** The last place you checked and its result are kept on the
  phone and shown immediately, with how old they are, while a fresh check runs.

### Changed
- **Bottom navigation.** *My area*, *Basins*, *Reports* and *Settings* are now
  labelled tabs under your thumb, instead of five unlabelled icons in the top
  bar. Feedback lives in Settings.
- Faint grey text is darker so it can be read outdoors.

## [1.8.0] - 2026-07-31
### Added
- **Optional sign-in.** You can now create a Tayari account or sign in from the
  home screen (the account icon, top-right) — the same accounts as the web
  dashboard. Sign in, create an account, and reset a forgotten password are all
  supported, and the dialog closes with a small × in the corner. It stays
  entirely **optional**: the app opens straight to the map and works fully
  signed-out. Sign-in talks to the account service directly, so it keeps working
  even when the reports/forecast server is still waking up.

### Fixed
- **White Nile (Bor) no longer shows a blank "—" on the home list.** When the
  upstream river-data feed briefly had no reading for a basin (most often the
  White Nile at Bor), the home list dropped it to no risk / no probability. The
  server now uses a wider data window and remembers each basin's last good
  reading, so a momentary gap no longer blanks out a basin.
- **Clearer message when reports can't load.** The community reports screen used
  to always say *"check your connection"* — even when your connection was fine
  and the server was the one waking up. It now tells them apart: a server that's
  starting up says so, and *Retry* works once it's back.

## [1.7.0] - 2026-07-30
### Added
- **Ask about the advisory (chat).** The basin screen now has the same
  follow-up chat as the web dashboard: tap *Ask about this advisory* to ask up
  to 5 questions about the forecast — *"What should I do with my livestock?"* —
  and get answers written for your selected audience and language. The remaining
  question count is shown, and the thread resets when you change audience or
  language. Chat needs a connection (the model runs on the server); when offline
  it says so instead of failing silently.

### Fixed
- **Feedback now actually reaches the team.** Feedback submitted from the app was
  being accepted but never delivered — the email service was silently rejecting
  it because the app didn't send a web origin, and a "success" HTTP code hid the
  failure. The app now sends the required origin and checks the service's real
  result, so your rating and comments land in the team's inbox (with a direct
  fallback if the backend is unreachable). *(You may need v1.7.0 for this;
  earlier builds could not deliver feedback.)*

## [1.6.0] - 2026-07-30
### Added
- **Send feedback from the app.** A new feedback sheet — reachable from the
  toolbar on the home map and from *My settings* — lets you rate the app with a
  quick emoji (angry → very happy), pick a subject (Bug, Suggestion, Other), and
  add a comment. This mirrors the feedback tool on the web dashboard. Your
  feedback goes to the team even when the backend is cold or offline: if the
  server can't be reached the app delivers it directly, so nothing is lost.
- **"Not in your language" notice.** When an advisory can't be written in the
  language you asked for and the backend falls back to a regional language or
  English, the basin screen now shows a small note — *"Shown in Amharic —
  Daasanach isn't available right now."* — instead of silently switching
  languages on you. The delivered language is remembered offline with the
  cached advisory, so the notice is still accurate without a connection.

## [1.5.1] - 2026-07-19
### Added
- **Right-to-left Arabic.** Advisories written in Arabic now display
  right-to-left in the basin screen. The app detects the script in the text
  itself, so an Arabic advisory delivered as the fallback for another language
  also renders correctly.

### Changed
- Server-side (no app update needed, listed for completeness): languages the AI
  cannot write (Daasanach, Afar, Turkana…) now arrive in the basin's regional
  language instead of unreadable output, and English/Arabic advisories include a
  spoken voice note again.

## [1.5.0] - 2026-07-19
### Added
- **Teacher and Student audiences.** Advisories can now be written for a teacher
  (safety of students and school property) or a student, alongside the existing
  farmer, pastoralist, county-officer, community-leader and general roles.

### Changed
- **Clearer, leak-free translations.** Non-English advisories are now checked for
  foreign-script characters and untranslated English, retried once when a leak is
  found, and scrubbed of any stray glyph before display — so problems like a
  Chinese character slipping into an Arabic advisory, or "within 2 days" left in a
  Somali one, no longer reach readers.
- The on-device advisory fallback now covers all 11 supported languages (it
  previously defaulted six of them to English when the backend was unreachable).

### Fixed
- **Advisory card no longer shows up empty.** When the backend serves a basin
  forecast without an inline advisory, the app now fetches it from the dedicated
  advisory endpoint instead of leaving the card blank.

## [1.4.1] - 2026-07-17
### Fixed
- **Release build (APK):** Removed a machine-specific `org.gradle.java.home`
  override from `android/gradle.properties` that pinned a local macOS JDK path
  (`/Library/Java/JavaVirtualMachines/jdk-25.jdk`). It broke the Ubuntu CI build
  with *"Java home supplied is invalid"*, so **1.4.0 never produced an APK**. The
  Android build now resolves the JDK from the environment and targets Java 21 on
  any machine.

### Changed
- Synced the app's internal version (`pubspec.yaml`) with the release-tag series
  — it had drifted to `1.2.1+5` while tags advanced to `v1.4.x`.

## [1.4.0] - 2026-07-17
> The APK for this tag failed to build in CI (see 1.4.1). Install **1.4.1**,
> which ships the same app plus the build fix.

### Added
- Per-endpoint API rate limiting to keep the backend stable under load.
- Optimized cron ping schedule to reduce redundant wake-ups.

### Fixed
- Corrected population-at-risk figures end-to-end so basin exposure numbers match
  official estimates.

## [1.3.0] - 2026-07-17
### Added
- Community advice threads: responders can reply to field reports in-app.
- Supabase phone authentication for secure alert dispatch.
- Two-step LLM translation pipeline with Hugging Face TTS voice notes for
  multilingual advisories.
- Responsive layouts and a chat-based advisory assistant.

### Fixed
- Mobile map and camera stability on low-end Android (cooperative gestures,
  resize handling).

## [1.2.0] - 2026-07-16
### Added
- Initial public release of the Tayari Mobile App.
- Core map visualization with flood-risk gradients across five African basins.
- Multilingual advisory fetching with on-device owner preferences (Isar).
- Community reporting with photo capture and geolocation.
