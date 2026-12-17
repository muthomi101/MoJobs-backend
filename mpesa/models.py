from django.db import models
from django.db.models import UniqueConstraint, Q
from payments.models import Payment


class MpesaTransaction(models.Model):
    payment = models.OneToOneField(
        Payment,
        on_delete=models.CASCADE,
        related_name="mpesa_transaction",
        null=True,
        blank=True,
    )
    idempotency_key = models.CharField(
        max_length=100, blank=True, null=True, db_index=True
    )
    merchant_request_id = models.CharField(
        max_length=100, blank=True, null=True, db_index=True
    )
    checkout_request_id = models.CharField(
        max_length=100, blank=True, null=True, db_index=True
    )
    mpesa_receipt_number = models.CharField(
        max_length=100, blank=True, null=True, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "mpesa"
        constraints = [
            UniqueConstraint(
                fields=["idempotency_key"],
                name="unique_mpesa_idempotency_key",
                condition=Q(idempotency_key__isnull=False),
            ),
            UniqueConstraint(
                fields=["checkout_request_id"],
                name="unique_mpesa_checkout_request_id",
                condition=Q(checkout_request_id__isnull=False),
            ),
            UniqueConstraint(
                fields=["merchant_request_id"],
                name="unique_mpesa_merchant_request_id",
                condition=Q(merchant_request_id__isnull=False),
            ),
            UniqueConstraint(
                fields=["mpesa_receipt_number"],
                name="unique_mpesa_receipt_number",
                condition=Q(mpesa_receipt_number__isnull=False),
            ),
        ]

    def __str__(self):
        return f"MpesaTransaction {self.checkout_request_id or self.idempotency_key}"


mpesa = MpesaTransaction
