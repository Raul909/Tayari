"""
The folders the API reads and writes.

`uploads` and `static/audio` are mounted volumes in production. They are found from this
file's own place, so moving it moves them.
"""

from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]

DATA = BACKEND / "app" / "data"
UPLOADS = BACKEND / "uploads"
AUDIO = BACKEND / "static" / "audio"
