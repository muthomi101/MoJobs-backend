from rest_framework import serializers
from .models import Payment

class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ['id', 'user', 'phone', 'amount', 'merchant_request_id', 'checkout_request_id', 'status', 'description', 'purpose', 'created_at', 'post_expiry_date']

