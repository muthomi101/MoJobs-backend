from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status


class AjiriNowTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_health_check(self):
        response = self.client.get("/health/")
        self.assertIn(
            response.status_code,
            [status.HTTP_200_OK, status.HTTP_503_SERVICE_UNAVAILABLE],
        )
        self.assertIn("status", response.data)
        self.assertIn("env", response.data)
        self.assertIn("server", response.data)
        self.assertIn("db", response.data)

    def test_swagger_ui_endpoint(self):
        response = self.client.get("/swagger/")
        self.assertIn(
            response.status_code,
            [status.HTTP_200_OK, status.HTTP_301_MOVED_PERMANENTLY],
        )

    def test_redoc_endpoint(self):
        response = self.client.get("/redoc/")
        self.assertIn(
            response.status_code,
            [status.HTTP_200_OK, status.HTTP_301_MOVED_PERMANENTLY],
        )
