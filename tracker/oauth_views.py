import secrets
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.core.cache import cache
from django.core import signing
from django.contrib.auth.hashers import make_password
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from drf_spectacular.utils import extend_schema

from .models import User
from .jwt_utils import create_token_pair


class OAuthCallbackSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=4096)
    state = serializers.CharField(max_length=4096)


def _google_configured():
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET and settings.GOOGLE_REDIRECT_URI)


class GoogleAuthorizeView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        if not _google_configured():
            return Response({"detail": "Google OAuth не налаштовано на сервері."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        nonce = secrets.token_urlsafe(32)
        state = signing.dumps({"nonce": nonce}, salt="google-oauth-state")
        cache.set("google-oauth-state:" + state, True, timeout=600)
        params = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "nonce": nonce,
            "prompt": "select_account",
        }
        return Response({"authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)})


class GoogleCallbackView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=OAuthCallbackSerializer, responses={200: serializers.DictField()})
    def get(self, request):
        return self._complete(request.query_params)

    def post(self, request):
        return self._complete(request.data)

    def _complete(self, data):
        serializer = OAuthCallbackSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        if not _google_configured():
            return Response({"detail": "Google OAuth не налаштовано на сервері."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            state_value = serializer.validated_data["state"]
            state_data = signing.loads(state_value, salt="google-oauth-state", max_age=600)
            if not cache.get("google-oauth-state:" + state_value):
                raise AuthenticationFailed("OAuth state уже використано або недійсний.")
            cache.delete("google-oauth-state:" + state_value)
        except signing.BadSignature:
            raise AuthenticationFailed("OAuth state недійсний або застарів.")

        try:
            token_response = requests.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": serializer.validated_data["code"],
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code",
                },
                timeout=(3, 8),
            )
            token_response.raise_for_status()
            token_data = token_response.json()
            id_token = token_data.get("id_token")
            if not id_token:
                raise ValueError("Missing ID token")
            verify_response = requests.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": id_token}, timeout=(3, 8),
            )
            verify_response.raise_for_status()
            claims = verify_response.json()
            if (claims.get("aud") != settings.GOOGLE_CLIENT_ID
                    or claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com")
                    or int(claims.get("exp", 0)) <= int(timezone.now().timestamp())
                    or claims.get("nonce") != state_data["nonce"]
                    or claims.get("email_verified") not in (True, "true", "True")):
                raise AuthenticationFailed("Не вдалося підтвердити обліковий запис Google.")
            email = str(claims["email"]).strip().lower()
            display_name = str(claims.get("name") or email.split("@")[0])[:150]
            if not email:
                raise ValueError("Missing email")
        except AuthenticationFailed:
            raise
        except (requests.RequestException, ValueError, KeyError, TypeError):
            raise AuthenticationFailed("Не вдалося завершити вхід через Google.")

        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            # Створюємо локальний профіль; роль завжди Member, пароль OAuth-користувачу не потрібен.
            user = User.objects.create(email=email, display_name=display_name,
                                       password=make_password(secrets.token_urlsafe(48)))
        return Response({
            "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
            **create_token_pair(user),
        })
