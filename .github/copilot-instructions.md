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
- Backend tests (run in [backend/](backend/)): `pytest`; with coverage: `pytest --cov=.`
  - `tests/spec/` frozen domain specification, `tests/api/` competition API v2, `tests/legacy/` the legacy app in `main.py`.
  - Legacy tests follow the same rules as the rest: behaviour-first, each cites its source, HTTP only; where legacy code disagrees with the domain (e.g. scoring), the domain wins and the code is fixed.
- No frontend tests or lint scripts are configured yet.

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

## Executable Specification (mandatory)
- `backend/tests/spec/` is the frozen specification of the domain rules (see [docs/competition-software-plan.md](docs/competition-software-plan.md)). Code must satisfy it.
- Never edit, delete, skip or weaken spec tests to make code pass. Change the code instead.
- Spec files are hash-locked (`backend/tests/spec/SPEC.lock`). A spec change needs an explicit approval from the project owner, then `python tools/spec_lock.py update --reason "..."` (run in `backend/`), which logs it in [docs/spec-changelog.md](docs/spec-changelog.md).
- Domain rules live in `backend/domain/` (pure Python, `Decimal` points, no floats). API/DB code calls the domain; it does not re-implement scoring.
- Do not lower `spec_phase` in `backend/pytest.ini`. Raising it starts the next roadmap phase.
- Run the tests from `backend/`: `pytest`.
