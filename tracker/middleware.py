from django.conf import settings
from django.http import HttpResponse
from django.utils.cache import patch_vary_headers


class CORSMiddleware:
    """Мінімальна CORS allowlist middleware для REST API."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        allowed = origin and origin in getattr(settings, "CORS_ALLOWED_ORIGINS", [])
        if request.method == "OPTIONS" and request.headers.get("Access-Control-Request-Method"):
            response = HttpResponse(status=204) if allowed else HttpResponse(status=403)
        else:
            response = self.get_response(request)

        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Methods"] = ", ".join(settings.CORS_ALLOW_METHODS)
            response["Access-Control-Allow-Headers"] = ", ".join(settings.CORS_ALLOW_HEADERS)
            response["Access-Control-Max-Age"] = "600"
            patch_vary_headers(response, ["Origin"])
        return response
