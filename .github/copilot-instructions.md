# Project Guidelines

## Code Style
- Preserve the existing TypeScript and Python style in touched files; keep changes minimal and focused.
- Keep frontend domain types centralized in [types.ts](types.ts) and align API mapping code with those types.
- Prefer existing service/context patterns over introducing new global state solutions.
- Keep UI text in German where existing screens already use German labels.

## Architecture
- Frontend (React + Vite) lives at repo root:
  - Views in [views/](views/), reusable UI in [components/](components/), auth/session state in [context/AuthContext.tsx](context/AuthContext.tsx), API/data access in [services/](services/).
- Backend (FastAPI + SQLAlchemy async) lives in [backend/](backend/):
  - API and schemas in [backend/main.py](backend/main.py), auth and permission checks in [backend/auth.py](backend/auth.py), ORM models in [backend/models.py](backend/models.py), scoring business logic in [backend/scoring.py](backend/scoring.py).
- Routing/proxy boundaries:
  - Local dev proxy is defined in [vite.config.ts](vite.config.ts).
  - Container reverse proxy is defined in [Caddyfile](Caddyfile).

## Build and Test
- Frontend install: `npm install`
- Frontend dev server: `npm run dev`
- Frontend build: `npm run build`
- Frontend preview build: `npm run preview`
- Backend install: `pip install -r backend/requirements.txt`
- Backend run (local): `uvicorn main:app --host 0.0.0.0 --port 8000` (run from [backend/](backend/))
- Full stack (Docker): `docker-compose up --build`
- There are currently no configured automated test or lint scripts in this repository.

## Conventions
- Keep API calls relative (for proxy compatibility), e.g. `/auth`, `/scores`, `/rankings`.
- Keep frontend data transformations in [services/dataService.ts](services/dataService.ts) when mapping backend payloads to frontend types.
- Preserve RBAC patterns:
  - Frontend permission checks flow through [context/AuthContext.tsx](context/AuthContext.tsx) `hasPermission(...)`.
  - Backend route protection uses `RequirePermission(...)` in [backend/main.py](backend/main.py).
- Scoring behavior should remain consistent with backend rules in [backend/scoring.py](backend/scoring.py) and shared apparatus constants in [constants.ts](constants.ts).
- Be careful when changing proxy rules for rankings endpoints:
  - [Caddyfile](Caddyfile) should continue treating API and SPA routing correctly for `/rankings` and `/rankings/*`.
- Database startup ordering matters in Docker; keep `backend` dependent on healthy `db` in [docker-compose.yml](docker-compose.yml).
