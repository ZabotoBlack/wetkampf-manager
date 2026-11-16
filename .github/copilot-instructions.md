# Project Guidelines

## Code Style
- Preserve the existing TypeScript and Python style in touched files; keep changes minimal and focused.
- Keep frontend domain types centralized in [types.ts](types.ts) and align API mapping code with those types.
- Prefer existing service/context patterns over introducing new global state solutions.
- Keep UI text in German where existing screens already use German labels.

## Architecture
- Frontend (React + Vite) lives at repo root. [App.tsx](App.tsx) routes by URL hash ([services/router.ts](services/router.ts)):
  - Competition workflow (`/api/v2`): `views/office/` (Wettkampfbüro, staff roles), `views/judge/` (seat login + judge pad), `views/club/` (club portal), `views/shared/` (results, entry forms, corrections). API client [services/wkApi.ts](services/wkApi.ts), German labels and point formatting [services/wkText.ts](services/wkText.ts), shared UI [components/ui.tsx](components/ui.tsx).
  - Earlier club-league screens (`/api/`, `#/liga`): [LegacyApp.tsx](LegacyApp.tsx), the other files in [views/](views/), auth state in [context/AuthContext.tsx](context/AuthContext.tsx), data access in [services/dataService.ts](services/dataService.ts).
- Backend (Django 6 + Django REST framework) lives in [backend/](backend/):
  - `config/` settings and URLs; `tournament/` clubs, teams, gymnasts, scores, rankings (`/api/`); `competition/` registration, judging, results, Excel, certificates (`/api/v2/`).
  - `domain/` holds the competition rules (framework-free, `Decimal` points) and `fileio/` the Excel/PDF formats. Views call them; they never re-implement scoring.
- Routing/proxy boundaries:
  - Local dev proxy is defined in [vite.config.ts](vite.config.ts).
  - Container reverse proxy is defined in [Caddyfile](Caddyfile); Django serves the SPA and `/api`.

## Build and Test
- Frontend: `npm ci --ignore-scripts`, `npm run dev`, `npm run typecheck`, `npm run build`
- Backend install: `pip install --require-hashes -r backend/requirements-dev.txt` (lock files; edit `requirements*.in` and recompile, see the header of `requirements.in`)
- Backend run (local): `cd backend && DJANGO_DEBUG=1 python manage.py migrate && DJANGO_DEBUG=1 python manage.py runserver`
- Full stack (Docker): `docker compose up --build`
- Backend tests (run in [backend/](backend/)): `pytest`; with coverage: `pytest --cov=.`; lint: `ruff check .`
  - `tests/spec/` frozen domain specification; `competition/tests/` and `tournament/tests/` the HTTP and database layers.
  - Tests are behaviour-first and cite their source. Where app code disagrees with the domain (e.g. scoring), the domain wins and the code is fixed.
- CI: [docs/ci.md](docs/ci.md) (one `ci.yml` pipeline, SonarQube Cloud, DAST; free tier).

## Conventions
- Keep API calls relative (for proxy compatibility), e.g. `/api/auth/login`, `/api/scores/`, `/api/v2/...`.
- Keep frontend data transformations in [services/dataService.ts](services/dataService.ts) (`/api/`) and [services/wkApi.ts](services/wkApi.ts) (`/api/v2`, payloads used as sent; `Wk*` types in [types.ts](types.ts)).
- Point values stay strings in the frontend (`"13.800"`); format with `fmt()` and add with `toMilli()`/`sumMilli()` from `wkText.ts`, never with floats. The backend computes every official score.
- Screens must work on phones (≥ 360 px) and tablets: touch targets ≥ 48 px, bottom tab bar on phones (`AppShell`), dialogs as `Sheet`.
- Preserve RBAC patterns:
  - Frontend permission checks flow through [context/AuthContext.tsx](context/AuthContext.tsx) `hasPermission(...)` (`/api/`); in the office the sections per staff role are in `sectionsFor()` ([views/office/OfficeApp.tsx](views/office/OfficeApp.tsx)). The backend decides; the UI only hides what a role cannot do.
  - Backend: writes need the resource permission (`required_permission` on the viewset, `tournament/access.py`); scores are limited to the role context's apparatus, competition and club.
- Scoring behavior comes from `backend/domain/scoring.py`; apparatus per gender must match [constants.ts](constants.ts) and `tournament/scoring.py`.
- Database startup ordering matters in Docker; keep `app` dependent on healthy `db` in [docker-compose.yml](docker-compose.yml).

## Executable Specification (mandatory)
- `backend/tests/spec/` is the frozen specification of the domain rules (see [docs/competition-software-plan.md](docs/competition-software-plan.md)). Code must satisfy it.
- Never edit, delete, skip or weaken spec tests to make code pass. Change the code instead.
- Spec files are hash-locked (`backend/tests/spec/SPEC.lock`). A spec change needs an explicit approval from the project owner, then `python tools/spec_lock.py update --reason "..."` (run in `backend/`), which logs it in [docs/spec-changelog.md](docs/spec-changelog.md).
- Domain rules live in `backend/domain/` (pure Python, `Decimal` points, no floats). API/DB code calls the domain; it does not re-implement scoring.
- Do not lower `spec_phase` in `backend/pytest.ini`. Raising it starts the next roadmap phase.
- Run the tests from `backend/`: `pytest`.
