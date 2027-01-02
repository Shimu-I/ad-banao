# Builds the AdBanao image (API + pages). Build from the repository root:  docker build -f backend/Dockerfile -t adbanao .
# Stage 1: build the React app (Node is only needed here, not in the final image).
# Base images are pinned by digest (SEC-SCAN-010); Renovate moves tag and digest together.
FROM node:26-slim@sha256:d1bc497dd8ceb2b022365a924f667bca16d1cfe64079911ede70f426a8346818 AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
# The build also type-checks the tests, and one of them reads this list (P6-09).
COPY tests/contract/messages.json /tests/contract/messages.json
RUN npm run build

# Stage 2: the API image.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production \
    LOG_JSON=true \
    PORT=8000

WORKDIR /app

# Raqm and FriBidi join Bangla letters; Pillow loads FriBidi from the system, and without it production is not ready.
# Debian's security fixes often land before a new base image is published (SEC-SCAN-006: no fixable high/critical).
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends "libfribidi0=1.0.*" "libraqm0=0.10.*" \
    && rm -rf /var/lib/apt/lists/*

# Exact, hash-checked packages only (see requirements.in and docs/07-operations.md).
COPY backend/requirements.txt .
RUN pip install --require-hashes -r requirements.txt

COPY backend/alembic.ini .
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY backend/docker-entrypoint.sh .
# The React app is served by the API itself, so the page and the API share one address (and the cookie just works).
COPY --from=web /web/dist ./web-dist

# Run as a normal user, never root. /data is where uploaded photos go until object storage (P5).
RUN useradd --system --uid 10001 --home-dir /app adbanao \
    && mkdir -p /data/uploads && chown -R adbanao /data \
    && chmod +x docker-entrypoint.sh
ENV UPLOAD_DIR=/data/uploads \
    WEB_DIR=/app/web-dist
# By uid, so the runtime can tell the user is not root without reading /etc/passwd.
USER 10001

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD ["python", "-c", "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8000'),timeout=4)"]

ENTRYPOINT ["./docker-entrypoint.sh"]
