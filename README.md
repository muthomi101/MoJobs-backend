# MoJobs Backend

Django REST Framework API for MoJobs, a localized marketplace covering job listings, gig work, business advertising, and peer-to-peer commerce, with Safaricom Daraja M-Pesa payment integration.

The service is organized as focused Django applications (`accounts`, `jobs`, `ads`, `marketplace`, `mpesa`, `payments`) backed by PostgreSQL. The Django project package retains the earlier AjiriNow name; the product is MoJobs.

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/)
[![Django 5.2](https://img.shields.io/badge/django-5.2-green.svg)](https://www.djangoproject.com/)
[![PostgreSQL](https://img.shields.io/badge/db-postgreSQL-blue.svg)](https://www.postgresql.org/)
[![CI: GitHub Actions](https://img.shields.io/badge/CI-GitHub%20Actions-lightgrey.svg)](.github/workflows/ci.yml)
[![Live: mojobs.vercel.app](https://img.shields.io/badge/live-mojobs.vercel.app-purple)](https://mojobs.vercel.app/)

## Origin story / problem solved

MoJobs is a Kenya-focused marketplace that connects job seekers, gig workers, advertisers, and buyers/sellers in one localized platform. The backend exposes the APIs that power the marketplace frontend: user accounts, job listings, advertisements, peer-to-peer commerce listings, payment records, and M-Pesa STK Push checkout with idempotent callback handling so retries and duplicate Daraja callbacks never double-charge or duplicate transactions.

## At a glance

| Area | Detail |
|---|---|
| **Backend** | Python 3.11, Django 5.2.4, Django REST Framework |
| **Database** | PostgreSQL (local via Compose; `DATABASE_URL` for production) |
| **Payments** | Safaricom Daraja STK Push + callbacks, idempotency keys |
| **API docs** | Swagger UI `/swagger/` and ReDoc `/redoc/` (drf-yasg) |
| **Static/media** | Whitenoise (static), Cloudinary Storage (media) |
| **Local environment** | Docker Compose (recommended) |
| **CI** | GitHub Actions with PostgreSQL-backed checks and tests |
| **Live URL** | https://mojobs.vercel.app/ |

## Architecture

| Path | Responsibility |
|---|---|
| `ajirinow/` | Django project settings, root URL config, health endpoint, WSGI/ASGI |
| `accounts/` | Custom user model and account APIs |
| `jobs/` | Job listings and job APIs |
| `ads/` | Advertising models and APIs |
| `marketplace/` | Marketplace and peer-to-peer commerce APIs |
| `payments/` | Payment records and payment status/expiry behavior |
| `mpesa/` | Daraja integration, STK Push, transaction records, callback processing |
| `gemini/` | Engineering playbooks (local seeding, payment idempotency, Swagger sync) |
| `.github/workflows/ci.yml` | GitHub Actions validation pipeline |
| `Dockerfile` | Python application image and Gunicorn entry point |
| `docker-compose.yml` | Local backend + PostgreSQL services |
| `docker-compose.prod.yml` | Production Compose override for the backend service |

Django apps own their models, routes, views, migrations, and tests. API apps also contain serializers. The project URL configuration is in `ajirinow/urls.py`.

## API

| Area | Route |
|---|---|
| Health check (with DB ping) | `/health/` |
| Accounts | `/api/accounts/` |
| Jobs | `/api/jobs/` |
| Ads | `/api/ads/` |
| M-Pesa | `/api/mpesa/` |
| Payments | `/api/payments/` |
| Marketplace | `/api/marketplace/` |
| Swagger UI | `/swagger/` |
| ReDoc | `/redoc/` |

## Senior engineering decisions (the *why*)

| Decision | Rationale |
|---|---|
| **Deny-by-default CORS** (`CORS_ALLOW_ALL_ORIGINS = False`) | Only explicitly allowlisted origins (production site, local dev, Capacitor) can reach the API; reduces cross-origin attack surface. |
| **Health endpoint with DB ping** (`/health/`) | Load balancers and orchestrators need a real dependency check, not just "process is up." Runs `SELECT 1` against PostgreSQL with bounded retries and returns `503` when the database is unavailable. |
| **Bounded DB retries in health check** | Avoids hanging health probes and leaking internal error details in production (`db_error` omitted in prod mode). |
| **M-Pesa idempotency keys** | Daraja callbacks can be delivered more than once and clients retry. Deterministic idempotency keys plus DB uniqueness constraints make STK Push and callback processing safely retryable. |
| **Transactional callback processing** | Terminal payment results are applied exactly once; duplicate deliveries are recognized and ignored. |
| **Secrets from environment, `.env` gitignored** | `SECRET_KEY`, Daraja keys, Cloudinary keys, and DB credentials are never committed. CI writes `.env` from GitHub Actions secrets at runtime. |
| **`dj-database-url` + `USE_DB_URL` toggle** | Same codebase runs against individual PG settings locally and a managed `DATABASE_URL` in production without forked settings files. |
| **Whitenoise + Cloudinary** | Whitenoise serves compressed static files in production; Cloudinary offloads user media so the app container stays stateless. |
| **TokenAuthentication as default DRF auth** | Stateless API auth suited to a mobile/web frontend; sessions are not relied on. |

## Fail-fast config validation

Configuration is read from environment variables via `os.environ.get` / `python-decouple` and loaded from `.env` by `django-dotenv`.

**Status: planned, not yet enforced.** Current settings do not fail fast on missing required config:
- `SECRET_KEY` may be `None` (no startup assertion).
- `DEBUG` defaults to `True`; `ALLOWED_HOSTS = ['*']` is unsafe for production.

Planned: add an `apps.py` `ready()` / startup check that raises `ImproperlyConfigured` when `SECRET_KEY`, `DATABASE_URL`/`DB_*`, and payment/Cloudinary secrets are missing in non-debug mode, and require explicit `ALLOWED_HOSTS` in production.

## Secrets handling (never hardcoded)

- `.env` is gitignored; `.env-example` contains only placeholder values.
- Secrets (`SECRET_KEY`, `DB_*`, `MPESA_*`, `CLOUDINARY_*`, `GEMINI_API_KEY`) are read from the environment at runtime.
- CI consumes GitHub Actions repository secrets and injects them into the job environment — never written into workflow files or committed.

Required GitHub Actions secrets (Settings → Secrets and variables → Actions):
`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `SECRET_KEY`, `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`

## Containers and deployment

**Local (recommended):** Docker Compose provisions the Django backend and PostgreSQL, persists data in a named volume, waits for PostgreSQL's health check before starting the backend, and monitors the backend through `/health/`.

```bash
git clone https://github.com/muthomi101/MoJobs-backend.git
cd MoJobs-backend
cp .env-example .env
# set required values in .env
docker compose up --build
```

The API is available at `http://127.0.0.1:8000/`. Create an admin with `docker compose exec backend python manage.py createsuperuser`.

**Dockerfile:** single-stage Python 3.11-slim image running Gunicorn on port 8000. It installs OS deps (`build-essential`, `libpq-dev`) and Python deps from `requirements.txt`, then copies the app.

**Status: planned** — multi-stage build, non-root user, and a `.dockerignore` are not yet in place (Python has no stripped binary equivalent).

**Production override:** `docker-compose.prod.yml` uses `.env.prod`, removes the dev source bind mount, and does not provision a database. Configure a production database separately, set `DEBUG=False`, restrict `ALLOWED_HOSTS`, use HTTPS, and keep credentials in the platform secret store.

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
```

`render.yml` and `Procfile` are kept for alternative deployment setups.

**Deployed at:** https://mojobs.vercel.app/ (build)

## Graceful shutdown

Django/Gunicorn handle `SIGTERM` by finishing in-flight requests before exiting. The health endpoint's bounded DB retries keep load-balancer probes from timing out during brief restarts. Documented shutdown hooking (e.g., `SIGTERM` → drain → exit) is planned but not yet implemented in code.

## Tests and quality checks

Tests are included across the `accounts`, `ads`, `jobs`, `marketplace`, `mpesa`, `payments`, and `ajirinow` applications. Run the full suite:

```bash
python manage.py test --noinput
```

Run project and migration checks:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
```

**TDD / coverage:** Tests exist and are run in CI, but test coverage is not currently measured (no coverage tool configured). Marked `[ ]` in the readiness checklist below.

## CI/CD

`.github/workflows/ci.yml` runs on pushes to `main` and on pull requests targeting `main`. It provisions PostgreSQL 16, installs dependencies, runs Django/migration checks, and runs targeted tests for changed applications (full suite on project-wide changes).

**Configure the following GitHub Actions repository secrets before relying on the pipeline:**
`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `SECRET_KEY`, `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`

Add them under **Settings → Secrets and variables → Actions → Repository secrets**. Do not put secret values in workflow files or commit them to the repository.

**Planned CI jobs not yet present:** lint (`black --check`), OpenAPI/docs-drift validation, Docker image build, Compose integration test, and Trivy advisory-mode security scan. These are listed `[ ]` below and will be added via Dependabot + workflow expansion.

## Payments and idempotency

M-Pesa payment handling tolerates client retries and duplicate callback delivery:

- STK Push accepts an `X-Idempotency-Key` header or `idempotency_key` field; a deterministic fallback is generated if neither is supplied.
- Repeated requests with the same idempotency key return the existing payment/checkout identifiers rather than creating another STK request.
- M-Pesa transaction identifiers have database uniqueness constraints.
- Callback processing is transactional and records receipt numbers to recognize duplicate deliveries and avoid reapplying terminal results.
- Successful payments activate the relevant job or advertisement and update expiry dates.

Implementation playbooks are in `gemini/idempotency-mpesa.md` and `gemini/idempotency-payments.md`.

## Production readiness checklist

| # | Item | Status |
|---|---|---|
| 1 | Accurate tech-stack badges (language, framework, DB, CI, license) | [ ] (no LICENSE file yet) |
| 2 | Origin story / real-world problem documented | [x] |
| 3 | Senior engineering decisions with rationale | [x] |
| 4 | Fail-fast config validation documented | [ ] (planned) |
| 5 | CORS deny-by-default documented | [x] |
| 6 | Secrets never hardcoded; CI writes `.env` from secrets at runtime | [x] |
| 7 | Multi-stage Dockerfile, non-root user | [ ] (planned) |
| 8 | Stripped binary | [ ] (N/A — Python) |
| 9 | Graceful shutdown | [ ] (planned) |
| 10 | Health endpoint with DB ping | [x] |
| 11 | OpenAPI/docs drift protection in CI | [ ] (planned) |
| 12 | Trivy advisory-mode scanning | [ ] (planned) |
| 13 | Dependabot / automated dependency updates | [ ] (planned) |
| 14 | Tests exist and run in CI | [x] |
| 15 | Test coverage measured | [ ] (planned) |
| 16 | Live deployed URL | [x] https://mojobs.vercel.app/ |

## Trade-offs & known limitations

| Area | Honest assessment |
|---|---|
| **License** | No `LICENSE` file present; no license badge can be claimed. Add one if the project is to be shared publicly. |
| **Dockerfile hardening** | Single-stage build, runs as root, empty `.dockerignore`. Multi-stage + non-root user are planned. |
| **Config validation** | `SECRET_KEY` can be `None`; `DEBUG` defaults `True`; `ALLOWED_HOSTS = ['*']`. Fail-fast startup validation is planned. |
| **Graceful shutdown** | Not yet implemented in code (Gunicorn default `SIGTERM` behavior only). |
| **Test coverage** | Tests exist but coverage is not measured; no coverage tool configured. |
| **OpenAPI drift** | drf-yasg generates Swagger/ReDoc live; no CI job diffs the schema against a committed spec. |
| **Security scanning** | No Trivy/dependency vulnerability scanning in CI yet. |
| **Dependabot** | Not yet configured; dependency updates are manual. |
| **Observability** | No structured logging, metrics, or tracing integration documented. |
| **Live URL** | Deployed at https://mojobs.vercel.app/ (build); production DB/credentials should be verified against the deployment platform's secret store. |

## Engineering playbooks

- `gemini/GEMINI.md` — project guidance
- `gemini/idempotency-mpesa.md` — M-Pesa idempotency
- `gemini/idempotency-payments.md` — payment idempotency
- `gemini/seed-local.md` — local seed data
- `gemini/sync-swagger.md` — API documentation synchronization
