# Task: Reconcile Swagger / OpenAPI Docs Across All Folders & Routes

## Scope & Target

- Audit and reconcile Swagger / OpenAPI schema configuration, endpoints, request/response schemas, status codes, and API documentation across all folders and routes in the current repository.
- Never edit, rename, or delete any files inside `*/migrations/`.
- Do NOT overwrite `gemini/GEMINI.md` or read `.env` or paths outside the current repository or its temp directory.

## Hard Guardrails

- Do NOT add new third-party dependencies.
- Keep endpoint paths, HTTP methods, auth/permissions, parameters, and request/response fields strictly aligned with existing code and schema generators—do not invent routes or fields.
- Remove stale/unmapped endpoints and fields that no longer exist in code, and add missing active endpoints/schemas.

## Steps

1. Inspect all routes/URLs, views/controllers/handlers, serializers/DTOs/schemas, OpenAPI/Swagger config, and Swagger/OpenAPI spec/doc files across all folders in the current repository.
2. Update OpenAPI/Swagger schemas, annotations, and docs so every active folder and endpoint matches the code.
3. Run schema generation, lint, or relevant tests without touching `*/migrations/`.
4. Stage only Swagger/OpenAPI/doc/schema files (and matching route/serializer/controller schema annotations) and commit with Conventional Commits (`docs: sync swagger and openapi schemas across modules`).
5. Report `git status --short`, discrepancies fixed across folders, and check/test results.
