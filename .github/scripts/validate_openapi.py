"""Validate that the drf-yasg OpenAPI schema still generates successfully.

Run with Django settings configured (CI injects DB/secret env vars).
Exits non-zero if the schema cannot be generated, protecting against
docs drift between code and the published Swagger/ReDoc UI.
"""

import os
import sys

# Ensure the repository root (containing the `ajirinow` package) is importable
# when this script is invoked from `.github/scripts/`.
sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ajirinow.settings")

import django  # noqa: E402

django.setup()

from django.test import RequestFactory  # noqa: E402
from drf_yasg import openapi  # noqa: E402
from drf_yasg.views import get_schema_view  # noqa: E402
from rest_framework import permissions  # noqa: E402


def main() -> int:
    schema_view = get_schema_view(
        openapi.Info(title="AjiriNow API", default_version="v1"),
        public=True,
        permission_classes=[permissions.AllowAny],
    )
    factory = RequestFactory()
    request = factory.get("/swagger.json")
    response = schema_view.without_ui(cache_timeout=0)(request)
    if response.status_code != 200:
        print(f"OpenAPI schema generation failed with status {response.status_code}")
        return 1
    schema = response.data
    paths = schema.get("paths", {})
    print(f"OpenAPI schema generated OK; paths: {len(paths)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
