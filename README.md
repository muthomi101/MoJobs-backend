# MoJobs Backend

MoJobs is a Django REST Framework backend for a localized digital marketplace covering gig work, job dispatch, business advertising, and peer-to-peer commerce. The codebase is divided into a Django project package and feature-focused applications.

## Repository structure

| Path | Responsibility |
| --- | --- |
| `ajirinow/` | Django project configuration, root URL routing, health check, and WSGI/ASGI entry points. |
| `accounts/` | User and account APIs, custom user model, serializers, and tests. |
| `jobs/` | Job API, job domain logic, serializers, and tests. |
| `ads/` | Advertising API, domain logic, serializers, and tests. |
| `marketplace/` | Marketplace API, domain logic, serializers, and tests. |
| `payments/` | Payment records and APIs, serializers, and tests. |
| `mpesa/` | Safaricom Daraja integration, STK Push, callback handling, transaction tracking, and tests. |
| `gemini/` | Project guidance and playbooks for local seeding, payment/M-Pesa idempotency, and Swagger synchronization. |
| `.github/workflows/ci.yml` | GitHub Actions continuous integration workflow. |
| `manage.py` | Django management commands. |
| `requirements.txt` | Python dependencies. |
| `Dockerfile` | Container image and Gunicorn startup configuration. |
| `docker-compose.yml` | Local backend and PostgreSQL services, persistent database volume, startup dependency, and health checks. |
| `docker-compose.prod.yml` | Production Compose override, using `.env.prod` and removing local-development mounts and dependencies. |
| `render.yml`, `Procfile` | Render and Procfile-based deployment configuration. |
| `.env-example` | Example environment variables for local setup. |

Each application contains its own models, routes, views, migrations, and tests; apps with API representations also have serializers. Top-level routes are registered in `ajirinow/urls.py`.

## Technology

- Python 3.11 and Django 5.2
- Django REST Framework and token authentication
- PostgreSQL with `psycopg2-binary` and `dj-database-url`
- `drf-yasg` for Swagger UI and ReDoc
- Cloudinary media storage and WhiteNoise static files
- Safaricom Daraja M-Pesa integration
- Gunicorn, Docker, Docker Compose, GitHub Actions, and Render deployment support

## API routes and documentation

| API area | Prefix |
| --- | --- |
| Health check | `/health/` |
| Accounts | `/api/accounts/` |
| Jobs | `/api/jobs/` |
| Ads | `/api/ads/` |
| M-Pesa | `/api/mpesa/` |
| Payments | `/api/payments/` |
| Marketplace | `/api/marketplace/` |

With the application running, API documentation is available at:

- Swagger UI: `/swagger/`
- ReDoc: `/redoc/`

Some internal project and schema strings retain the earlier AjiriNow identity; the product is now named MoJobs.

## Payment and M-Pesa idempotency

The payment flow includes safeguards against duplicate STK Push requests and repeated callbacks:

- STK Push accepts an `X-Idempotency-Key` header or an `idempotency_key` request field. If neither is supplied, the server derives a key from the user, purpose, phone number, and amount.
- Retrying an STK Push request with the same key returns the existing checkout/payment identifiers rather than initiating another request.
- M-Pesa transaction identifiers are stored and protected by database uniqueness constraints.
- Callback processing uses a database transaction and avoids applying completed or failed payment results more than once. Receipt numbers are recorded to identify duplicate callback deliveries.
- Successful payments activate the relevant job or advertisement; payment model behavior also updates subscription or posting expiry dates.

See `gemini/idempotency-mpesa.md` and `gemini/idempotency-payments.md` for the related playbooks.

## Local development

### Prerequisites

- Python 3.11
- PostgreSQL, or Docker and Docker Compose
- Git

### Python setup

```bash
git clone https://github.com/muthomi101/MoJobs-backend.git
cd MoJobs-backend

python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell
.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env-example .env
```

Configure `.env` for your environment. Use `USE_DB_URL=false` with the `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` fields for separate PostgreSQL settings, or `USE_DB_URL=true` with `DATABASE_URL`. Configure the relevant M-Pesa (`MPESA_*`, `CALLBACK_URL`) and Cloudinary (`CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`) values when using those integrations. Set a secure `SECRET_KEY` and appropriate `DEBUG` value. Never commit real credentials.

Apply migrations and start the development server:

```bash
python manage.py migrate
python manage.py runserver
```

The API is available at `http://127.0.0.1:8000/`. Create an administrator with:

```bash
python manage.py createsuperuser
```

### Run with Docker Compose

The default Compose file starts PostgreSQL and the backend, persists database data in a named volume, waits for the database health check, and checks the backend health endpoint:

```bash
cp .env-example .env
# Set DB_NAME, DB_USER, DB_PASSWORD and other required values in .env
docker compose up --build
```

The development Compose configuration bind-mounts the project into the backend container. This is intended for local development.

### Production Compose configuration

`docker-compose.prod.yml` is an override for the base Compose configuration. It switches the backend to `.env.prod` and removes the local source bind mount and base service dependencies. Provide production environment values and a reachable production database before starting it:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
```

The production override does not start a database service; configure the production database separately. Review the Compose configuration, secrets, database connectivity, allowed hosts, and Django security settings for your deployment environment before exposing the service.

## Tests and checks

Tests are present in each of the feature applications: `accounts`, `ads`, `jobs`, `marketplace`, `mpesa`, and `payments`. Run the full suite with:

```bash
python manage.py test --noinput
```

Useful checks include:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py collectstatic --noinput
```

Run the tests and checks before merging or deploying changes that affect application behavior or database models.

## CI/CD

The GitHub Actions workflow at `.github/workflows/ci.yml` runs on pushes to `main` and `develop`, and on pull requests targeting `main`. It provisions PostgreSQL 16, sets up Python 3.11, installs dependencies, determines affected app test targets from changed files, runs targeted tests where possible (or the full suite for project-wide changes), and checks Django configuration and migration consistency.

The workflow reads database, Django secret-key, and Cloudinary configuration from GitHub Actions repository secrets. Configure the secrets referenced by the workflow in the repository settings for CI runs.

## Docker image and deployment

The `Dockerfile` builds the Python 3.11 application image and starts Gunicorn on port `8000`. Build and run it with a configured environment file and reachable PostgreSQL database:

```bash
docker build -t mojobs-backend .
docker run --rm --env-file .env -p 8000:8000 mojobs-backend
```

Run migrations against the same configured database before serving traffic:

```bash
docker run --rm --env-file .env mojobs-backend python manage.py migrate
```

The repository also includes `render.yml` and a `Procfile` for deployment configurations. Before production deployment, set `DEBUG=False`, restrict `ALLOWED_HOSTS`, use HTTPS, and keep production credentials outside source control.

## Project playbooks

The `gemini/` directory contains additional project instructions:

- `gemini/GEMINI.md` — repository/project guidance
- `gemini/idempotency-mpesa.md` — M-Pesa idempotency workflow
- `gemini/idempotency-payments.md` — payment idempotency workflow
- `gemini/seed-local.md` — local seed-data guidance
- `gemini/sync-swagger.md` — API documentation synchronization guidance
