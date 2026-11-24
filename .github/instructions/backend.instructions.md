---
applyTo: "backend/**/*.py"
---

# Backend Instructions

## Scope
- Django 6 + Django REST framework in [backend/](backend/): project settings and the site endpoints (`/api/health`, `/api/auth/csrf`) in `config/`, the `User` model in `tournament/` (historical name; it owns `AUTH_USER_MODEL`) and the app `competition/` (registration, judging, results, files at `/api/v2/`).
- Domain rules live in `domain/` (framework-free, `Decimal` points) and file formats in `fileio/`. Views call them; they never re-implement scoring.

## API Structure
- Class-based views on `WkView` in `competition/views.py`, request bodies in `competition/serializers.py`.
- Point values travel as strings ("13.800"), never as JSON numbers.
- Domain errors map to HTTP in `competition/errors.py` (the global REST framework exception handler).
- Keep API paths stable and compatible with frontend relative calls and the Caddy proxy.

## Auth And RBAC
- Django sessions + CSRF (`csrftoken` cookie, `X-CSRFToken` header) for every mutating request, logins included.
- Staff (Django user + `StaffProfile`), club invite links and judge seat PINs (`competition/auth.py`); the domain decides what each actor may do.
- Failed logins are rate-limited (`competition.security.login_limiter`).

## Database And Models
- Django ORM with migrations (`python manage.py makemigrations`); CI fails on missing migrations.
- Competition state is the replay of the append-only journal (`competition/runtime.py`); never edit journal rows.

## Environment And Runtime
- Settings come from the environment (`DJANGO_*`, `DATABASE_URL`, `E_TOLERANCE`, `TRUST_PROXY`); production refuses to start without `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`.
- One app process (Daphne) per installation: competition state is held in process memory.
- Do not weaken Docker startup ordering that waits for a healthy Postgres service in [docker-compose.yml](docker-compose.yml).
