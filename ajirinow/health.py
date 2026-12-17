import os
import time
from django.conf import settings
from django.db import connections
from django.db.utils import DatabaseError, OperationalError
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema

_HEALTH_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "status": openapi.Schema(type=openapi.TYPE_STRING),
        "env": openapi.Schema(type=openapi.TYPE_STRING),
        "server": openapi.Schema(type=openapi.TYPE_STRING),
        "db": openapi.Schema(type=openapi.TYPE_STRING),
        "db_attempts": openapi.Schema(type=openapi.TYPE_INTEGER),
        "db_error": openapi.Schema(
            type=openapi.TYPE_STRING,
            description="Database exception class name only (never the message); present only outside production when the database is unavailable",
        ),
    },
)


def _get_runtime_env() -> str:
    """Determine 'prod' vs 'local' using USE_DB_URL and Django settings."""
    raw_use_db_url = getattr(
        settings,
        "USE_DB_URL",
        os.getenv("USE_DB_URL", "false"),
    )
    use_db_url = str(raw_use_db_url).strip().lower() in ("1", "true", "yes", "on")

    explicit_env = os.getenv("ENVIRONMENT") or os.getenv("DJANGO_ENV")
    if explicit_env:
        return (
            "prod"
            if explicit_env.strip().lower() in ("prod", "production")
            else "local"
        )

    if use_db_url or not getattr(settings, "DEBUG", True):
        return "prod"
    return "local"


def _check_database_with_retries(
    max_attempts: int = 3,
    base_delay: float = 0.15,
) -> tuple[bool, int, str | None]:
    """Verify default database connectivity with bounded retries."""
    conn = connections["default"]
    last_error: str | None = None

    for attempt in range(1, max_attempts + 1):
        try:
            # Close stale/broken connections before retrying so a dropped socket isn't reused
            if attempt > 1:
                conn.close()

            with conn.cursor() as cursor:
                cursor.execute("SELECT 1;")
                cursor.fetchone()

            return True, attempt, None
        except (OperationalError, DatabaseError) as exc:
            last_error = exc.__class__.__name__
            conn.close()
            if attempt < max_attempts:
                time.sleep(base_delay * attempt)

    return False, max_attempts, last_error


@swagger_auto_schema(
    method="get", tags=["Health"], responses={200: _HEALTH_SCHEMA, 503: _HEALTH_SCHEMA}
)
@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    # 1. Server is up: reaching this handler confirms WSGI/ASGI + DRF routing are alive
    server_status = "ok"
    env_mode = _get_runtime_env()

    # Tune retry count/backoff tighter in prod so load balancers/health probes don't time out
    max_attempts = 2 if env_mode == "prod" else 3
    base_delay = 0.1 if env_mode == "prod" else 0.2

    # 2. Database check with bounded retries
    db_ok, attempts_used, error_type = _check_database_with_retries(
        max_attempts=max_attempts,
        base_delay=base_delay,
    )

    payload = {
        "status": "ok" if db_ok else "degraded",
        "env": env_mode,
        "server": server_status,
        "db": "ok" if db_ok else "unavailable",
        "db_attempts": attempts_used,
    }

    if not db_ok:
        # Expose error class only outside prod so internal details aren't leaked publicly
        if env_mode != "prod" and error_type:
            payload["db_error"] = error_type
        return Response(payload, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    return Response(payload, status=status.HTTP_200_OK)
