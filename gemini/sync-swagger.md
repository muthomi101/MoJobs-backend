# Task: Reconcile Swagger / OpenAPI Docs Across All Folders & Routes

## API Rate-Limit & Execution Rules (CRITICAL)

- You are running on a strict 5 RPM (requests per minute) API quota. Every individual tool call counts as a request.
- **Batch your discovery:** Use a single shell command (e.g., `find` + `grep` or a quick Python/Node inspection script) to locate and inspect all route files, serializers/DTOs, and Swagger/OpenAPI configs in ONE turn rather than calling `read_file` or `grep` one file at a time.
- **Batch your edits & checks:** Group file updates, schema generation, linting, and `git add`/`git commit` into as few shell commands as possible.
- **Keep context lean:** Do not dump massive generated `.json`/`.yaml` OpenAPI specs to stdout unless checking specific diffs.

## Scope & Target

- Audit and reconcile Swagger / OpenAPI schema configuration, endpoints, request/response schemas, status codes, and API documentation across all folders and routes in the current repository.
- Never edit, rename, or delete any files inside `*/migrations/`.
- Do NOT overwrite `gemini/GEMINI.md` or read `.env` or paths outside the current repository or its temp directory.

## Hard Guardrails

- Do NOT add new third-party dependencies.
- Keep endpoint paths, HTTP methods, auth/permissions, parameters, and request/response fields strictly aligned with existing code and schema generators—do not invent routes or fields.
- Remove stale/unmapped endpoints and fields that no longer exist in code, and add missing active endpoints/schemas.

## Steps

1. Run one batched shell command to map all routes/URLs, views/controllers/handlers, serializers/DTOs/schemas, OpenAPI/Swagger configs, and existing spec/doc files across all folders.
2. Update OpenAPI/Swagger schemas, annotations, and docs so every active folder and endpoint matches the code.
3. Run schema generation, lint, or relevant tests without touching `*/migrations/`.
4. Stage only Swagger/OpenAPI/doc/schema files (and matching route/serializer/controller schema annotations) and commit with Conventional Commits (`docs: sync swagger and openapi schemas across modules`).
5. Report `git status --short`, discrepancies fixed across folders, and check/test results.
