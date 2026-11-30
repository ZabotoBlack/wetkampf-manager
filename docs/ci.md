# CI/CD pipeline

All checks run on GitHub Actions and SonarQube Cloud, inside their free plans for a
private repository.

## Workflows

| Workflow | Runs on | What it does |
|---|---|---|
| `.github/workflows/ci.yml` | every pull request, push to `main`, weekly (Mon), manual | the pipeline below |
| `.github/workflows/dast.yml` | push to `main`, weekly (Mon), manual | OWASP ZAP against the running compose stack |
| `.github/dependabot.yml` | weekly (pip, npm), monthly (Docker, compose, Actions), on advisories | dependency update PRs |

### `ci.yml`

```
backend ──► sonarqube     frontend     dependencies     secrets     image
   └───────────┴──────────────┴─────────────┴───────────────┴─────────┴──► ci-ok
```

| Job | Steps | Fails when |
|---|---|---|
| **backend** | install from lock files (hashes, wheels only) · `ruff check` · `makemigrations --check` · `check --deploy` with production settings · `pytest` with line + branch coverage | lint error, missing migration, insecure production setting, failing test |
| **sonarqube** | SonarQube Cloud scan with the coverage from *backend* | quality gate fails (*Sonar way*, new code only) |
| **frontend** | `npm ci --ignore-scripts` · `tsc --noEmit` · `vite build` | type error, build error |
| **dependencies** | `pip-audit` (both lock files) · `npm audit --omit=dev` | known vulnerability (npm: high or critical) |
| **secrets** | gitleaks over the whole git history | committed secret |
| **image** | build the production image (layer cache; the Debian `apt-get upgrade` layer is rebuilt once a day via the `APT_REFRESH` build arg) · Trivy on Dockerfile/compose/lock files and on the image | HIGH/CRITICAL finding with a fix available |
| **ci-ok** | sums up all jobs | any job failed (skipped is fine) |

The weekly run catches new advisories for unchanged code; SonarQube is skipped there.
*sonarqube* logs in to SonarQube Cloud with GitHub OIDC (`sonarqube-auth-action`): the
job's OIDC token is exchanged for a short-lived, project-scoped token, so there is no
stored `SONAR_TOKEN` secret that can expire. Pull requests from forks and from Dependabot
get no OIDC token, so *sonarqube* is skipped for them.

### `dast.yml`

Starts Caddy + Django + Postgres with `docker compose` and production settings
(`DJANGO_DEBUG=0`, HTTPS via Caddy's internal CA for `wettkampf.localhost` — Java/ZAP
sends no TLS server name for a bare `localhost`), then runs

- ZAP **baseline** (passive) against the web app, and
- ZAP **API scan** (active) against `/api`, driven by an OpenAPI description generated
  from the Django REST framework views.

Reports (HTML/JSON) are attached to the run as `zap-reports` for 14 days. The scan is
unauthenticated for now and reports findings without failing the run (`-I`). A newer
push cancels a running scan. It can also be started on any branch: *Actions → dast →
Run workflow*.

Accepted finding: `csrftoken` without HttpOnly — the frontend reads it to send the CSRF
header (Django's design).

## Supply chain rules

- Third-party actions are pinned to a full commit SHA (version in a comment); Dependabot
  updates the pins. New versions are adopted only when they are at least two weeks old
  (Dependabot `cooldown: 14` days).
- Runtime upgrades (Python and Node minor/major images, Postgres major) are deliberate:
  Dependabot ignores them; CI versions and lock files change in the same PR.
- Tool images (gitleaks, Trivy, ZAP) are pinned to a version.
- Python: `backend/requirements*.in` are compiled to lock files with hashes by
  pip-tools on Python 3.13 (command in the header of `requirements.in`). Every install
  uses `--require-hashes --only-binary :all:`: exact versions, no setup scripts.
- npm: `npm ci --ignore-scripts` from `package-lock.json`, in CI and in the image.
- The runtime image has no pip and gets Debian security updates at build time.

## Free-tier budget

| Resource | Free plan (private repo) | How the pipeline stays inside it |
|---|---|---|
| GitHub Actions minutes | 2,000 / month (Linux) | parallel jobs, pip/npm/Docker-layer/Trivy caches, outdated runs cancelled (`concurrency`), docs-only changes skipped (`paths-ignore`), DAST only on `main` + weekly, Dependabot PRs grouped and capped |
| Artifact + Packages storage | 500 MB | coverage artifact kept 1 day, ZAP reports 14 days; no images pushed to a registry |
| Actions cache | 10 GB / repository | Docker layers (`type=gha`), pip, npm, Trivy DB; GitHub evicts old entries itself |
| SonarQube Cloud | private projects up to 50k lines of code | tests, migrations, generated files and dependencies are excluded from analysis |

Rough usage: a pull request push costs about 6–8 runner minutes (jobs run in parallel,
billed per job), a DAST run about 10–15. With ~40 pushes, ~8 merges to `main` and the
weekly runs a month this is roughly 500–700 minutes. Check *Settings → Billing → Usage*
now and then.

## Limits of the free plan

- **No required checks:** branch protection and rulesets are not available for private
  repositories on GitHub Free, so a failing `ci-ok` cannot block a merge technically.
  Merge only when `ci-ok` and *SonarCloud Code Analysis* are green.
- **No CodeQL / GitHub secret scanning** for private repositories (GitHub Advanced
  Security); SonarQube (SAST) and gitleaks cover these.
- **No deployment:** there is no hosting target yet, so the pipeline ends at a scanned
  image. A release workflow (tag → image to GHCR) would count against the 500 MB
  Packages storage.
