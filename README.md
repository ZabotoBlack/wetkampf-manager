# Turnwettkampf-Manager

A competition manager for German amateur gymnastics (DTB standards: P-Stufen & LK):
club registration, judging on phones and tablets, live results, certificates.

## Stack

- **Frontend**: React 19 + TypeScript + Vite + Tailwind CSS 3 (compiled at build time)
- **Backend**: Django 6 + DRF + Channels (WebSocket live rankings)
- **Competition rules**: `backend/domain/` — framework-free, exact points, specified by the frozen tests in `backend/tests/spec/`
- **DB**: PostgreSQL 18
- **Proxy / TLS**: Caddy 2

Frontend and backend ship together in a single image; Caddy reverse-proxies everything to it.

## Run with Docker Compose

```bash
cp .env.example .env
# edit .env — at minimum set DJANGO_SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build
```

Then create the first organiser account and open http://localhost → **Wettkampfbüro**:

```bash
docker compose exec app python manage.py wk_staff leitung organiser
```

## Screens

The start page asks "Wer bist du?" and leads to three areas. All screens are in German and work on phones (bottom tab bar), tablets and PCs.

| Area | Who | How they log in | What they do |
|---|---|---|---|
| **Wettkampfbüro** `#/buero` | Wettkampfleitung, Kampfrichtereinsatzleitung, Schiedsgericht, Rechenbüro | username + password (`wk_staff`) | Create the competition from a template, open registration, invite clubs (link + QR code), check entries and judge quotas, start numbers, set up Durchgänge (Riegen, Olympic rotation, one Kampfgericht per apparatus), print seat PINs with QR codes, live status board, paper entry (Rechenbüro), corrections with audit log, results, printable lists (start lists, paper judge sheets, result lists, award ceremony with medal count, participants by club — print or save as PDF), certificates, Excel, export |
| **Kampfrichter** `#/kampfrichter` | every judge seat (D1, D2, E1–E4) | scan the QR code on the seat card, or type the 6-digit PIN | E judges: one big number pad for the deduction. D1: P level / vault / D, W.d.E. and neutral deduction buttons, live E marks with tolerance warning, *Freigeben*, start signal and Boden music, defer / not started, corrections. Updates arrive live; marks are re-sent automatically after a Wi-Fi drop |
| **Verein** `#/verein` | each club's Meldeverantwortliche | the invite link from the organiser (no password) | Register gymnasts (class suggested from the birth year, levels per apparatus), Boden music, judges, Excel import, live results |

Seat PINs and invite tokens travel after the `#` of the link, so they never reach the server logs; the app removes them from the address bar after login.

Screens update live: each open screen holds one WebSocket per competition (`/ws/v2/competitions/<id>/events`) that announces every change; the screen then fetches the new events over HTTP. If the socket is blocked or drops, screens fall back to polling and catch up on reconnect.

### Earlier club-league screens (`#/liga`)

The original screens for clubs, teams and rankings (`/api/`) are still available from the start page. Seed their demo data (creates the three demo users):

```bash
docker compose exec app python manage.py seed_demo
```

Open http://localhost/#/liga — log in with one of:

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

### HTTPS in the hall

Judges' phones need HTTPS (screen stays on, no certificate warnings). Use a real domain, e.g. `wk.example.de`, and point its DNS A record at the laptop's address in the hall network; set `SITE_ADDRESS`, `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` to that domain. Caddy gets the certificate from Let's Encrypt; with the default HTTP challenge the laptop must be reachable from the internet on port 80 while the certificate is issued or renewed. If it is not (laptop behind the hall router), use the DNS challenge: build Caddy with your DNS provider's module (`xcaddy build --with github.com/caddy-dns/<provider>`) and add `tls { dns <provider> {env.DNS_API_TOKEN} }` to the site block. WebSockets need nothing extra: Caddy proxies them, and the app only accepts handshakes whose `Origin` is in `DJANGO_ALLOWED_HOSTS`.

With `DJANGO_DEBUG=0` the site is HTTPS-only: secure cookies, redirect to HTTPS (`DJANGO_SSL_REDIRECT`, default on) and HSTS (`DJANGO_HSTS_SECONDS`, default 3600). Behind Caddy, `TRUST_PROXY=true` (set in `docker-compose.yml`) makes login rate limits use the real client address.

## Competition workflow (`/api/v2`)

Registration, judging and results on the domain rules (P-Stufen, Kür modifiziert, E-Note averaging, rankings, titles):

- **Staff:** `docker compose exec app python manage.py wk_staff <username> organiser` (roles: `organiser`, `head_judge`, `appeals`, `secretary`); a Django superuser acts as organiser. Login: `POST /api/v2/auth/staff`.
- **Clubs:** the organiser creates an invite link per club (`POST /api/v2/competitions/<id>/club-invites`); clubs register gymnasts, judges, Boden music, or upload an Excel list (`entries-import`, template `entry-template.xlsx`).
- **Judges:** per apparatus panel the organiser issues 6-digit seat PINs; judges log in with `POST /api/v2/auth/seat` and enter E marks, D1 confirms.
- **Results and printing:** class results, titles, live events, results Excel, certificates (PDF onto pre-printed forms, with a calibration page).

Competition state is an append-only journal (`wk_journal`), replayed on start-up; it is also the audit trail and the export (`GET /api/v2/competitions/<id>/export`). Run a single app process (the container does). `E_TOLERANCE` (default `0.5`) flags E marks that differ by more than that.

## Local frontend dev (without Docker)

```bash
npm install
npm run dev       # http://localhost:3000 — proxies /api, /admin, /ws to :8000
```

Run the backend separately (`cd backend && DJANGO_DEBUG=1 python manage.py migrate && DJANGO_DEBUG=1 python manage.py runserver`) for hot-reload on both sides; with `DJANGO_DEBUG=1` Django trusts the dev server's origin (port 3000) for CSRF. To try the judge screens on a phone in the same Wi-Fi, start Vite with `--host` and open the PC's address.

## Repo layout

```
.
├── App.tsx            # routes: start page, #/buero, #/kampfrichter, #/verein, #/liga
├── views/             # office/, judge/, club/, shared/ (+ the earlier club-league views)
├── components/        # ui.tsx (buttons, fields, sheets …), AppShell, NumberPad, QrCode, Toast
├── services/          # wkApi.ts (/api/v2 client), wkText.ts (German labels, points), router.ts
├── backend/
│   ├── config/        # Django project (settings, urls, asgi)
│   ├── tournament/    # Clubs, teams, gymnasts, scores, rankings (/api/)
│   ├── competition/   # Registration, judging, results, files (/api/v2/), journal
│   ├── domain/        # Competition rules (framework-free)
│   ├── fileio/        # Excel import/export, certificate PDF
│   └── tests/spec/    # Frozen executable specification (hash-locked)
├── docs/              # Plan, spec changelog, CI design
├── Dockerfile         # Multi-stage: node build → python runtime
├── Caddyfile          # Reverse proxy + TLS
├── docker-compose.yml # caddy + app + db
└── .env.example
```

## Tests, code quality and security scanning

Backend tests: `cd backend && pip install --require-hashes -r requirements-dev.txt && pytest` (coverage: `pytest --cov=.`).

Python dependencies are locked: edit `backend/requirements.in` / `requirements-dev.in` and regenerate the lock files `requirements.txt` / `requirements-dev.txt` (exact versions + hashes) with pip-tools on Python 3.13 — the command is in the header of `requirements.in`. CI and the Docker image install them with `--require-hashes --only-binary :all:`. Dependabot updates both files.

Pipeline: one workflow `ci.yml` for pull requests and `main` (backend lint/checks/tests with coverage, SonarQube Cloud, frontend type check + build, pip-audit/npm audit, gitleaks, image build + Trivy) plus `dast.yml` (OWASP ZAP against the compose stack) and Dependabot. Design, free-tier budget and limits: [docs/ci.md](docs/ci.md).

SonarQube Cloud setup (once): import the repo at sonarcloud.io, switch *Administration → Analysis Method → Automatic Analysis* **off**, set *Administration → New Code* to **Number of days** (30), and add a project analysis token as repository secret `SONAR_TOKEN`. Keep the default quality gate *Sonar way* (new code only).

## Backups

Everything stays on the laptop that runs the stack: Postgres WAL is archived to `./backups/wal/` (host-mounted), the competition journal is append-only, and *Drucken → Wettkampf exportieren* saves a complete JSON export. For point-in-time dumps:

```bash
docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  | gzip > backups/dump-$(date +%Y%m%d-%H%M%S).sql.gz
```

Wire that into host cron for scheduled snapshots.
