# MoJobs Backend

MoJobs is a Django REST Framework backend for a localized digital marketplace covering gig work, job dispatch, business advertising, and peer-to-peer commerce. The repository is organized as a modular Django monolith: each business domain is a Django app, with project configuration in `ajirinow/`.

## What’s in the repository

| Path | Responsibility |
| --- | --- |
| `ajirinow/` | Django project settings, root URL configuration, and WSGI/ASGI entry points. |
| `accounts/` | User and account APIs; defines the project’s custom user model. |
| `jobs/` | Job-related API and domain logic. |
| `ads/` | Advertising API and domain logic. |
| `marketplace/` | Marketplace API and domain logic. |
| `payments/` | Payment records and payment-related API. |
| `mpesa/` | Safaricom Daraja integration and callback handling. |
| `manage.py` | Django management commands. |
| `requirements.txt` | Pinned Python dependencies. |
| `Dockerfile`, `docker-compose.yml` | Container image and a Compose service definition. |
| `render.yml`, `Procfile` | Render and Procfile-based deployment configuration. |
| `.env-example` | Names and examples of environment variables used by the app. |

Each app contains its own routes, views and models; several apps also include serializers, migrations and Django tests. The top-level API routes are registered in `ajirinow/urls.py`.

## Technology

- Python 3.11 (container image) and Django 5.2
- Django REST Framework
- PostgreSQL (`psycopg2-binary`); database URLs are parsed with `dj-database-url`
- Django REST Framework token authentication
- `drf-yasg` for Swagger UI and ReDoc
- Cloudinary for media storage and WhiteNoise for static files
- Safaricom Daraja configuration for M-Pesa integration
- Gunicorn for WSGI serving; Docker and Render deployment files are included

## API routes and documentation

| API area | Prefix |
| --- | --- |
| Accounts | `/api/accounts/` |
| Jobs | `/api/jobs/` |
| Ads | `/api/ads/` |
| M-Pesa | `/api/mpesa/` |
| Payments | `/api/payments/` |
| Marketplace | `/api/marketplace/` |

When the application is running, the interactive API documentation is available at:

- Swagger UI: `/swagger/`
- ReDoc: `/redoc/`

The accounts URL configuration is included at `/api/accounts/` in the project URL configuration. Use the app routes and generated API schema as the source of truth for individual operations and request payloads.

## Local development

### Prerequisites

- Python 3.11
- PostgreSQL, running locally or available through a database URL
- Git

### Set up

```bash
git clone https://github.com/muthomi101/MoJobs-backend.git
cd MoJobs-backend

python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env-example .env
```

Edit `.env` with a Django secret key and your local database connection. The settings load `.env` from the working directory. For local PostgreSQL credentials, set `USE_DB_URL=false` and provide `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`. Alternatively, set `USE_DB_URL=true` and provide `DATABASE_URL` for a PostgreSQL connection URL.

For integrations, set the relevant `MPESA_*` and `CALLBACK_URL` values. Cloudinary-backed media storage uses `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, and `CLOUDINARY_API_SECRET`. Keep real credentials out of source control; use sandbox credentials during integration development.

Apply database migrations and start Django’s development server:

```bash
python manage.py migrate
python manage.py runserver
```

The API will be available at `http://127.0.0.1:8000/`. To create an admin account, run:

```bash
python manage.py createsuperuser
```

## Tests and useful commands

Run the Django test suite across installed applications with:

```bash
python manage.py test
```

Other commonly used Django commands:

```bash
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py collectstatic --noinput
```

Tests are present in the Django apps. Run the suite before merging or deploying changes that affect application behavior or data models.

## Docker

The Dockerfile builds a Python 3.11 image and starts Gunicorn on port `8000`. Build and run it with a configured `.env` file and a reachable PostgreSQL database:

```bash
docker build -t mojobs-backend .
docker run --rm --env-file .env -p 8000:8000 mojobs-backend
```

Run migrations against the same configured database before serving traffic:

```bash
docker run --rm --env-file .env mojobs-backend python manage.py migrate
```

`docker-compose.yml` currently defines only the `backend` service; it does not provision PostgreSQL and contains a placeholder `DATABASE_URL`. Configure a real database connection before using Compose.

## Deployment and production configuration

The repository includes a Render web-service definition in `render.yml` and a Gunicorn `Procfile`. The Render file currently specifies a Python service on the free plan, installs `requirements.txt`, and starts `gunicorn ajirinow.wsgi`. These files describe deployment entry points; they do not by themselves provision or secure production infrastructure. Configure production secrets and a managed PostgreSQL database through the hosting provider’s environment settings.

**Review the Django security settings before deploying to production.** In the checked-in settings, `DEBUG` defaults to `True` and `ALLOWED_HOSTS` is `['*']`; set `DEBUG=False` and restrict allowed hosts to the deployed domains as part of production hardening. Review Django’s deployment checklist, HTTPS/proxy and CSRF settings, CORS origins, database backups, and credential rotation for your hosting environment. Never use development or Daraja sandbox credentials for live payments.

## Automation status

No GitHub Actions workflow is present in the repository at this time. Tests can be run locally with `python manage.py test`; CI automation can be added separately when a workflow is defined.

## Project history

The Django project package and some integration names retain the earlier AjiriNow identity while the product is now named MoJobs.
