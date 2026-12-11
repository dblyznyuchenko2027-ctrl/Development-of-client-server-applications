import logging
from django.conf import settings
from django.http import JsonResponse

logger = logging.getLogger(__name__)

class RequestSizeLimitMiddleware:
    """Reject oversized bodies before multipart/JSON parsing."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        raw_length = request.META.get("CONTENT_LENGTH")
        if raw_length:
            try:
                if int(raw_length) > settings.DATA_UPLOAD_MAX_MEMORY_SIZE:
                    return JsonResponse({
                        "type": "https://httpstatuses.com/413",
                        "title": "Payload Too Large", "status": 413,
                        "detail": "Розмір запиту перевищує дозволений ліміт."
                    }, status=413, content_type="application/problem+json")
            except (TypeError, ValueError):
                return JsonResponse({"detail": "Некоректний Content-Length."}, status=400)
        return self.get_response(request)

    def process_exception(self, request, exception):
        # Не показуємо клієнту traceback, SQL чи внутрішні повідомлення.
        logger.error("Unhandled request error", exc_info=(type(exception), exception, exception.__traceback__))
        return JsonResponse({
            "type": "https://httpstatuses.com/500",
            "title": "Internal Server Error", "status": 500,
            "detail": "Внутрішня помилка сервера."
        }, status=500, content_type="application/problem+json")
