# Task: Idempotency & Retry Safety for `mpesa`

## Scope & Target

- Work ONLY inside `mpesa/` (do NOT modify `payments/`, other apps, or `gemini/GEMINI.md`).
- Never edit, rename, or delete existing files inside `mpesa/migrations/` or any other `*/migrations/` folder.

## Hard Guardrails

- Do NOT read `.env` or any path outside `/home/alcodist/MoJobs-backend` or `/home/alcodist/.gemini/tmp/mojobs-backend`. Use `settings.py` and existing environment variables / `docker compose` instead.
- Do NOT add new third-party dependencies.
- Keep views thin; put idempotency/deduplication and Daraja HTTP logic in `mpesa/services.py` (or appropriate module inside `mpesa/`).

## Step 1: Inspect Before Changing Schema

- Inspect `mpesa/models.py`, `mpesa/serializers.py`, `mpesa/views.py`, `mpesa/services.py` (if present), and `mpesa/migrations/` first.
- Check what fields, indexes, and uniqueness constraints already exist for STK push initiation, `CheckoutRequestID`, `MerchantRequestID`, and `MpesaReceiptNumber`. Do not assume existing field names.

## Step 2: Schema & Service Implementation

- Add only the missing fields or database `UniqueConstraint`s in `mpesa/models.py` needed for safe STK retries and callback/receipt deduplication.
- If `mpesa/models.py` changes, create a single new migration with `docker compose exec backend python manage.py makemigrations mpesa --noinput` (without editing any existing migration file).
- For outbound STK push initiation: tie an idempotency key or deterministic reference to the local transaction/payment record before calling Daraja APIs so retries reuse the existing record instead of sending duplicate STK prompts.
- Every external Daraja HTTP call must set an explicit `timeout` and handle timeouts, connection errors, and non-2xx responses cleanly without bare `except:` or logging secrets.
- For inbound Daraja callbacks/receipts: treat deliveries as at-least-once, deduplicate using gateway identifiers (`CheckoutRequestID` and/or `MpesaReceiptNumber` when present), and guard status/ledger transitions inside `transaction.atomic()` with `select_for_update()`.

## Step 3: Tests & Verification

- Add or update tests in `mpesa/tests.py` mocking external Daraja HTTP calls and testing duplicate STK initiation retries, duplicate/replayed callbacks, and timeout/error handling.
- Apply migrations (`docker compose exec backend python manage.py migrate --noinput`) if a new migration was generated, then run `docker compose exec backend python manage.py test mpesa --noinput`.
- Stage only `mpesa/` (and any new migration in `mpesa/migrations/`) and commit with Conventional Commits (`feat(mpesa): enforce idempotency on STK and callbacks`).
- Report `git status --short` and test results at the end.
