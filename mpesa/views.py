from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from rest_framework.permissions import IsAuthenticated
from django.db import transaction

from .services import lipa_na_mpesa_online
from .models import MpesaTransaction
from payments.models import Payment
from jobs.models import Job
from ads.models import Ad
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema

_ERROR_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={"error": openapi.Schema(type=openapi.TYPE_STRING)},
)
_STKPUSH_REQUEST_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "purpose": openapi.Schema(
            type=openapi.TYPE_STRING, enum=["subscription", "post_job", "post_ad"]
        ),
        "phone": openapi.Schema(type=openapi.TYPE_STRING),
        "idempotency_key": openapi.Schema(type=openapi.TYPE_STRING),
    },
    required=["purpose", "phone"],
)
_STKPUSH_RESPONSE_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "message": openapi.Schema(type=openapi.TYPE_STRING),
        "checkout_id": openapi.Schema(type=openapi.TYPE_STRING),
        "payment_id": openapi.Schema(type=openapi.TYPE_INTEGER),
    },
)
_CALLBACK_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "Body": openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "stkCallback": openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        "MerchantRequestID": openapi.Schema(type=openapi.TYPE_STRING),
                        "CheckoutRequestID": openapi.Schema(type=openapi.TYPE_STRING),
                        "ResultCode": openapi.Schema(type=openapi.TYPE_INTEGER),
                        "ResultDesc": openapi.Schema(type=openapi.TYPE_STRING),
                        "CallbackMetadata": openapi.Schema(type=openapi.TYPE_OBJECT),
                    },
                )
            },
        )
    },
)
_CALLBACK_RESPONSE_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "ResultCode": openapi.Schema(type=openapi.TYPE_INTEGER),
        "ResultDesc": openapi.Schema(type=openapi.TYPE_STRING),
    },
)

PURPOSE_AMOUNTS = {
    "subscription": 200,
    "post_job": 100,
    "post_ad": 500,
}


class STKPushView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=["Mpesa"],
        request_body=_STKPUSH_REQUEST_SCHEMA,
        manual_parameters=[
            openapi.Parameter(
                "X-Idempotency-Key",
                openapi.IN_HEADER,
                type=openapi.TYPE_STRING,
                required=False,
                description="Optional idempotency key; defaults to user-purpose-phone-amount",
            )
        ],
        responses={
            200: _STKPUSH_RESPONSE_SCHEMA,
            400: _ERROR_SCHEMA,
            500: _ERROR_SCHEMA,
        },
    )
    def post(self, request):
        user = request.user
        purpose = request.data.get("purpose")
        phone = request.data.get("phone")
        idempotency_key = request.headers.get("X-Idempotency-Key") or request.data.get(
            "idempotency_key"
        )

        if not phone or not purpose:
            return Response({"error": "Phone and purpose are required"}, status=400)

        if purpose not in PURPOSE_AMOUNTS:
            return Response({"error": "Invalid purpose"}, status=400)

        if phone.startswith("0"):
            phone = "254" + phone[1:]

        amount = PURPOSE_AMOUNTS[purpose]

        if not idempotency_key:
            idempotency_key = f"{user.id}-{purpose}-{phone}-{amount}"

        try:
            with transaction.atomic():
                existing_tx = (
                    MpesaTransaction.objects.select_for_update()
                    .filter(idempotency_key=idempotency_key)
                    .first()
                )

                if existing_tx and existing_tx.payment:
                    payment = existing_tx.payment
                    return Response(
                        {
                            "message": "STK push already initiated (idempotent retry)",
                            "checkout_id": payment.checkout_request_id,
                            "payment_id": payment.id,
                        }
                    )

                result = lipa_na_mpesa_online(phone, amount)

                if result.get("ResponseCode") == "0":
                    merchant_request_id = result["MerchantRequestID"]
                    checkout_request_id = result["CheckoutRequestID"]

                    payment = Payment.objects.create(
                        user=user,
                        phone=phone,
                        amount=amount,
                        merchant_request_id=merchant_request_id,
                        checkout_request_id=checkout_request_id,
                        status="Pending",
                        description=result.get("CustomerMessage", ""),
                        purpose=purpose,
                    )

                    MpesaTransaction.objects.create(
                        payment=payment,
                        idempotency_key=idempotency_key,
                        merchant_request_id=merchant_request_id,
                        checkout_request_id=checkout_request_id,
                    )

                    return Response(
                        {
                            "message": "STK push sent",
                            "checkout_id": checkout_request_id,
                            "payment_id": payment.id,
                        }
                    )

                return Response(result)

        except Exception as e:
            return Response({"error": str(e)}, status=500)


@csrf_exempt
@swagger_auto_schema(
    method="post",
    tags=["Mpesa"],
    request_body=_CALLBACK_SCHEMA,
    responses={200: _CALLBACK_RESPONSE_SCHEMA},
)
@api_view(["POST"])
def mpesa_callback(request):
    data = request.data
    body = data.get("Body", {}).get("stkCallback", {})
    merchant_request_id = body.get("MerchantRequestID")
    checkout_request_id = body.get("CheckoutRequestID")
    result_code = body.get("ResultCode")
    result_desc = body.get("ResultDesc")

    callback_metadata = body.get("CallbackMetadata", {}).get("Item", [])
    mpesa_receipt_number = next(
        (
            item["Value"]
            for item in callback_metadata
            if item["Name"] == "MpesaReceiptNumber"
        ),
        None,
    )

    try:
        with transaction.atomic():
            payment = Payment.objects.select_for_update().get(
                merchant_request_id=merchant_request_id,
                checkout_request_id=checkout_request_id,
            )

            mpesa_tx = (
                MpesaTransaction.objects.select_for_update()
                .filter(checkout_request_id=checkout_request_id)
                .first()
            )

            if payment.status in ["Completed", "Failed"]:
                return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})

            if mpesa_receipt_number and mpesa_tx and mpesa_tx.mpesa_receipt_number:
                if mpesa_tx.mpesa_receipt_number == mpesa_receipt_number:
                    return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})

            if mpesa_tx and mpesa_receipt_number:
                mpesa_tx.mpesa_receipt_number = mpesa_receipt_number
                mpesa_tx.save()

            if result_code == 0:
                amount = next(
                    (
                        item["Value"]
                        for item in callback_metadata
                        if item["Name"] == "Amount"
                    ),
                    payment.amount,
                )
                payment.amount = amount
                payment.status = "Completed"
                payment.description = result_desc
                payment.save()

                if payment.purpose == "post_job":
                    job = (
                        Job.objects.filter(
                            client=payment.user, is_active=False, payment__isnull=True
                        )
                        .order_by("-created_at")
                        .first()
                    )
                    if job:
                        job.payment = payment
                        job.save()
                        job.activate()

                elif payment.purpose == "post_ad":
                    ad = (
                        Ad.objects.filter(
                            client=payment.user, is_active=False, payment__isnull=True
                        )
                        .order_by("-created_at")
                        .first()
                    )
                    if ad:
                        ad.payment = payment
                        ad.save()
                        ad.activate()

            else:
                payment.status = "Failed"
                payment.description = result_desc
                payment.save()

    except Payment.DoesNotExist:
        pass

    return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})
