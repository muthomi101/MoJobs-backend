# Task: Local Synthetic Seed Workflow (`ajirinow_local`)

Follow all guardrails in `GEMINI.md` first.

## Objective

Create `seed_ajirinow_local.py` at the repository root to populate `ajirinow_local` idempotently with realistic sample data across `accounts`, `jobs`, `ads`, `marketplace`, `payments`, and `mpesa`.

## Steps to Execute

1. Inspect `models.py`, `signals.py` (if present), and serializers/views in `accounts`, `ads`, `jobs`, `marketplace`, `mpesa`, and `payments`.
2. Write or update `seed_ajirinow_local.py` at the repository root:
   - Guard against non-local databases so it refuses to run unless the target database name is `ajirinow_local`.
   - Seed in dependency order using `get_or_create` with deterministic keys and timezone-aware datetimes (`django.utils.timezone`):
     1. `accounts` (users, roles/profiles, and timezone-aware `subscription_end` datetimes)
     2. `jobs` and `ads`
     3. `marketplace`
     4. `payments` and `mpesa`
3. Apply existing migrations to `ajirinow_local`:
   - `python manage.py migrate --noinput`
4. Run the seed script twice against `ajirinow_local` to verify idempotency (zero duplicate rows on the second run):
   - `python seed_ajirinow_local.py`
   - `python seed_ajirinow_local.py`

## Hard Constraints

- Do NOT create, edit, or delete any files inside `*/migrations/` (do not run `makemigrations`).
- Do NOT overwrite or alter `GEMINI.md`.
- Do NOT run against production, staging, or CI databases.
- At completion, output record counts per model/app and `git status --short`.
