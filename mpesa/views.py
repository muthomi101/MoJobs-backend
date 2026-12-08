from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from rest_framework.permissions import IsAuthenticated

from .services import lipa_na_mpesa_online
from payments.models import Payment
from jobs.models import Job
from ads.models import Ad

PURPOSE_AMOUNTS = {
    "subscription": 200,
    "post_job": 100,
    "post_ad": 500,
}

class STKPushView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        purpose = request.data.get("purpose")
        phone = request.data.get("phone")

        if not phone or not purpose:
            return Response({"error": "Phone and purpose are required"}, status=400)

        if purpose not in PURPOSE_AMOUNTS:
            return Response({"error": "Invalid purpose"}, status=400)

        if phone.startswith("0"):
            phone = "254" + phone[1:]

        amount = PURPOSE_AMOUNTS[purpose]

        try:
            result = lipa_na_mpesa_online(phone, amount)

            if result.get("ResponseCode") == "0":
                payment = Payment.objects.create(
                    user=user,
                    phone=phone,
                    amount=amount,
                    merchant_request_id=result["MerchantRequestID"],
                    checkout_request_id=result["CheckoutRequestID"],
                    status="Pending",
                    description=result.get("CustomerMessage", ""),
                    purpose=purpose,
                )

                return Response({
                    "message": "STK push sent",
                    "checkout_id": result["CheckoutRequestID"],
                    "payment_id": payment.id,
                })

            return Response(result)

        except Exception as e:
            return Response({"error": str(e)}, status=500)


@csrf_exempt
@api_view(['POST'])
def mpesa_callback(request):
    data = request.data
    body = data.get('Body', {}).get('stkCallback', {})
    merchant_request_id = body.get('MerchantRequestID')
    checkout_request_id = body.get('CheckoutRequestID')
    result_code = body.get('ResultCode')
    result_desc = body.get('ResultDesc')

    try:
        payment = Payment.objects.get(
            merchant_request_id=merchant_request_id,
            checkout_request_id=checkout_request_id
        )

        if result_code == 0:
            amount = next(
                (item['Value'] for item in body.get('CallbackMetadata', {}).get('Item', []) if item['Name'] == 'Amount'),
                payment.amount
            )
            payment.amount = amount
            payment.status = 'Completed'
            payment.description = result_desc
            payment.save()

            if payment.purpose == 'post_job':
                job = Job.objects.filter(
                    client=payment.user,
                    is_active=False,
                    payment__isnull=True
                ).order_by('-created_at').first()
                if job:
                    job.payment = payment
                    job.save()
                    job.activate()

            elif payment.purpose == 'post_ad':
                ad = Ad.objects.filter(client=payment.user, is_active=False, payment__isnull=True).order_by('-created_at').first()
                if ad:
                    ad.payment = payment
                    ad.save()
                    ad.activate()

        else:
            payment.status = 'Failed'
            payment.description = result_desc
            payment.save()

    except Payment.DoesNotExist:
        pass

    return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})
