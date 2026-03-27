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

Example (PowerShell):
```powershell
$env:SECRET_KEY = "replace-with-strong-random-secret-at-least-32-chars"
$env:DB_PASSWORD = "replace-with-strong-db-password"
$env:ENV = "production"
$env:DEBUG = "false"
$env:ENABLE_DEMO_AUTH = "false"
$env:COOKIE_SECURE = "true"
$env:CORS_ORIGINS = "https://your-domain.example"
docker-compose up --build
```

## Security Notes

- Authentication now uses HttpOnly cookies for access/refresh tokens.
- CSRF protection is enforced for authenticated state-changing endpoints.
- Demo PIN auth is disabled by default and blocked in production.
- Frontend no longer stores JWTs in localStorage.
- Refresh token sessions are persisted server-side and rotated on refresh.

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
