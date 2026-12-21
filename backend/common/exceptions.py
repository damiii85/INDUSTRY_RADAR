from django.http import JsonResponse
from rest_framework.views import exception_handler as drf_exception_handler


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None
    codes = {
        400: "validation_error", 401: "authentication_required",
        403: "permission_denied", 404: "not_found",
        405: "method_not_allowed", 415: "unsupported_media_type",
        409: "nickname_change_locked",
        429: "rate_limited",
    }
    data = response.data
    detail = data.get("detail") if isinstance(data, dict) else None
    response.data = {"error": {
        "code": getattr(exc, "error_code", None) or codes.get(
            response.status_code, "request_failed"
        ),
        "message": str(detail) if detail else "요청 값을 확인해 주세요.",
        "fields": {} if detail else data,
    }}
    return response


def csrf_failure(request, reason=""):
    return JsonResponse({"error": {
        "code": "csrf_failed", "message": "보안 토큰을 갱신한 뒤 다시 시도해 주세요.",
        "fields": {},
    }}, status=403)
