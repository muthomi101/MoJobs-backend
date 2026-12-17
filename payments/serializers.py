from rest_framework import serializers
from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        # Explicit allowlist (not '__all__'): payments can gain internal/sensitive
        # fields, which must never leak into the API by default. Add new model
        # fields here deliberately.
        fields = [
            "id",
            "user",
            "phone",
            "amount",
            "merchant_request_id",
            "checkout_request_id",
            "status",
            "description",
            "purpose",
            "created_at",
            "post_expiry_date",
            "idempotency_key",
        ]
