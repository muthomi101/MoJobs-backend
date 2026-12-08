from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from jobs.models import Job
from ads.models import Ad


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def job_payment_status(request):
    job_id = request.GET.get("job_id")
    if not job_id:
        return Response({"error": "job_id is required"}, status=400)

    try:
        job = Job.objects.get(id=job_id, client=request.user)

        if job.payment:
            return Response({
                "status": job.payment.status,
                "purpose": job.payment.purpose,
                "post_expiry_date": job.payment.post_expiry_date,
            })
        else:
            return Response({"status": "Pending"})

    except Job.DoesNotExist:
        return Response({"status": "NotFound"}, status=404)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ad_payment_status(request):
    ad_id = request.GET.get('ad_id')
    if not ad_id:
        return Response({"error": "ad_id is required"}, status=400)

    try:
        ad = Ad.objects.get(id=ad_id, client=request.user)
        status = 'completed' if ad.payment and ad.payment.status == 'Completed' else 'pending'
        return Response({'status': status})
    except Ad.DoesNotExist:
        return Response({'status': 'not_found'}, status=404)
