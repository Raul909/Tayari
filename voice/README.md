# Tayari's voice

A small service that turns one line of advice into an MP3. Only the API calls it; it
has no public address. What it speaks and how it was tested: [docs/voices.md](../docs/voices.md).

```bash
cd voice
pip install -r requirements.txt
uvicorn server:app --port 8090     # downloads the model (500 MB) the first time
VOICE_URL=http://localhost:8090    # set this for the backend
python -m unittest                 # numbers, times and units
```

It needs about 700 MB of memory and no graphics card. If the server has less than
1.2 GB free when it starts, it stays off rather than take memory from other apps, and
people hear their phone's voice instead. `GET /health` on it, or `/health/voice` on the
API, says how it is doing.

**Adding a voice:** add it to `VOICES` in `server.py`, test it, then offer it for its
countries in `VOICES` in `backend/app/services/speech.py`.
