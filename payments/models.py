from django.db import models
from accounts.models import User
from django.utils import timezone
from datetime import timedelta


class Payment(models.Model):
    PURPOSE_CHOICES = [
        ("subscription", "Subscription"),
        ("post_job", "Post Job"),
        ("post_ad", "Post Ad"),
    ]
    # Canonical statuses written by the M-Pesa callback (mpesa/views.py).
    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("Completed", "Completed"),
        ("Failed", "Failed"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    phone = models.CharField(max_length=15)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    # Provider references are unique when present; blank on records created
    # before a provider call (e.g. by payments.services.create_payment).
    merchant_request_id = models.CharField(max_length=100, blank=True, default="")
    checkout_request_id = models.CharField(max_length=100, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Pending")
    description = models.TextField(blank=True)
    purpose = models.CharField(max_length=20, choices=PURPOSE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)
    # Client-supplied idempotency key for safe payment-creation retries.
    # NULL for payments created through the M-Pesa flow, which keys its
    # retries on MpesaTransaction.idempotency_key instead.
    idempotency_key = models.CharField(max_length=100, null=True, blank=True)

    post_expiry_date = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                condition=models.Q(idempotency_key__gt=""),
                name="payments_unique_user_idempotency_key",
            ),
            models.UniqueConstraint(
                fields=["checkout_request_id"],
                condition=models.Q(checkout_request_id__gt=""),
                name="payments_unique_checkout_request_id",
            ),
            models.UniqueConstraint(
                fields=["merchant_request_id"],
                condition=models.Q(merchant_request_id__gt=""),
                name="payments_unique_merchant_request_id",
            ),
        ]

    def __str__(self):
        return f"{self.user.name} - {self.purpose} - {self.status}"

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        if not self.pk:
            if self.purpose == "subscription":
                self.amount = 200
            elif self.purpose == "post_job":
                self.amount = 100
            elif self.purpose == "post_ad":
                self.amount = 500
            newly_completed = self.status == "Completed"
        else:
            # Completion side effects must apply exactly once, on the
            # transition into Completed — not on every later save (otherwise
            # duplicate callbacks/re-saves keep extending the subscription
            # or resetting the posting expiry from "now").
            previous_status = (
                Payment.objects.filter(pk=self.pk)
                .values_list("status", flat=True)
                .first()
            )
            newly_completed = (
                self.status == "Completed" and previous_status != "Completed"
            )
            if update_fields is not None and "status" not in update_fields:
                newly_completed = False

        if newly_completed:
            if self.purpose == "subscription" and self.user.role == "fundi":
                self.user.subscription_end = timezone.now().date() + timedelta(days=30)
                # Don't try to set self.user.is_subscribed — it's a @property
                self.user.save()
            elif self.purpose == "post_job":
                self.post_expiry_date = timezone.now().date() + timedelta(weeks=12)
                if update_fields is not None:
                    kwargs["update_fields"] = frozenset(update_fields) | {
                        "post_expiry_date"
                    }
            elif self.purpose == "post_ad":
                self.post_expiry_date = timezone.now().date() + timedelta(weeks=1)
                if update_fields is not None:
                    kwargs["update_fields"] = frozenset(update_fields) | {
                        "post_expiry_date"
                    }

        super().save(*args, **kwargs)
