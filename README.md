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

## Backups

Postgres WAL is archived to `./backups/wal/` (host-mounted). For point-in-time dumps:

```bash
docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  | gzip > backups/dump-$(date +%Y%m%d-%H%M%S).sql.gz
```

Wire that into host cron for scheduled snapshots.
