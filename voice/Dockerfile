# Tayari's voice — built by Coolify from this directory as its own app, with no
# public address. See README.md here.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/app/models \
    HF_HUB_DISABLE_TELEMETRY=1 \
    POKKA_REVISION=1d01f1defb43f71f35869675f0dd00be3a366ed1

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

# The model goes into the image, at a fixed revision: a restart must not depend
# on another site being up, and an update must be somebody's decision.
RUN python -c "import os; from huggingface_hub import snapshot_download; snapshot_download('bgub/pokka', revision=os.environ['POKKA_REVISION'], allow_patterns=['pokka-q8/*'])" \
 && chmod -R a+rX /app/models
ENV HF_HUB_OFFLINE=1

COPY accents.py server.py speaker.py spoken.py words.py ./
COPY voices ./voices

RUN useradd --system --uid 10001 --home-dir /app tayari
USER tayari

ARG SOURCE_COMMIT=unknown
ENV SOURCE_COMMIT=${SOURCE_COMMIT}

EXPOSE 8090

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD curl -fsS "http://127.0.0.1:8090/health" || exit 1

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8090", "--no-server-header"]
