from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from django.urls import reverse
from accounts.models import User
from jobs.models import Job
from payments.models import Payment
from datetime import timedelta
from django.utils import timezone


class JobsTestCase(TestCase):
    def setUp(self):
        self.api_client = APIClient()
        self.client_user = User.objects.create_user(
            phone_number="0712345678",
            name="Client",
            id_number="12345678",
            password="testpass123",
            role="client",
        )
        self.other_client = User.objects.create_user(
            phone_number="0723456789",
            name="Other Client",
            id_number="87654321",
            password="testpass123",
            role="client",
        )
        self.fundi_no_sub = User.objects.create_user(
            phone_number="0734567890",
            name="Fundi Unsub",
            id_number="11223344",
            password="testpass123",
            role="fundi",
        )
        self.fundi_no_sub.subscription_end = None
        self.fundi_no_sub.trial_ends = timezone.now() - timedelta(days=1)
        self.fundi_no_sub.save()
        self.fundi_sub = User.objects.create_user(
            phone_number="0745678901",
            name="Fundi Sub",
            id_number="44332211",
            password="testpass123",
            role="fundi",
            subscription_end=timezone.now() + timedelta(days=30),
        )

    def test_post_job_without_payment(self):
        self.api_client.force_authenticate(user=self.client_user)
        job_data = {
            "title": "Test Job",
            "description": "Test description",
            "location": "Nairobi",
        }
        response = self.api_client.post("/api/jobs/", job_data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        job = Job.objects.first()
        self.assertFalse(job.is_active)

    def test_activate_job_after_payment(self):
        job = Job.objects.create(
            client=self.client_user,
            title="Test Job",
            description="Some work",
            location="Nairobi",
            is_active=False,
        )

        payment = Payment.objects.create(
            user=self.client_user, amount=100, purpose="post_job", status="Completed"
        )

        job.payment = payment
        job.activate()

        refreshed_job = Job.objects.get(id=job.id)
        self.assertTrue(refreshed_job.is_active)
        self.assertIsNotNone(refreshed_job.expires_at)

    def test_job_list_authenticated_user(self):
        self.api_client.force_authenticate(user=self.client_user)
        Job.objects.create(
            client=self.client_user,
            title="Another Job",
            description="Fix something",
            location="Mombasa",
            is_active=True,
        )

        response = self.api_client.get("/api/jobs/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_fundi_without_subscription_cannot_view_jobs(self):
        self.api_client.force_authenticate(user=self.fundi_no_sub)
        response = self.api_client.get("/api/jobs/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_fundi_with_subscription_can_view_active_jobs(self):
        self.api_client.force_authenticate(user=self.client_user)
        Job.objects.create(
            client=self.client_user,
            title="Active Job",
            description="Active description",
            location="Nairobi",
            is_active=True,
        )
        self.api_client.force_authenticate(user=self.fundi_sub)
        response = self.api_client.get("/api/jobs/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_my_jobs_list(self):
        self.api_client.force_authenticate(user=self.client_user)
        Job.objects.create(
            client=self.client_user,
            title="My Job",
            description="Mine",
            location="Nairobi",
            is_active=False,
        )
        Job.objects.create(
            client=self.other_client,
            title="Other Job",
            description="Theirs",
            location="Mombasa",
            is_active=False,
        )

        response = self.api_client.get("/api/jobs/mine/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title"], "My Job")

    def test_update_and_delete_job_ownership(self):
        job = Job.objects.create(
            client=self.client_user,
            title="Original Job",
            description="Desc",
            location="Nairobi",
            is_active=False,
        )

        # Other client tries to update
        self.api_client.force_authenticate(user=self.other_client)
        response = self.api_client.patch(
            f"/api/jobs/{job.id}/", {"title": "Hacked Title"}
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        # Owner tries to update
        self.api_client.force_authenticate(user=self.client_user)
        response = self.api_client.patch(
            f"/api/jobs/{job.id}/", {"title": "Updated Title"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        job.refresh_from_db()
        self.assertEqual(job.title, "Updated Title")

        # Other client tries to delete
        self.api_client.force_authenticate(user=self.other_client)
        response = self.api_client.delete(f"/api/jobs/{job.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        # Owner tries to delete
        self.api_client.force_authenticate(user=self.client_user)
        response = self.api_client.delete(f"/api/jobs/{job.id}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Job.objects.count(), 0)
