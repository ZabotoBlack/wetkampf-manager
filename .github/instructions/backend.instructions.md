---
applyTo: "backend/**/*.py"
---

# Backend Instructions

## Scope
- Use these rules for FastAPI endpoints, auth, database models, and scoring logic in [backend/](backend/).

## API Structure
- Keep route and schema patterns consistent with [backend/main.py](backend/main.py).
- Prefer explicit Pydantic request and response models for endpoint contracts.
- Keep API paths stable and compatible with frontend relative calls and proxy routes.

## Auth And RBAC
- Preserve JWT and permission flow implemented in [backend/auth.py](backend/auth.py).
- Protect new management routes using `RequirePermission(...)` dependencies.
- Keep permission context behavior compatible with frontend `hasPermission(...)` checks.

## Database And Models
- Follow existing async SQLAlchemy session patterns in [backend/main.py](backend/main.py).
- Keep relationship and enum behavior aligned with [backend/models.py](backend/models.py).
- Avoid introducing sync DB access or separate ORM patterns.

## Scoring And Domain Rules
- Keep scoring behavior consistent with [backend/scoring.py](backend/scoring.py).
- Preserve apparatus and gender validation rules when adding or changing scoring endpoints.
- When changing score fields or formulas, ensure frontend mapping remains compatible.

## Environment And Runtime
- Prefer `DATABASE_URL` when available and keep fallback behavior development-safe.
- Do not weaken Docker startup ordering that waits for a healthy Postgres service in [docker-compose.yml](docker-compose.yml).
- Keep proxy expectations intact for rankings and API paths used by Caddy and Vite.
