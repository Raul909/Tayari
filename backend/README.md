# Tayari API

What the web app, the text-only pages and the Android app ask: the risk of nine hazards at any
place on Earth, and advice about it that people can act on. FastAPI, with SQLite on your machine
and Postgres in production.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload                  # http://localhost:8000, its routes at /docs
python -m unittest discover -s tests -t .      # no network and no keys needed
pip install ruff && ruff check .
```

No setting is needed to start. `.env.example` lists what each key switches on.

## Where things are

```
app/
  main.py           the app, put together: middleware, routes, files, start and stop
  routers/          one file per group of routes: read the request, call a service, answer
  services/         what the API does for people
    profiles.py       the hazards of a place, remembered and stored for a bad day
    alerts.py         sends a warning by SMS; alert_guard.py stops it going out twice
    push.py           tells people when the risk rises at their places
    speech.py         advice read aloud, by the service in voice/
    maintenance.py    what the server does by itself, every 20 minutes
    ...               accounts, the assistant, feedback, snapshots, and the outside
                      services: sms.py, fcm.py, mailer.py
  advice/           turning a risk into words, in 22 languages
    hazard_advisory.py    for a hazard at a place
    basin_advisory.py     for one of the eight rivers
    llm.py                the language model
    translator.py         translates; translation_checks.py says if it is safe to read
    actions.py, flood_templates.py    text written by people, for when the model fails
  basins/           the eight rivers followed closely: their data, impact and state
  hazards/          the nine hazards
    engine.py         a place in, every risk there out
    context.py        gathers what the feeds say about a place, once for all nine
    assessors/        one file per hazard: reads the context, returns a risk
    feeds/            one file per question to the outside world
    cache.py          what is remembered between requests
  models/           what the API takes and returns, and the database tables
  data/             basins, volcanoes and past floods
  config.py         settings from the environment
  cache_policy.py   how long each answer may be kept
scripts/            run by hand: testing translations, rebuilding app/data
tests/              arranged like app/
uploads/, static/   photos and audio, made at runtime; volumes in production
```

## Rules that keep it that way

- **Imports point down.** `routers` → `services` → `advice` and `basins` → `hazards` → `models`.
  A test checks it, and ruff refuses imports inside functions.
- **Something always goes out.** A feed, the model, the voice or the database may fail. Each has a
  second best: the last good answer, text written by people, or an answer that says what is
  missing. Routes that cannot work without the database answer 503.
- **An assessor only reads the context.** It asks nobody for data and knows nothing of the other
  hazards, so when one fails the other eight still answer.
- **Words are safety text.** Prompts, checks and built-in advice were tested as they are. After
  changing one, run `scripts/eval_translations.py` ([how](../docs/languages.md)).
- **What is stored keeps its form.** Database columns, cache keys and snapshot keys are in use in
  production. A new column goes in `models/db_models.py` and in the lists in `db.py`.
- **The apps depend on the routes.** Names, docstrings and descriptions are part of the published
  OpenAPI document.
