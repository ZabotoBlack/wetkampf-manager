# Turnwettkampf-Manager

A competition manager for German amateur gymnastics (DTB standards: P-Stufen & LK).
Role-based: Admins manage the tournament, Judges enter scores, Coaches see their gymnasts.

## Stack

- **Frontend**: React 19 + TypeScript + Vite + Tailwind CSS 3 (compiled at build time)
- **Backend**: Django 6 + DRF + Channels (WebSocket live rankings)
- **Competition rules**: `backend/domain/` — framework-free, exact points, specified by the frozen tests in `backend/tests/spec/`
- **DB**: PostgreSQL 18
- **Proxy / TLS**: Caddy 2

Frontend and backend ship together in a single image; Caddy reverse-proxies everything to it.

## Run with Docker Compose

```bash
cp .env.example .env
# edit .env — at minimum set DJANGO_SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build
```

Then seed the demo data (creates the three demo users):

```bash
docker compose exec app python manage.py seed_demo
```

Open http://localhost — log in with one of:

| Role  | PIN  |
|-------|------|
| Admin | 9999 |
| Judge | 1234 |
| Coach | 1111 |

The Django admin (CSV/Excel roster import, audit history) is at http://localhost/admin/ — use username `admin`, password `admin`, then change it.

## Production

Set `SITE_ADDRESS=yourdomain.com` in `.env`. Caddy will auto-provision a Let's Encrypt cert.

Also flip:
- `DJANGO_DEBUG=0`
- `DJANGO_ALLOWED_HOSTS=yourdomain.com`
- `DJANGO_CSRF_TRUSTED_ORIGINS=https://yourdomain.com`

With `DJANGO_DEBUG=0` the site is HTTPS-only: secure cookies, redirect to HTTPS (`DJANGO_SSL_REDIRECT`, default on) and HSTS (`DJANGO_HSTS_SECONDS`, default 3600). Behind Caddy, `TRUST_PROXY=true` (set in `docker-compose.yml`) makes login rate limits use the real client address.

## Competition workflow (`/api/v2`)

Registration, judging and results on the domain rules (P-Stufen, Kür modifiziert, E-Note averaging, rankings, titles):

- **Staff:** `docker compose exec app python manage.py wk_staff <username> organiser` (roles: `organiser`, `head_judge`, `appeals`, `secretary`); a Django superuser acts as organiser. Login: `POST /api/v2/auth/staff`.
- **Clubs:** the organiser creates an invite link per club (`POST /api/v2/competitions/<id>/club-invites`); clubs register gymnasts, judges, Boden music, or upload an Excel list (`entries-import`, template `entry-template.xlsx`).
- **Judges:** per apparatus panel the organiser issues 6-digit seat PINs; judges log in with `POST /api/v2/auth/seat` and enter E marks, D1 confirms.
- **Results and printing:** class results, titles, live events, results Excel, certificates (PDF onto pre-printed forms, with a calibration page).

Competition state is an append-only journal (`wk_journal`), replayed on start-up; it is also the audit trail and the export (`GET /api/v2/competitions/<id>/export`). Run a single app process (the container does). `E_TOLERANCE` (default `0.5`) flags E marks that differ by more than that.

## Local frontend dev (without Docker)

```bash
npm install
npm run dev       # http://localhost:3000 — proxies /api, /admin, /ws to :8000
```

Run the backend separately (e.g. `cd backend && DJANGO_SECRET_KEY=dev DATABASE_URL=... python manage.py runserver`) if you want hot-reload on both sides.

## Repo layout

```
.
├── App.tsx, views/, components/, context/, services/   # React frontend
├── backend/
│   ├── config/        # Django project (settings, urls, asgi)
│   ├── tournament/    # Clubs, teams, gymnasts, scores, rankings (/api/)
│   ├── competition/   # Registration, judging, results, files (/api/v2/), journal
│   ├── domain/        # Competition rules (framework-free)
│   ├── fileio/        # Excel import/export, certificate PDF
│   └── tests/spec/    # Frozen executable specification (hash-locked)
├── docs/              # Plan, spec changelog, CI design
├── Dockerfile         # Multi-stage: node build → python runtime
├── Caddyfile          # Reverse proxy + TLS
├── docker-compose.yml # caddy + app + db
└── .env.example
```

## Tests, code quality and security scanning

Backend tests: `cd backend && pip install --require-hashes -r requirements-dev.txt && pytest` (coverage: `pytest --cov=.`).

Python dependencies are locked: edit `backend/requirements.in` / `requirements-dev.in` and regenerate the lock files `requirements.txt` / `requirements-dev.txt` (exact versions + hashes) with pip-tools on Python 3.13 — the command is in the header of `requirements.in`. CI and the Docker image install them with `--require-hashes --only-binary :all:`. Dependabot updates both files.

Pipeline: one workflow `ci.yml` for pull requests and `main` (backend lint/checks/tests with coverage, SonarQube Cloud, frontend type check + build, pip-audit/npm audit, gitleaks, image build + Trivy) plus `dast.yml` (OWASP ZAP against the compose stack) and Dependabot. Design, free-tier budget and limits: [docs/ci.md](docs/ci.md).

SonarQube Cloud setup (once): import the repo at sonarcloud.io, switch *Administration → Analysis Method → Automatic Analysis* **off**, set *Administration → New Code* to **Number of days** (30), and add a project analysis token as repository secret `SONAR_TOKEN`. Keep the default quality gate *Sonar way* (new code only).

## Backups

Postgres WAL is archived to `./backups/wal/` (host-mounted). For point-in-time dumps:

```bash
docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  | gzip > backups/dump-$(date +%Y%m%d-%H%M%S).sql.gz
```

Wire that into host cron for scheduled snapshots.
