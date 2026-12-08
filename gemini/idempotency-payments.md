# Task: Idempotency & Retry Safety for `payments`

## Scope & Target

- Work ONLY inside `payments/` (do NOT modify `mpesa/`, other apps, or `gemini/GEMINI.md`).
- Never edit, rename, or delete existing files inside `payments/migrations/` or any other `*/migrations/` folder.

## Hard Guardrails

- Do NOT read `.env` or any path outside `/home/alcodist/MoJobs-backend` or `/home/alcodist/.gemini/tmp/mojobs-backend`. Use `settings.py` and existing environment variables / `docker compose` instead.
- Do NOT add new third-party dependencies.
- Keep views thin; put idempotency/deduplication and payment transaction logic in `payments/services.py` (or appropriate module inside `payments/`).

## Step 1: Inspect Before Changing Schema

- Inspect only `payments/models.py`, `payments/serializers.py`, `payments/views.py`, `payments/services.py` (if present), `payments/tests.py` (if present), and `payments/migrations/`.
- Check what payment intent/transaction/reference fields, statuses, indexes, and uniqueness constraints already exist before changing models.

## Step 2: Schema & Service Implementation

- Add only the missing fields or database `UniqueConstraint`s in `payments/models.py` needed for idempotent payment creation, retries, and status/ledger safety.
- If `payments/models.py` changes, create a single new migration with `docker compose exec backend python manage.py makemigrations payments --noinput` without editing any existing migration file.
- Guard payment state/ledger mutations inside `transaction.atomic()` with `select_for_update()`, reuse or return existing records for duplicate idempotency keys/references instead of double-charging or double-crediting, and enforce explicit `timeout`s plus clean error handling on any external payment API calls (no bare `except:` or logging secrets).

## Step 3: Tests & Verification

- Add or update tests in `payments/tests.py` covering duplicate payment creation/retries, concurrent or repeated state transitions, and timeout/error handling.
- Run `docker compose exec backend python manage.py migrate --noinput` (if a new migration was generated) and `docker compose exec backend python manage.py test payments --noinput`.
- Stage only `payments/` (and any new migration in `payments/migrations/`) and commit with Conventional Commits (`feat(payments): enforce payment idempotency and retry safety`).
- Report `git status --short` and test results at the end.
