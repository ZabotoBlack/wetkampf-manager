---
applyTo: "backend/**/*.py"
---

# Backend Instructions

## Scope
- Django 6 + Django REST framework in [backend/](backend/): project settings in `config/`, apps `tournament/` (clubs, teams, gymnasts, scores, rankings at `/api/`) and `competition/` (registration, judging, results, files at `/api/v2/`).
- Domain rules live in `domain/` (framework-free, `Decimal` points) and file formats in `fileio/`. Views call them; they never re-implement scoring.

## API Structure
- `tournament`: DRF viewsets and serializers in `tournament/views.py` / `serializers.py`. `competition`: class-based views on `WkView` in `competition/views.py`, request bodies in `competition/serializers.py`.
- Point values travel as strings ("13.800"); DRF `DecimalField` does this by default.
- Domain errors map to HTTP in `competition/errors.py` (the global REST framework exception handler).
- Keep API paths stable and compatible with frontend relative calls and the Caddy proxy.

## Auth And RBAC
- Django sessions + CSRF (`csrftoken` cookie, `X-CSRFToken` header) for every mutating request, logins included.
- `tournament`: reading needs a login; every write needs the resource's permission (`required_permission` on the viewset, checked by `tournament.access.HasContextPermission`). Scores are limited to the role context's apparatus, competition and club (`check_score_scope`).
- `competition`: staff (Django user + `StaffProfile`), club invite links and judge seat PINs (`competition/auth.py`); the domain decides what each actor may do.
- Failed logins are rate-limited (`competition.security.login_limiter`).

## Database And Models
- Django ORM with migrations (`python manage.py makemigrations`); CI fails on missing migrations.
- Competition state is the replay of the append-only journal (`competition/runtime.py`); never edit journal rows.

## Environment And Runtime
- Settings come from the environment (`DJANGO_*`, `DATABASE_URL`, `E_TOLERANCE`, `TRUST_PROXY`); production refuses to start without `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`.
- One app process (Daphne) per installation: competition state is held in process memory.
- Do not weaken Docker startup ordering that waits for a healthy Postgres service in [docker-compose.yml](docker-compose.yml).
