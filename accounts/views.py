from rest_framework import generics, permissions, serializers, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate
from django.contrib.auth.hashers import make_password
from django.shortcuts import get_object_or_404
from .models import User, FundiProfile, ClientProfile
from .serializers import UserSerializer, FundiProfileSerializer, SellerProfileSerializer
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema

_ERROR_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={"error": openapi.Schema(type=openapi.TYPE_STRING)},
)
# DRF serializer.errors shape: {field_name: [error, ...]} (not {"error": ...})
_VALIDATION_ERROR_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    additional_properties=openapi.Schema(
        type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)
    ),
)
_MESSAGE_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={"message": openapi.Schema(type=openapi.TYPE_STRING)},
)
_TOKEN_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={"token": openapi.Schema(type=openapi.TYPE_STRING)},
)
_LOGIN_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "phone_number": openapi.Schema(type=openapi.TYPE_STRING),
        "password": openapi.Schema(type=openapi.TYPE_STRING, format="password"),
    },
    required=["phone_number", "password"],
)
_RESET_PASSWORD_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "phone_number": openapi.Schema(type=openapi.TYPE_STRING),
        "id_number": openapi.Schema(type=openapi.TYPE_STRING),
        "new_password": openapi.Schema(type=openapi.TYPE_STRING, format="password"),
    },
    required=["phone_number", "id_number", "new_password"],
)
_PUBLIC_FUNDI_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "id": openapi.Schema(type=openapi.TYPE_INTEGER),
        "name": openapi.Schema(type=openapi.TYPE_STRING),
        "skills": openapi.Schema(type=openapi.TYPE_STRING),
        "location": openapi.Schema(type=openapi.TYPE_STRING),
        "rate_note": openapi.Schema(type=openapi.TYPE_STRING),
        "is_available": openapi.Schema(type=openapi.TYPE_BOOLEAN),
        "phone_number": openapi.Schema(type=openapi.TYPE_STRING),
    },
)


# --------------------------
# User Registration / Login
# --------------------------
class RegisterView(APIView):
    @swagger_auto_schema(
        tags=["Accounts"],
        request_body=UserSerializer,
        responses={201: UserSerializer, 400: _VALIDATION_ERROR_SCHEMA},
    )
    def post(self, request):
        serializer = UserSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    @swagger_auto_schema(
        tags=["Accounts"],
        request_body=_LOGIN_SCHEMA,
        responses={200: _TOKEN_SCHEMA, 400: _ERROR_SCHEMA},
    )
    def post(self, request):
        phone = request.data.get("phone_number")
        password = request.data.get("password")

        user = authenticate(request, phone_number=phone, password=password)
        if user:
            token, _ = Token.objects.get_or_create(user=user)
            return Response({"token": token.key})
        return Response({"error": "Invalid credentials"}, status=400)


# --------------------------
# Fundi CRUD
# --------------------------
class FundiProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @swagger_auto_schema(
        tags=["Accounts"], responses={200: FundiProfileSerializer, 403: _ERROR_SCHEMA}
    )
    def get(self, request):
        if request.user.role != "fundi":
            return Response({"error": "Not authorized"}, status=403)

        profile = request.user.fundi_profile
        serializer = FundiProfileSerializer(profile)
        return Response(serializer.data)

    @swagger_auto_schema(
        tags=["Accounts"],
        request_body=FundiProfileSerializer,
        responses={
            200: FundiProfileSerializer,
            400: _VALIDATION_ERROR_SCHEMA,
            403: _ERROR_SCHEMA,
        },
    )
    def put(self, request):
        if request.user.role != "fundi":
            return Response({"error": "Not authorized"}, status=403)

        profile = request.user.fundi_profile
        serializer = FundiProfileSerializer(profile, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)


class FundiDeleteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @swagger_auto_schema(
        tags=["Accounts"],
        responses={
            204: openapi.Response(description="Account deleted"),
            403: _ERROR_SCHEMA,
        },
    )
    def delete(self, request):
        if request.user.role != "fundi":
            return Response({"error": "Not authorized"}, status=403)
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# --------------------------
# Seller CRUD
# --------------------------
class SellerProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @swagger_auto_schema(
        tags=["Accounts"], responses={200: SellerProfileSerializer, 403: _ERROR_SCHEMA}
    )
    def get(self, request):
        if request.user.role != "seller":
            return Response({"error": "Not a seller"}, status=403)
        profile = request.user.seller_profile
        serializer = SellerProfileSerializer(profile)
        return Response(serializer.data)

    @swagger_auto_schema(
        tags=["Accounts"],
        request_body=SellerProfileSerializer,
        responses={
            200: SellerProfileSerializer,
            400: _VALIDATION_ERROR_SCHEMA,
            403: _ERROR_SCHEMA,
        },
    )
    def put(self, request):
        if request.user.role != "seller":
            return Response({"error": "Not a seller"}, status=403)
        profile = request.user.seller_profile
        serializer = SellerProfileSerializer(profile, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)


class SellerDeleteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @swagger_auto_schema(
        tags=["Accounts"],
        responses={
            204: openapi.Response(description="Seller account deleted"),
            403: _ERROR_SCHEMA,
        },
    )
    def delete(self, request):
        if request.user.role != "seller":
            return Response({"error": "Not a seller"}, status=403)
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# --------------------------
# Client CRUD
# --------------------------
class ClientRegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.AllowAny]


class ClientLoginView(APIView):
    permission_classes = [permissions.AllowAny]

    @swagger_auto_schema(
        tags=["Accounts"],
        request_body=_LOGIN_SCHEMA,
        responses={200: _TOKEN_SCHEMA, 401: _ERROR_SCHEMA},
    )
    def post(self, request):
        phone_number = request.data.get("phone_number")
        password = request.data.get("password")
        user = User.objects.filter(phone_number=phone_number, role="client").first()
        if user and user.check_password(password):
            token, _ = Token.objects.get_or_create(user=user)
            return Response({"token": token.key})
        return Response({"error": "Invalid credentials"}, status=401)


class ClientListView(generics.ListAPIView):
    queryset = User.objects.filter(role="client")
    serializer_class = UserSerializer
    permission_classes = [permissions.AllowAny]


class ClientMeView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


# --------------------------
# Reset Passwords
# --------------------------
class FundiResetPasswordView(APIView):
    @swagger_auto_schema(
        tags=["Accounts"],
        request_body=_RESET_PASSWORD_SCHEMA,
        responses={200: _MESSAGE_SCHEMA, 400: _ERROR_SCHEMA},
    )
    def post(self, request):
        phone = request.data.get("phone_number")
        id_number = request.data.get("id_number")
        new_password = request.data.get("new_password")
        if not (phone and id_number and new_password):
            return Response({"error": "All fields are required"}, status=400)
        try:
            user = User.objects.get(
                phone_number=phone, id_number=id_number, role="fundi"
            )
            user.password = make_password(new_password)
            user.save()
            return Response({"message": "Password reset successful"}, status=200)
        except User.DoesNotExist:
            return Response({"error": "Invalid phone number or ID number"}, status=400)


class ClientResetPasswordView(APIView):
    @swagger_auto_schema(
        tags=["Accounts"],
        request_body=_RESET_PASSWORD_SCHEMA,
        responses={200: _MESSAGE_SCHEMA, 400: _ERROR_SCHEMA},
    )
    def post(self, request):
        phone = request.data.get("phone_number")
        id_number = request.data.get("id_number")
        new_password = request.data.get("new_password")
        if not (phone and id_number and new_password):
            return Response({"error": "All fields are required"}, status=400)
        try:
            user = User.objects.get(
                phone_number=phone, id_number=id_number, role="client"
            )
            user.password = make_password(new_password)
            user.save()
            return Response({"message": "Password reset successful"}, status=200)
        except User.DoesNotExist:
            return Response({"error": "Invalid phone number or ID number"}, status=400)


# --------------------------
# Public Fundi list/detail
# --------------------------
class FundiPublicList(APIView):
    @swagger_auto_schema(
        tags=["Accounts"],
        responses={
            200: openapi.Schema(type=openapi.TYPE_ARRAY, items=_PUBLIC_FUNDI_SCHEMA)
        },
    )
    def get(self, request):
        profiles = FundiProfile.objects.select_related("user").filter(
            user__role="fundi"
        )
        visible_fundis = [
            p for p in profiles if p.user.is_on_trial or p.user.is_subscribed
        ]
        data = []
        for p in visible_fundis:
            data.append(
                {
                    "id": p.user.id,
                    "name": p.user.name,
                    "skills": p.skills,
                    "location": p.location,
                    "rate_note": p.rate_note,
                    "is_available": p.is_available,
                    "phone_number": p.user.phone_number if p.show_contact else None,
                }
            )
        return Response(data)


class FundiPublicDetail(APIView):
    @swagger_auto_schema(
        tags=["Accounts"], responses={200: _PUBLIC_FUNDI_SCHEMA, 404: _ERROR_SCHEMA}
    )
    def get(self, request, pk):
        user = get_object_or_404(User, id=pk, role="fundi")
        profile = user.fundi_profile
        return Response(
            {
                "id": user.id,
                "name": user.name,
                "skills": profile.skills,
                "location": profile.location,
                "rate_note": profile.rate_note,
                "is_available": profile.is_available,
                "phone_number": user.phone_number if profile.show_contact else None,
            }
        )
