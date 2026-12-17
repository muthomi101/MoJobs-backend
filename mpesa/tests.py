from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from accounts.models import User
from payments.models import Payment
from mpesa.models import MpesaTransaction
from django.utils import timezone
from unittest.mock import patch
from requests.exceptions import Timeout


class MpesaTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            phone_number="0711111111",
            name="Test Fundi",
            id_number="11111111",
            password="testpass123",
            role="fundi",
        )
        login_res = self.client.post(
            "/api/accounts/login/",
            {"phone_number": "0711111111", "password": "testpass123"},
        )
        self.token = login_res.data.get("token") or login_res.data.get("access")

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token}")

    @patch("mpesa.views.lipa_na_mpesa_online")
    def test_stk_push_success(self, mock_lipa):
        mock_lipa.return_value = {
            "MerchantRequestID": "mocked_id",
            "CheckoutRequestID": "mocked_checkout",
            "ResponseCode": "0",
            "CustomerMessage": "STK push initiated",
        }

        response = self.client.post(
            "/api/mpesa/stkpush/",
            {"purpose": "subscription", "phone": "0711111111"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("checkout_id", response.data)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(MpesaTransaction.objects.count(), 1)

    @patch("mpesa.views.lipa_na_mpesa_online")
    def test_stk_push_idempotency_retry(self, mock_lipa):
        mock_lipa.return_value = {
            "MerchantRequestID": "mocked_id_retry",
            "CheckoutRequestID": "mocked_checkout_retry",
            "ResponseCode": "0",
            "CustomerMessage": "STK push initiated",
        }

        # First request with idempotency key
        response1 = self.client.post(
            "/api/mpesa/stkpush/",
            {
                "purpose": "subscription",
                "phone": "0711111111",
                "idempotency_key": "test-key-123",
            },
            format="json",
        )

        self.assertEqual(response1.status_code, 200)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(mock_lipa.call_count, 1)

        # Second request with same idempotency key (retry)
        response2 = self.client.post(
            "/api/mpesa/stkpush/",
            {
                "purpose": "subscription",
                "phone": "0711111111",
                "idempotency_key": "test-key-123",
            },
            format="json",
        )

        self.assertEqual(response2.status_code, 200)
        # Should not call lipa_na_mpesa_online again due to idempotency reuse
        self.assertEqual(mock_lipa.call_count, 1)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertIn("idempotent retry", response2.data.get("message", ""))

    @patch("mpesa.views.lipa_na_mpesa_online")
    def test_stk_push_timeout_error(self, mock_lipa):
        mock_lipa.side_effect = Timeout("Connection timed out")

        response = self.client.post(
            "/api/mpesa/stkpush/",
            {"purpose": "subscription", "phone": "0711111111"},
            format="json",
        )

        self.assertEqual(response.status_code, 500)
        self.assertIn("error", response.data)

    def test_stk_push_missing_fields(self):
        response = self.client.post(
            "/api/mpesa/stkpush/", {"purpose": "subscription"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_stk_push_invalid_purpose(self):
        response = self.client.post(
            "/api/mpesa/stkpush/",
            {"purpose": "invalid_purpose", "phone": "0711111111"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_callback_success_subscription(self):
        payment = Payment.objects.create(
            user=self.user,
            phone="0711111111",
            amount=200,
            merchant_request_id="mocked_id",
            checkout_request_id="mocked_checkout",
            status="Pending",
            purpose="subscription",
        )
        MpesaTransaction.objects.create(
            payment=payment,
            merchant_request_id="mocked_id",
            checkout_request_id="mocked_checkout",
        )

        data = {
            "Body": {
                "stkCallback": {
                    "MerchantRequestID": "mocked_id",
                    "CheckoutRequestID": "mocked_checkout",
                    "ResultCode": 0,
                    "ResultDesc": "Success",
                    "CallbackMetadata": {
                        "Item": [
                            {"Name": "Amount", "Value": 200},
                            {"Name": "MpesaReceiptNumber", "Value": "ABC123XYZ"},
                        ]
                    },
                }
            }
        }

        # First callback delivery
        response = self.client.post("/api/mpesa/callback/", data, format="json")
        self.assertEqual(response.status_code, 200)

        payment.refresh_from_db()
        self.user.refresh_from_db()

        self.assertEqual(payment.status, "Completed")
        self.assertTrue(self.user.is_subscribed)

        # Replayed callback delivery (idempotency test)
        response2 = self.client.post("/api/mpesa/callback/", data, format="json")
        self.assertEqual(response2.status_code, 200)
        self.assertEqual(payment.status, "Completed")

    def test_callback_failure(self):
        payment = Payment.objects.create(
            user=self.user,
            phone="0711111111",
            amount=200,
            merchant_request_id="mocked_id_fail",
            checkout_request_id="mocked_checkout_fail",
            status="Pending",
            purpose="subscription",
        )
        MpesaTransaction.objects.create(
            payment=payment,
            merchant_request_id="mocked_id_fail",
            checkout_request_id="mocked_checkout_fail",
        )

        data = {
            "Body": {
                "stkCallback": {
                    "MerchantRequestID": "mocked_id_fail",
                    "CheckoutRequestID": "mocked_checkout_fail",
                    "ResultCode": 1,
                    "ResultDesc": "Insufficient Funds",
                }
            }
        }

        response = self.client.post("/api/mpesa/callback/", data, format="json")
        self.assertEqual(response.status_code, 200)

        payment.refresh_from_db()
        self.assertEqual(payment.status, "Failed")
        self.assertEqual(payment.description, "Insufficient Funds")
