# Tayari for Android

A Flutter app for the same service as [tayari.pages.dev](https://tayari.pages.dev), built for places
where the signal comes and goes. [CHANGELOG.md](CHANGELOG.md) lists what each release brought.

```bash
flutter pub get
flutter run      # talks to a backend on this computer, port 8000
flutter analyze
flutter test
dart run build_runner build   # after changing a class marked @collection
```

`--dart-define=API_BASE_URL=https://…/api` points the app at another API. Release builds use the
real one. Pushing a `v*` tag builds and publishes the APKs.

## Where things are

```
lib/
  main.dart     starts the app
  models/       what the app talks about: a place, a hazard, advice, a report
  services/     everything outside the app
    api/          one client for each part of the server
    speech/       reading advice aloud
                  and the rest: sign-in, location, notifications, what is kept on the phone
  providers/    connects services to the screens (Riverpod)
  ui/           one folder per thing people do, with its screens and their parts
    my_area/      choosing a place, its hazards, saved places, the assistant
    hazard/       one hazard in detail: advice, evidence, higher ground
    basins/       the calibrated river basins
    reports/      community reports
    settings/     role, language, home basin
    account/      signing in
    feedback/     the feedback sheet
    shared/       pieces that more than one feature uses
    home_shell.dart, theme.dart
test/           arranged like lib/
```

## Rules that keep it that way

- **Imports point down.** `ui` → `providers` → `services` → `models`. Services and models know
  nothing about screens.
- **Only `services/api/` knows what the server's JSON looks like.** It hands out models, whose
  `fromJson` is the one place each field is read.
- **Services take what they need in their constructor**, so a test can pass in a fake. Providers are
  the only place they are put together.
- **Screens never show a raw error.** `services/api/api_error.dart` turns one into a sentence.
- **Names stored on the phone do not change**: preference keys, Isar fields and
  `ReportStatus.label`. Phones that update still hold the old data.
- **`models/user_prefs.dart` is read by the backend's tests**, which check that every client offers
  the same languages and roles. Keep its path and the shape of its tables.
