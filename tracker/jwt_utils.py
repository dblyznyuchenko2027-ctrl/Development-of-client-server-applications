from datetime import timedelta
from uuid import uuid4
import jwt
from django.conf import settings
from django.utils import timezone
from .models import AuthToken


def create_token_pair(user):
    now = timezone.now()
    access_exp = now + timedelta(minutes=settings.JWT_ACCESS_TTL_MINUTES)
    refresh_exp = now + timedelta(days=settings.JWT_REFRESH_TTL_DAYS)
    access_jti, refresh_jti = str(uuid4()), str(uuid4())

    def encode(token_type, jti, expires):
        payload = {
            "user_id": user.pk, "type": token_type, "jti": jti,
            "iat": int(now.timestamp()), "exp": int(expires.timestamp()),
        }
        return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

    AuthToken.objects.bulk_create([
        AuthToken(jti=access_jti, user=user, token_type=AuthToken.TokenType.ACCESS, expires_at=access_exp),
        AuthToken(jti=refresh_jti, user=user, token_type=AuthToken.TokenType.REFRESH, expires_at=refresh_exp),
    ])
    return {
        "access": encode("access", access_jti, access_exp),
        "refresh": encode("refresh", refresh_jti, refresh_exp),
        "token_type": "Bearer",
        "expires_in": int((access_exp - now).total_seconds()),
    }


def decode_refresh_token(raw_token):
    payload = jwt.decode(raw_token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    if payload.get("type") != "refresh":
        raise jwt.InvalidTokenError("Refresh token required")
    record = AuthToken.objects.select_related("user").get(
        jti=payload["jti"], token_type=AuthToken.TokenType.REFRESH,
        revoked_at__isnull=True, expires_at__gt=timezone.now()
    )
    if str(record.user_id) != str(payload["user_id"]):
        raise jwt.InvalidTokenError("User mismatch")
    return payload, record
