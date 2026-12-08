from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from accounts.models import User
from payments.models import Payment
from ads.models import Ad
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch


class AdsTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            phone_number="0700111222",
            name="Ad Poster",
            id_number="11112222",
            password="adpass123",
            role="advertiser"
        )
        token = self.client.post("/api/accounts/login/", {
            "phone_number": "0700111222",
            "password": "adpass123"
        }).data["token"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    @patch("cloudinary.uploader.upload_resource", return_value="test_public_id")
    def test_post_ad_success(self, mock_upload):
        image = SimpleUploadedFile("ad.jpg", b"file_content", content_type="image/jpeg")
        response = self.client.post("/api/ads/", {
            "title": "Test Ad",
            "description": "Test description",
            "image": image
        }, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        ad = Ad.objects.last()
        self.assertEqual(ad.title, "Test Ad")
        self.assertFalse(ad.is_active)

    def test_activate_ad_after_payment(self):
        ad = Ad.objects.create(
            client=self.user,
            title="Pending Ad",
            description="Awaiting payment",
            image="ads/test.jpg",
            is_active=False
        )

        payment = Payment.objects.create(
            user=self.user,
            amount=500,
            purpose="post_ad",
            status="Completed"
        )

        ad.payment = payment
        ad.activate()

        ad.refresh_from_db()
        self.assertTrue(ad.is_active)
        self.assertIsNotNone(ad.expires_at)

    def test_ad_auto_expiry(self):
        ad = Ad.objects.create(
            client=self.user,
            title="Old Ad",
            description="Should expire",
            image="ads/test.jpg",
            is_active=True,
            expires_at=timezone.now() - timedelta(days=1)
        )
        ad.refresh_from_db()
        self.assertFalse(ad.is_active)

    def test_my_ads_view(self):
        Ad.objects.create(
            client=self.user,
            title="My Ad",
            description="User ad",
            image="ads/test.jpg",
            is_active=True
        )
        response = self.client.get("/api/ads/mine/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
