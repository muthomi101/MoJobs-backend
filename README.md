# MoJobs Backend

Django REST Framework API for MoJobs, a localized marketplace covering job listings, gig work, business advertising, and peer-to-peer commerce. The service is organized as focused Django applications, backed by PostgreSQL, and includes a Safaricom Daraja M-Pesa payment integration.

## At a glance

- **Backend:** Python 3.11, Django 5.2, Django REST Framework
- **Database:** PostgreSQL
- **Payments:** Safaricom Daraja STK Push and callbacks
- **API documentation:** Swagger UI and ReDoc
- **Local environment:** Docker Compose (recommended)
- **CI:** GitHub Actions with PostgreSQL-backed checks and tests

## Architecture

| Path | Responsibility |
| --- | --- |
| `ajirinow/` | Django project settings, root URL configuration, health endpoint, WSGI, and ASGI. |
| `accounts/` | Custom user model and account APIs. |
| `jobs/` | Job listings and job APIs. |
| `ads/` | Advertising models and APIs. |
| `marketplace/` | Marketplace and peer-to-peer commerce APIs. |
| `payments/` | Payment records and payment status/expiry behavior. |
| `mpesa/` | Daraja integration, STK Push, transaction records, and callback processing. |
| `gemini/` | Engineering playbooks for local seeding, payment idempotency, and Swagger synchronization. |
| `.github/workflows/ci.yml` | GitHub Actions validation pipeline. |
| `Dockerfile` | Python application image and Gunicorn entry point. |
| `docker-compose.yml` | Local backend and PostgreSQL services. |
| `docker-compose.prod.yml` | Production Compose override for the backend service. |
| `render.yml`, `Procfile` | Render and process-based deployment configuration. |

Django apps own their models, routes, views, migrations, and tests. API apps also contain serializers. The project URL configuration is in `ajirinow/urls.py`.

## API

| Area | Route |
| --- | --- |
| Health check | `/health/` |
| Accounts | `/api/accounts/` |
| Jobs | `/api/jobs/` |
| Ads | `/api/ads/` |
| M-Pesa | `/api/mpesa/` |
| Payments | `/api/payments/` |
| Marketplace | `/api/marketplace/` |
| Swagger UI | `/swagger/` |
| ReDoc | `/redoc/` |

The Django project package retains the earlier AjiriNow name; the product is MoJobs.

## Local development

### Requirements

- Docker Engine and the Docker Compose plugin (recommended), or Python 3.11 and PostgreSQL
- Git

### Recommended: Docker Compose

Use Docker Compose for local development. It provisions both the Django backend and PostgreSQL database, persists database data in a named volume, waits for PostgreSQL's health check before starting the backend, and monitors the backend through `/health/`.

```bash
git clone https://github.com/muthomi101/MoJobs-backend.git
cd MoJobs-backend
cp .env-example .env
```

Set the required values in `.env`, particularly `DB_NAME`, `DB_USER`, and `DB_PASSWORD`, then start the services:

```bash
docker compose up --build
```

The API is available at `http://127.0.0.1:8000/`. The database data is retained in the Compose-managed `postgres_data` volume. The development Compose file bind-mounts the source tree into the backend container.

Create an administrator account from another terminal:

```bash
docker compose exec backend python manage.py createsuperuser
```

Stop the services with `Ctrl+C` or `docker compose down`. `docker compose down -v` also removes the persistent database volume and its data.

### Run without Docker

Create a virtual environment, install dependencies, and prepare configuration:

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell
.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env-example .env
```

Configure either a database URL (`USE_DB_URL=true` and `DATABASE_URL`) or individual PostgreSQL settings (`USE_DB_URL=false`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`). Set `SECRET_KEY` and the relevant integration values. M-Pesa uses `MPESA_*` settings and `CALLBACK_URL`; Cloudinary uses `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, and `CLOUDINARY_API_SECRET`.

Run migrations and start Django:

```bash
python manage.py migrate
python manage.py runserver
```

## Tests and quality checks

Tests are included across the `accounts`, `ads`, `jobs`, `marketplace`, `mpesa`, and `payments` applications, as well as the project package. Run the full suite with:

```bash
python manage.py test --noinput
```

Run the project and migration checks with:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
```

## CI/CD

`.github/workflows/ci.yml` runs on pushes to `main` and `develop`, and on pull requests targeting `main`. It provisions PostgreSQL 16, installs the project dependencies, runs Django and migration checks, and selects tests for changed applications where possible. Project-wide changes trigger the full test suite.

**Configure the following GitHub Actions repository secrets before relying on the pipeline:**

- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`
- `SECRET_KEY`
- `CLOUDINARY_CLOUD_NAME`
- `CLOUDINARY_API_KEY`
- `CLOUDINARY_API_SECRET`

Add them under **Settings → Secrets and variables → Actions → Repository secrets**. The workflow consumes these values to configure its PostgreSQL-backed test environment and Django settings. Do not put secret values in workflow files or commit them to the repository.

## Payments and idempotency

M-Pesa payment handling is designed to tolerate client retries and duplicate callback delivery:

- STK Push accepts an `X-Idempotency-Key` header or `idempotency_key` request field; a deterministic fallback is generated if neither is supplied.
- Repeated requests with the same idempotency key return the existing payment and checkout identifiers rather than creating another STK request.
- M-Pesa transaction identifiers have database uniqueness constraints.
- Callback processing is transactional and records receipt numbers to recognize duplicate deliveries and avoid reapplying terminal payment results.
- Successful payments activate the relevant job or advertisement and update applicable expiry dates.

Implementation playbooks are in `gemini/idempotency-mpesa.md` and `gemini/idempotency-payments.md`.

## Containers and deployment

The `Dockerfile` builds the Python 3.11 application image and starts Gunicorn on port `8000`. For local work, prefer the Compose workflow above over running the image by itself: Compose also supplies PostgreSQL and coordinates service health.

The production override uses `.env.prod` and removes the development source bind mount and base service dependencies. It **does not provision a database**; configure a production database separately and provide the required environment variables before deployment. Start with both Compose files when using the override:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
```

Review deployment-specific settings before exposing the service. In particular, set `DEBUG=False`, restrict `ALLOWED_HOSTS`, use HTTPS, use a managed or otherwise durable production database, and keep production credentials in the deployment platform's secret store. The repository also includes `render.yml` and a `Procfile` for alternative deployment setups.

## Engineering playbooks

- `gemini/GEMINI.md` — project guidance
- `gemini/idempotency-mpesa.md` — M-Pesa idempotency
- `gemini/idempotency-payments.md` — payment idempotency
- `gemini/seed-local.md` — local seed data
- `gemini/sync-swagger.md` — API documentation synchronization
