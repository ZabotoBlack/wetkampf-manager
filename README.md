<div align="center">
<img width="1200" height="475" alt="GHBanner" src="https://github.com/user-attachments/assets/0aa67016-6eaf-458a-adb2-6e31a0763ed6" />
</div>

# Turnwettkampf-Manager

React + FastAPI application for competition management and scoring.

## Local Development

### Prerequisites
- Node.js
- Python 3.12+
- PostgreSQL (or Docker)

### Frontend
1. Install dependencies:
   `npm install`
2. Start dev server:
   `npm run dev`

### Backend
1. Install backend dependencies:
   `pip install -r backend/requirements.txt`
2. Start backend from `backend/`:
   `uvicorn main:app --host 127.0.0.1 --port 8000`

## Competition API v2 (`/api`)

The competition workflow (registration, judging, results) lives in `backend/api/` and is
mounted at `/api`. The rules themselves are in `backend/domain/` and are fixed by the
frozen executable specification in `backend/tests/spec/` (see
[docs/competition-software-plan.md](docs/competition-software-plan.md)).

- **Persistence:** every accepted action is appended to a journal (`wk_journal`) and
  replayed on startup. The journal is also the audit trail and the export
  (`GET /api/competitions/{id}/export`). Music files are stored in `wk_blobs`.
- **Logins:** staff (organiser, head judge, Schiedsgericht, secretary) with
  username + password; clubs through an invite link token; judges per seat with a
  6-digit PIN. Sessions are HttpOnly cookies; mutating requests need the
  `X-CSRF-Token` header matching the `wk_csrf` cookie. Failed logins are rate limited
  per client (`TRUST_PROXY=true` behind Caddy).
- **First organiser:** set `BOOTSTRAP_ADMIN_USERNAME` / `BOOTSTRAP_ADMIN_PASSWORD`; the
  account is created once, while no staff account exists.
- **Points** are exchanged as strings (`"1.2"`, `"13.800"`), never as JSON numbers.
- **Without Postgres** (laptop mode): `API_DATABASE_URL=sqlite+aiosqlite:///./wettkampf.db`.
- **Tests:** `cd backend && pip install -r requirements-dev.txt && pytest`

## Secure Environment Variables

Backend reads all security-sensitive values from environment variables.

Required for production:
- `SECRET_KEY` (at least 32 random characters)
- `DB_PASSWORD`

Recommended:
- `ENV=production`
- `DEBUG=false`
- `ENABLE_DEMO_AUTH=false`
- `COOKIE_SECURE=true`
- `CORS_ORIGINS=https://your-domain.example`

Development-friendly values:
- `ENV=development`
- `DEBUG=true`
- `ENABLE_DEMO_AUTH=true` (optional)
- `COOKIE_SECURE=false` (only when running over HTTP localhost)
- `CORS_ORIGINS=http://127.0.0.1:3000,http://localhost:3000`

## Docker Compose

The compose setup is production-oriented and enforces secret presence.

Default behavior is now HTTPS-by-default via Caddy with internal/self-signed certificates.
Use `.env.example` as a baseline and create your own `.env`.

Example (PowerShell):
```powershell
$env:SECRET_KEY = "replace-with-strong-random-secret-at-least-32-chars"
$env:DB_PASSWORD = "replace-with-strong-db-password"
$env:ENV = "production"
$env:DEBUG = "false"
$env:ENABLE_DEMO_AUTH = "false"
$env:COOKIE_SECURE = "true"
$env:CORS_ORIGINS = "https://localhost"
$env:CADDY_SITE_ADDRESS = "localhost"
$env:CADDY_HSTS_MAX_AGE = "3600"
docker-compose up --build
```

### HTTPS Profiles

1. Default local/self-signed (recommended for local full-stack testing):
   - `docker-compose up --build`
   - Caddy serves HTTPS on `https://localhost` with internal CA certs.
2. Production with ACME certificates:
   - Set `CADDY_SITE_ADDRESS` to your public domain.
   - Set `CADDY_ACME_EMAIL`.
   - Run `docker-compose -f docker-compose.yml -f docker-compose.acme.yml up --build -d`
3. Production with mounted certificates:
   - Put certificate/key at `./certs/cert.pem` and `./certs/key.pem`.
   - Set `CADDY_SITE_ADDRESS` to your domain.
   - Run `docker-compose -f docker-compose.yml -f docker-compose.certs.yml up --build -d`

### Local Trust For Internal Certificates

When using local internal certs, browsers may not trust the certificate authority at first.
Use one of these approaches:

1. Accept certificate warnings locally (quickest, less ergonomic).
2. Import Caddy internal CA into your local trust store for warning-free HTTPS testing.

### Ports And Routing

- Port `80` is used only to redirect to HTTPS.
- Port `443` serves the web GUI and proxies API routes to the backend.
- Bare `/rankings` remains SPA-routed while `/rankings/*` API endpoints are proxied.

## Security Notes

- Authentication now uses HttpOnly cookies for access/refresh tokens.
- CSRF protection is enforced for authenticated state-changing endpoints.
- Demo PIN auth is disabled by default and blocked in production.
- Frontend no longer stores JWTs in localStorage.
- Refresh token sessions are persisted server-side and rotated on refresh.
- Refresh endpoint is rate-limited more strictly and score submission has per-minute limits.
- Token issuance now uses timezone-aware UTC timestamps consistently.

## Code Quality and Security Scanning

| Workflow | What it checks | When |
|---|---|---|
| `spec.yml` | Spec lock + executable specification | every push / PR |
| `sonarqube.yml` | SonarQube Cloud: code quality, SAST (vulnerabilities, security hotspots), coverage | PRs, `main` |
| `security.yml` | gitleaks (secrets in history), pip-audit + npm audit (dependencies), Trivy (Dockerfiles, compose, images) | PRs, `main`, weekly |
| `dast.yml` | OWASP ZAP against the compose stack: baseline scan of the web app, active API scan from `/api/openapi.json` | `main`, weekly, manual |
| `dependabot.yml` | Update PRs for pip, npm, Docker images and GitHub Actions | weekly + on advisories |

One-time setup for SonarQube Cloud:

1. Sign in at [sonarcloud.io](https://sonarcloud.io) with GitHub, create the organization and import this repository.
2. In the project: *Administration → Analysis Method* → switch **Automatic Analysis off** (analysis runs in GitHub Actions so it includes test coverage).
3. *My Account → Security* → generate a token; add it in GitHub as repository secret `SONAR_TOKEN` (*Settings → Secrets and variables → Actions*).
4. If the organization or project key differ from `sonar-project.properties`, adjust them there.
5. *Administration → New Code* → **Number of days** (30, the default; recommended by Sonar for continuous delivery). Switch to **Previous version** once releases are versioned via `sonar.projectVersion`. Pull requests always count their own changes as new code.
6. Keep the default quality gate *Sonar way* (it checks new code only).
7. Optional: in GitHub branch protection for `main`, require the checks *SonarCloud Code Analysis*, `spec` and `security`.

Coverage locally: `cd backend && pytest --cov=. --cov-report=term` (CI runs from the repo root, see `sonarqube.yml`).

## Session Maintenance

- Expired/revoked refresh sessions are cleaned on backend startup.
- Admin users with `manage:users` can trigger cleanup manually:
   - `POST /auth/sessions/cleanup`
   - Requires valid auth cookie and `X-CSRF-Token` header.

## Container Hardening Notes

- Backend and frontend runtime containers now use non-root users by default.
- Compose enables `no-new-privileges` and drops Linux capabilities for app containers.
- Base image vulnerability counts can still appear in scanners due to upstream distro packages.
- Recommended operational practice:
   - Rebuild images regularly.
   - Pin image tags (already done) and move to digest pinning in CI.
   - Gate deployment on image scanning policy in CI/CD.
