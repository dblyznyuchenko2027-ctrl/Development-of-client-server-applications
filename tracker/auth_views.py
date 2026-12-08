
import jwt

from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password
from django.utils import timezone

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework import serializers
from drf_spectacular.utils import extend_schema

from .models import User, AuthToken
from .jwt_utils import create_token_pair, decode_refresh_token
from .authentication import JWTAuthentication


class RegisterRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()
    display_name = serializers.CharField(max_length=150)
    password = serializers.CharField(min_length=8, write_only=True)


class LoginRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class RefreshRequestSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class LogoutRequestSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=RegisterRequestSerializer, responses={201: serializers.DictField()})
    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        display_name = str(request.data.get("display_name", "")).strip()
        password = request.data.get("password", "")

        if not email or not display_name or not isinstance(password, str):
            raise ValidationError(
                "Потрібно вказати email, display_name та password."
            )

        if len(password) < 8:
            raise ValidationError({
                "password": "Пароль має містити щонайменше 8 символів."
            })

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError({
                "email": "Користувач із таким email вже існує."
            })

        user = User.objects.create(
            email=email,
            display_name=display_name,
            password=make_password(password)
        )

        return Response(
            {
                "id": user.id,
                "email": user.email,
                "display_name": user.display_name
            },
            status=status.HTTP_201_CREATED
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=LoginRequestSerializer, responses={200: serializers.DictField()})
    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        password = request.data.get("password", "")

        user = User.objects.filter(email__iexact=email).first()

        if (
            not user
            or not user.password
            or not isinstance(password, str)
            or not check_password(password, user.password)
        ):
            raise AuthenticationFailed(
                "Неправильний email або пароль."
            )

        return Response({
            "user": {
                "id": user.id,
                "email": user.email,
                "display_name": user.display_name
            },
            **create_token_pair(user)
        })


class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = [JWTAuthentication]

    @extend_schema(request=RefreshRequestSerializer, responses={200: serializers.DictField()})
    def post(self, request):
        raw = request.data.get("refresh")

        if not raw:
            raise ValidationError({
                "refresh": "Refresh token обов'язковий."
            })

        try:
            _, record = decode_refresh_token(raw)

            record.revoked_at = timezone.now()
            record.save(update_fields=["revoked_at"])

            tokens = create_token_pair(record.user)

            return Response(tokens)

        except (
            jwt.InvalidTokenError,
            AuthToken.DoesNotExist,
            KeyError,
            TypeError
        ):
            raise AuthenticationFailed(
                "Недійсний, прострочений або відкликаний refresh token."
            )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutRequestSerializer, responses={200: serializers.DictField()})
    def post(self, request):
        raw = request.data.get("refresh")

        if not raw:
            raise ValidationError({
                "refresh": "Передайте refresh token для завершення сеансу."
            })

        try:
            _, refresh_record = decode_refresh_token(raw)

        except (
            jwt.InvalidTokenError,
            AuthToken.DoesNotExist,
            KeyError,
            TypeError
        ):
            raise AuthenticationFailed(
                "Недійсний або відкликаний refresh token."
            )

        if refresh_record.user_id != request.user.id:
            raise AuthenticationFailed(
                "Refresh token належить іншому користувачу."
            )

        now = timezone.now()

        refresh_record.revoked_at = now
        refresh_record.save(update_fields=["revoked_at"])

        auth_header = request.headers.get("Authorization", "")
        raw_access = (
            auth_header.split(" ", 1)[1]
            if auth_header.lower().startswith("bearer ")
            else ""
        )

        try:
            payload = jwt.decode(
                raw_access,
                settings.JWT_SECRET,
                algorithms=[settings.JWT_ALGORITHM]
            )

            AuthToken.objects.filter(
                jti=payload.get("jti"),
                user=request.user,
                revoked_at__isnull=True
            ).update(revoked_at=now)

        except jwt.InvalidTokenError:
            pass

        return Response(
            {
                "detail": "Сесію завершено. Токени відкликано."
            },
            status=status.HTTP_200_OK
        )

