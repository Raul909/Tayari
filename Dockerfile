# Tayari API — built by Coolify from this repository (Dockerfile build pack).
#
# The image holds only the backend. Two directories are written at runtime and
# are mounted as Coolify persistent volumes so a redeploy never loses them:
#   /app/backend/uploads        community report photos
#   /app/backend/static/audio   generated voice notes
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# curl is what Coolify's container health check calls.
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/ ./backend/
WORKDIR /app/backend

# Unprivileged runtime user. The two data directories are created and owned by
# it here, so a fresh named volume mounted over them inherits that ownership.
RUN useradd --system --uid 10001 --home-dir /app tayari \
 && mkdir -p uploads static/audio \
 && chown -R tayari:tayari uploads static/audio
USER tayari

ARG SOURCE_COMMIT=unknown
ENV SOURCE_COMMIT=${SOURCE_COMMIT}

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS "http://127.0.0.1:${PORT:-8080}/health" || exit 1

# One worker: the hazard caches and request coalescing live in process memory,
# and splitting them across workers would halve their hit rate. The event loop
# handles concurrency; the box's CPUs are shared with other apps anyway.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*' --timeout-keep-alive 30 --no-server-header"]
