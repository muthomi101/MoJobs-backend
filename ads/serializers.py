from rest_framework import serializers
from .models import Ad


class AdSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.name", read_only=True)
    image_url = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Ad
        fields = [
            "id",
            "client",
            "client_name",
            "title",
            "description",
            "image",
            "image_url",
            "link",
            "is_active",
            "created_at",
            "expires_at",
        ]
        read_only_fields = ["client", "created_at"]

    def get_image_url(self, obj):
        request = self.context.get("request")
        if obj.image and request:
            url = getattr(obj.image, "url", str(obj.image))
            return request.build_absolute_uri(url).replace("http://", "https://")
        return None
