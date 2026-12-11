from django.http import JsonResponse
from rest_framework import status as http_status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


class Conflict(APIException):
    status_code = http_status.HTTP_409_CONFLICT
    default_detail = "Ресурс ще не готовий."
    default_code = "conflict"


class ExternalServiceError(APIException):
    """Базовий клас помилок зовнішнього сервісу."""
    status_code = http_status.HTTP_502_BAD_GATEWAY
    default_detail = "Зовнішній сервіс повернув некоректну відповідь."
    default_code = "external_service_error"


class ExternalServiceUnavailable(ExternalServiceError):
    status_code = http_status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Зовнішній сервіс тимчасово недоступний."
    default_code = "external_service_unavailable"


class ExternalServiceTimeout(ExternalServiceError):
    status_code = http_status.HTTP_504_GATEWAY_TIMEOUT
    default_detail = "Зовнішній сервіс не відповів вчасно."
    default_code = "external_service_timeout"


def problem_detail_exception_handler(exc, context):
    """Повертає RFC 7807 Problem Details без повторного рендерингу DRF.

    DRF Response може повторно призначити Content-Type під час render().
    Django JsonResponse фіксує application/problem+json і не проходить
    через renderer negotiation DRF. Атрибут data зберігаємо для сумісності
    з наявними API-тестами, які перевіряють response.data.
    """
    drf_response = exception_handler(exc, context)
    if drf_response is None:
        return None

    status_code = drf_response.status_code
    titles = {
        400: "Bad Request",
        401: "Unauthorized",
        403: "Forbidden",
        404: "Not Found",
        405: "Method Not Allowed",
        406: "Not Acceptable",
        409: "Conflict",
        415: "Unsupported Media Type",
        429: "Too Many Requests",
        500: "Internal Server Error",
        502: "Bad Gateway",
        503: "Service Unavailable",
        504: "Gateway Timeout",
    }

    detail = drf_response.data
    if isinstance(detail, dict) and "detail" in detail:
        detail_text = str(detail["detail"])
        errors = None
    else:
        detail_text = (
            "The request contains invalid data."
            if status_code == 400
            else titles.get(status_code, "Request failed")
        )
        errors = detail

    payload = {
        "type": f"https://httpstatuses.com/{status_code}",
        "title": titles.get(status_code, "Request failed"),
        "status": status_code,
        "detail": detail_text,
    }
    if errors is not None:
        payload["errors"] = errors

    response = JsonResponse(
        payload,
        status=status_code,
        json_dumps_params={"ensure_ascii": False},
        content_type="application/problem+json",
    )
    # Зберігаємо додаткові заголовки DRF, зокрема WWW-Authenticate.
    for name, value in drf_response.items():
        if name.lower() != "content-type":
            response[name] = value
    response.data = payload
    return response
