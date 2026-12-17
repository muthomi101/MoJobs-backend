from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from payments.models import Payment
from accounts.models import User
from jobs.models import Job
from ads.models import Ad
from datetime import date, datetime, timedelta, timezone as datetime_timezone
from django.db import IntegrityError, transaction
from django.utils import timezone
from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import Timeout as RequestsTimeout

from payments import services


class PaymentTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            phone_number="0700000000",
            name="Test User",
            id_number="12345678",
            password="password",
            role="client",
        )
        self.client.force_authenticate(user=self.user)

    def test_create_payment_record(self):
        payment = Payment.objects.create(
            user=self.user,
            phone="254700000000",
            amount=500,
            merchant_request_id="mock-merchant-id",
            checkout_request_id="mock-checkout-id",
            status="Pending",
            purpose="post_job",
            description="Awaiting payment",
        )
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(payment.status, "Pending")

    def test_mark_payment_completed(self):
        payment = Payment.objects.create(
            user=self.user,
            phone="254700000000",
            amount=500,
            merchant_request_id="mock-merchant-id",
            checkout_request_id="mock-checkout-id",
            status="Pending",
            purpose="post_job",
        )
        payment.status = "Completed"
        payment.save()
        self.assertEqual(Payment.objects.get(id=payment.id).status, "Completed")

    def test_payment_related_to_job(self):
        job = Job.objects.create(
            client=self.user,
            title="Test Job",
            description="Test job desc",
            is_active=False,
        )

        payment = Payment.objects.create(
            user=self.user,
            phone="254700000000",
            amount=100,
            merchant_request_id="mock-merchant-id",
            checkout_request_id="mock-checkout-id",
            status="Completed",
            purpose="post_job",
        )

        job.payment = payment
        job.is_active = True
        job.save()

        self.assertEqual(job.payment, payment)
        self.assertTrue(job.is_active)

    def test_job_payment_status_endpoint(self):
        job = Job.objects.create(
            client=self.user,
            title="Test Job Status",
            description="Desc",
            is_active=False,
        )
        response = self.client.get(f"/api/payments/job-status/?job_id={job.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "Pending")

    def test_ad_payment_status_endpoint(self):
        ad = Ad.objects.create(
            client=self.user, title="Test Ad", description="Ad desc", is_active=False
        )
        response = self.client.get(f"/api/payments/ad-status/?ad_id={ad.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "pending")


class PaymentIdempotencyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            phone_number="0700000001",
            name="Client User",
            id_number="12345679",
            password="password",
            role="client",
        )
        self.fundi = User.objects.create_user(
            phone_number="0700000002",
            name="Fundi User",
            id_number="12345680",
            password="password",
            role="fundi",
        )

    def _create(self, **overrides):
        kwargs = {
            "user": self.user,
            "phone": "254700000001",
            "purpose": "post_job",
        }
        kwargs.update(overrides)
        return services.create_payment(**kwargs)

    def test_create_payment_is_idempotent_by_key(self):
        payment, created = self._create(idempotency_key="client-key-1")
        retry, retry_created = self._create(idempotency_key="client-key-1")

        self.assertTrue(created)
        self.assertFalse(retry_created)
        self.assertEqual(retry.pk, payment.pk)
        self.assertEqual(Payment.objects.count(), 1)

    def test_create_payment_is_idempotent_by_checkout_reference(self):
        payment, created = self._create(
            merchant_request_id="merchant-1", checkout_request_id="checkout-1"
        )
        retry, retry_created = self._create(
            merchant_request_id="merchant-2", checkout_request_id="checkout-1"
        )

        self.assertTrue(created)
        self.assertFalse(retry_created)
        self.assertEqual(retry.pk, payment.pk)
        self.assertEqual(Payment.objects.count(), 1)

    def test_idempotency_key_is_scoped_per_user(self):
        payment, _ = self._create(user=self.user, idempotency_key="shared-key")
        other, other_created = self._create(
            user=self.fundi, idempotency_key="shared-key"
        )

        self.assertTrue(other_created)
        self.assertNotEqual(other.pk, payment.pk)
        self.assertEqual(Payment.objects.count(), 2)

    def test_duplicate_checkout_reference_violates_unique_constraint(self):
        self._create(merchant_request_id="merchant-1", checkout_request_id="checkout-1")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Payment.objects.create(
                    user=self.user,
                    phone="254700000001",
                    amount=100,
                    merchant_request_id="merchant-2",
                    checkout_request_id="checkout-1",
                    status="Pending",
                    purpose="post_job",
                )

    def test_create_payment_rejects_unknown_purpose(self):
        with self.assertRaises(ValueError):
            self._create(purpose="not-a-purpose")

    def test_repeated_completion_via_stale_instance_does_not_reapply_effects(self):
        payment, _ = self._create(idempotency_key="stale-key")
        stale = Payment.objects.get(pk=payment.pk)

        services.complete_payment(payment)
        # Simulate a later save having changed expiry; a duplicate
        # completion must not reset it back to "now + 12 weeks".
        Payment.objects.filter(pk=payment.pk).update(post_expiry_date=date(2000, 1, 1))

        result = services.complete_payment(stale)  # stale in-memory "Pending"

        self.assertEqual(result.status, "Completed")
        self.assertEqual(
            Payment.objects.get(pk=payment.pk).post_expiry_date, date(2000, 1, 1)
        )

    def test_repeated_completion_does_not_recredit_subscription(self):
        payment, _ = self._create(
            user=self.fundi, purpose="subscription", idempotency_key="sub-key"
        )

        services.complete_payment(payment)
        # subscription_end is a DateTimeField: use an aware datetime so the
        # stored value round-trips exactly.
        marker = datetime(2000, 1, 1, tzinfo=datetime_timezone.utc)
        self.fundi.subscription_end = marker
        self.fundi.save(update_fields=["subscription_end"])

        services.complete_payment(payment)
        self.fundi.refresh_from_db()

        self.assertEqual(self.fundi.subscription_end, marker)

    def test_direct_resave_of_completed_payment_does_not_reapply_effects(self):
        payment, _ = self._create(purpose="post_ad", idempotency_key="ad-key")
        payment.status = "Completed"
        payment.save()

        # A re-applied side effect would overwrite this with "now + 1 week";
        # an already-Completed save must leave the field as-is.
        payment.post_expiry_date = date(2001, 1, 1)
        payment.save()

        self.assertEqual(
            Payment.objects.get(pk=payment.pk).post_expiry_date, date(2001, 1, 1)
        )

    def test_completed_and_failed_are_terminal(self):
        payment, _ = self._create(checkout_request_id="checkout-terminal")
        services.complete_payment(payment.pk)
        result = services.fail_payment(payment.pk)
        self.assertEqual(result.status, "Completed")

        failed, _ = self._create(checkout_request_id="checkout-failed")
        services.fail_payment(failed.pk)
        result = services.complete_payment(failed.pk)
        self.assertEqual(result.status, "Failed")

    def test_transition_rejects_unknown_status(self):
        payment, _ = self._create(idempotency_key="unknown-status-key")
        with self.assertRaises(ValueError):
            services.transition_payment_status(payment.pk, "Exploded")

    def test_call_payment_provider_injects_timeouts(self):
        calls = []

        def provider(*args, **kwargs):
            calls.append(kwargs)
            return {"ok": True}

        self.assertEqual(services.call_payment_provider(provider), {"ok": True})
        self.assertEqual(calls[-1]["timeout"], services.DEFAULT_TIMEOUT_SECONDS)

        services.call_payment_provider(provider, timeout=3)
        self.assertEqual(calls[-1]["timeout"], 3)

        def no_timeout_param(value):
            return value * 2

        self.assertEqual(services.call_payment_provider(no_timeout_param, 21), 42)

    def test_call_payment_provider_timeout_and_error_handling(self):
        def slow_provider(timeout=None):
            raise RequestsTimeout("timed out")

        with self.assertRaises(services.PaymentProviderTimeout):
            services.call_payment_provider(slow_provider)

        def unreachable_provider(timeout=None):
            raise RequestsConnectionError("connection failed")

        with self.assertRaises(services.PaymentProviderError):
            services.call_payment_provider(unreachable_provider)

        def builtin_slow_provider(**kwargs):
            raise TimeoutError("timed out")

        with self.assertRaises(services.PaymentProviderTimeout):
            services.call_payment_provider(builtin_slow_provider)

        with self.assertRaises(ValueError):
            services.call_payment_provider(lambda **kwargs: None, timeout=0)
