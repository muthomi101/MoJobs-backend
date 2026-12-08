cat << 'EOF' > GEMINI.md

# AjiriNow Refactor & Cleanup Rules

## Objective

Clean and refactor one Django app folder at a time to make `ajirinow` production-ready, resilient, and simple.

## Architecture & Scope Rules

- Keep the existing flat app layout (`accounts`, `ads`, `jobs`, `marketplace`, `mpesa`, `payments`, `ajirinow`). Never move or rename apps.
- Only edit files inside the folder requested in the prompt.
- Never edit existing files inside `*/migrations/`. Only generate a new migration if required by a bug fix (`docker compose exec backend python manage.py makemigrations <app_name> --noinput`).
- Keep views thin: extract external HTTP calls and multi-step state transitions into `services.py` inside that app only when needed.
- Do not add new third-party dependencies, base-class hierarchies, or overengineered abstractions.
- **Leave working code alone:** If the existing code in the target folder is already clean, simple, and production-ready, do not rewrite it for style preferences and do not create empty commits.

## Style & Commenting Rules (Zen of Python)

- Keep code simple, flat, explicit, and readable over clever or dense abstractions.
- Remove redundant, commented-out, or noisy comments that merely restate what the code already says.
- Add concise, high-signal comments only where needed to explain _why_ non-obvious domain rules, Daraja/payment edge cases, or trade-offs exist.

## Resilience Rules

- Every external HTTP call must define an explicit `timeout` and handle network/non-2xx errors cleanly.
- Validate inputs at serializer/service boundaries; never use bare `except:` or `except Exception: pass`.
- Read secrets and config from `django.conf.settings`, never hardcoded or logged.

## Test & Git Gate

- Always run tests inside Docker with `--noinput`: `docker compose exec backend python manage.py test <app_name> --noinput`.
- **Fix broken tests:** If tests fail to run or fail because the test suite is missing, broken, or outdated, debug and fix or rewrite the tests in `<app_name>/tests.py` so they accurately verify real behavior (mocking external HTTP calls like M-Pesa).
- Stage only the target folder (`git add <app_name>/`) and commit only when tests pass and actual changes were needed, using Conventional Commits: `refactor(<app>): <concise summary>`, `fix(<app>): <concise summary>`, or `test(<app>): <concise summary>`.
- If tests still fail after 2 genuine fix attempts, run `git checkout -- <app_name>/` and stop with a clear summary of what failed.

## Standing Rule: GitHub Actions CI

- When asked to add or update CI/CD or GitHub Actions, create or update `.github/workflows/ci.yml` directly rather than only describing it.
- Trigger on `push` and `pull_request` for target branches (`main`, `develop`), and run on `ubuntu-latest` with a `postgres:16-alpine` service container (`pg_isready` health check) and Python `3.11`.
- Install dependencies from `requirements.txt`, run `python manage.py check`, and run `python manage.py test ... --noinput` across `ajirinow`, `accounts`, and refactored apps (`ads`, `jobs`, `marketplace`, `mpesa`, `payments`) as each is verified.
- Keep `*/migrations/` untouched unless schema changes are explicitly requested.
- Note in the summary that GitHub branch protection / rulesets on `main` must still be enabled once in GitHub Settings to require the workflow check before merging PRs.

  EOF
