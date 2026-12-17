from rest_framework import generics, permissions
from django.utils import timezone
from .models import Ad
from .serializers import AdSerializer


class AdListCreateView(generics.ListCreateAPIView):
    """
    GET: List all active ads (automatically deactivating expired ones).
    POST: Create a new ad (inactive until payment).
    """

    queryset = Ad.objects.all()
    serializer_class = AdSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        # Deactivate expired ads efficiently
        Ad.objects.filter(is_active=True, expires_at__lt=timezone.now()).update(
            is_active=False
        )
        return Ad.objects.filter(is_active=True)

    def perform_create(self, serializer):
        serializer.save(client=self.request.user)

    def get_serializer_context(self):
        return {"request": self.request}


class MyAdsView(generics.ListAPIView):
    """
    GET: List ads posted by the authenticated user.
    """

    serializer_class = AdSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Ad.objects.none()
        return Ad.objects.filter(client=self.request.user)

    def get_serializer_context(self):
        return {"request": self.request}


class AdDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET: View a single ad.
    PUT/PATCH/DELETE: Update or delete an ad (only by owner).
    """

    serializer_class = AdSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Ad.objects.none()
        return Ad.objects.filter(client=self.request.user)

    def get_serializer_context(self):
        return {"request": self.request}
