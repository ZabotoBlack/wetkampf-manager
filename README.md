# Turnwettkampf-Manager

A competition manager for German amateur gymnastics (DTB standards: P-Stufen & LK).
Role-based: Admins manage the tournament, Judges enter scores, Coaches see their gymnasts.

## Stack

- **Frontend**: React 19 + TypeScript + Vite + Tailwind (CDN, dev mode)
- **Backend**: Django 5 + DRF + Channels (WebSocket live rankings)
- **DB**: PostgreSQL 16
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
│   └── tournament/    # The app: models, DRF views, admin, Channels, scoring
├── Dockerfile         # Multi-stage: node build → python runtime
├── Caddyfile          # Reverse proxy + TLS
├── docker-compose.yml # caddy + app + db
└── .env.example
```

## Tests, code quality and security scanning

Backend tests: `cd backend && pip install --require-hashes -r requirements-dev.txt && pytest` (coverage: `pytest --cov=.`).

Python dependencies are locked: edit `backend/requirements.in` / `requirements-dev.in` and regenerate the lock files `requirements.txt` / `requirements-dev.txt` (exact versions + hashes) with pip-tools on Python 3.13 — the command is in the header of `requirements.in`. CI and the Docker image install them with `--require-hashes --only-binary :all:`. Dependabot updates both files.

| Workflow | What it checks | When |
|---|---|---|
| `sonarqube.yml` | SonarQube Cloud: code quality, SAST (vulnerabilities, security hotspots), line + branch coverage | PRs, `main` |
| `security.yml` | gitleaks (secrets in history), pip-audit + npm audit (dependencies), Trivy (Dockerfile, compose, image) | PRs, `main`, weekly |
| `dast.yml` | OWASP ZAP against the compose stack: baseline scan of the web app, active API scan from a generated OpenAPI description | `main`, weekly, manual |
| `dependabot.yml` | Update PRs for pip, npm, Docker images and GitHub Actions | weekly + on advisories |

SonarQube Cloud setup (once): import the repo at sonarcloud.io, switch *Administration → Analysis Method → Automatic Analysis* **off**, set *Administration → New Code* to **Number of days** (30), and add a project analysis token as repository secret `SONAR_TOKEN`. Keep the default quality gate *Sonar way* (new code only). Optional: require the checks *SonarCloud Code Analysis* and `security` in branch protection for `main`.

## Backups

Postgres WAL is archived to `./backups/wal/` (host-mounted). For point-in-time dumps:

```bash
docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  | gzip > backups/dump-$(date +%Y%m%d-%H%M%S).sql.gz
```

Wire that into host cron for scheduled snapshots.
