from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from jobs.models import Job
from ads.models import Ad
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema

_ERROR_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={"error": openapi.Schema(type=openapi.TYPE_STRING)},
)
# "Pending" (no payment row yet) returns only {"status": ...}, hence only status is required.
_JOB_STATUS_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    required=["status"],
    properties={
        "status": openapi.Schema(type=openapi.TYPE_STRING),
        "purpose": openapi.Schema(type=openapi.TYPE_STRING),
        "post_expiry_date": openapi.Schema(
            type=openapi.TYPE_STRING, format="date", **{"x-nullable": True}
        ),
    },
)
_STATUS_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={"status": openapi.Schema(type=openapi.TYPE_STRING)},
)


@swagger_auto_schema(
    method="get",
    tags=["Payments"],
    manual_parameters=[
        openapi.Parameter(
            "job_id",
            openapi.IN_QUERY,
            type=openapi.TYPE_INTEGER,
            required=True,
            description="ID of the job owned by the authenticated user",
        )
    ],
    responses={200: _JOB_STATUS_SCHEMA, 400: _ERROR_SCHEMA, 404: _STATUS_SCHEMA},
)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def job_payment_status(request):
    job_id = request.GET.get("job_id")
    if not job_id:
        return Response({"error": "job_id is required"}, status=400)
    try:
        job_id = int(job_id)
    except (TypeError, ValueError):
        return Response({"error": "job_id must be an integer"}, status=400)

    try:
        job = Job.objects.get(id=job_id, client=request.user)

        if job.payment:
            return Response(
                {
                    "status": job.payment.status,
                    "purpose": job.payment.purpose,
                    "post_expiry_date": job.payment.post_expiry_date,
                }
            )
        else:
            return Response({"status": "Pending"})

    except Job.DoesNotExist:
        return Response({"status": "NotFound"}, status=404)


@swagger_auto_schema(
    method="get",
    tags=["Payments"],
    manual_parameters=[
        openapi.Parameter(
            "ad_id",
            openapi.IN_QUERY,
            type=openapi.TYPE_INTEGER,
            required=True,
            description="ID of the ad owned by the authenticated user",
        )
    ],
    responses={200: _STATUS_SCHEMA, 400: _ERROR_SCHEMA, 404: _STATUS_SCHEMA},
)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def ad_payment_status(request):
    ad_id = request.GET.get("ad_id")
    if not ad_id:
        return Response({"error": "ad_id is required"}, status=400)
    try:
        ad_id = int(ad_id)
    except (TypeError, ValueError):
        return Response({"error": "ad_id must be an integer"}, status=400)

    try:
        ad = Ad.objects.get(id=ad_id, client=request.user)
        status = (
            "completed"
            if ad.payment and ad.payment.status == "Completed"
            else "pending"
        )
        return Response({"status": status})
    except Ad.DoesNotExist:
        return Response({"status": "not_found"}, status=404)
