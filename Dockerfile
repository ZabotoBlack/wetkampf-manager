# syntax=docker/dockerfile:1.7

# ---- Stage 1: build the React SPA ----
FROM node:26-alpine AS frontend
WORKDIR /src
COPY package*.json ./
# Lock file only, no package install scripts (same as CI).
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY . .
RUN npm run build

# ---- Stage 2: Django + SPA in one image ----
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings

# Debian security fixes that are newer than the base image (found by Trivy in CI).
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system appgroup \
    && useradd --system --gid appgroup --home-dir /app --create-home appuser

WORKDIR /app

# Lock file with exact versions and hashes; wheels only, so no package setup scripts run.
# pip is only needed at build time; removing it also removes its vendored libraries
# (urllib3, msgpack, pkg_resources), which otherwise ship with known vulnerabilities.
COPY backend/requirements.txt ./
RUN pip install --require-hashes --only-binary :all: -r requirements.txt \
    && python -m pip uninstall -y pip

COPY backend/ ./
COPY --from=frontend /src/dist ./frontend_dist

# Build-time collectstatic: needs settings importable but not a real DB.
RUN DJANGO_SECRET_KEY=collectstatic-build-key \
    DJANGO_ALLOWED_HOSTS=localhost \
    DATABASE_URL=sqlite:///tmp/build.sqlite3 \
    python manage.py collectstatic --noinput

RUN chmod +x docker-entrypoint.sh \
    && chown -R appuser:appgroup /app

USER appuser:appgroup

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --retries=5 --start-period=20s \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/health').status==200 else 1)" || exit 1

CMD ["./docker-entrypoint.sh"]
