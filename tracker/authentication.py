import jwt
from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from .models import AuthToken, User


class JWTAuthentication(BaseAuthentication):
    """Перевіряє підпис, строк дії, тип та відкликання access JWT."""

    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header:
            return None
        if header[0].lower() != b"bearer" or len(header) != 2:
            raise AuthenticationFailed("Використовуйте заголовок Authorization: Bearer <token>.")
        try:
            payload = jwt.decode(header[1], settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
            if payload.get("type") != "access":
                raise AuthenticationFailed("Потрібен access token.")
            token_record = AuthToken.objects.select_related("user").get(
                jti=payload["jti"], token_type=AuthToken.TokenType.ACCESS,
                revoked_at__isnull=True, expires_at__gt=timezone.now()
            )
            if str(token_record.user_id) != str(payload["user_id"]):
                raise AuthenticationFailed("Токен не відповідає користувачу.")
            return token_record.user, None
        except AuthToken.DoesNotExist:
            raise AuthenticationFailed("Токен відкликано або він не існує.")
        except (jwt.InvalidTokenError, KeyError, TypeError):
            raise AuthenticationFailed("Недійсний або прострочений JWT.")

    def authenticate_header(self, request):
        return "Bearer"
