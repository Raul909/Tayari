# Tayari's voice

A small service that turns one line of advice into an MP3. Only the API calls it; it
has no public address. What it speaks and how it was tested: [docs/voices.md](../docs/voices.md).

```bash
cd voice
pip install -r requirements.txt
uvicorn server:app --port 8090     # downloads the model (500 MB) the first time
VOICE_URL=http://localhost:8090    # set this for the backend
python -m unittest                 # needs no model
```

```
server.py     the two requests it answers, one line at a time
speaker.py    a line of text into an MP3, with every word in it
accents.py    the accents it has, and the voice behind each
spoken.py     figures written out: "03:40" is not a word
words.py      the words that takes, for each language
voices/       voices made from recordings of local speakers, with credits
```

It needs about 700 MB of memory and no graphics card. If the server has less than
1.2 GB free when it starts, it stays off rather than take memory from other apps, and
people hear their phone's voice instead. `GET /health` on it, or `/health/voice` on the
API, says how it is doing.

**Adding a voice:** add it to `accents.py`, test it, then offer it for its countries in
`VOICES` in `backend/app/services/speech.py`. After changing how a voice sounds, raise
`VERSION` there too, or people keep hearing the clips already made.
