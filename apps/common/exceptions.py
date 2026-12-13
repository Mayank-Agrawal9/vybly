from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler


def _normalize_errors(detail):
    if isinstance(detail, dict):
        normalized = {}
        for key, value in detail.items():
            if isinstance(value, list):
                normalized[key] = [str(v) for v in value]
            elif isinstance(value, dict):
                normalized[key] = _normalize_errors(value)
            else:
                normalized[key] = [str(value)]
        return normalized
    if isinstance(detail, list):
        return {"non_field_errors": [str(item) for item in detail]}
    return {"detail": [str(detail)]}


def custom_exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, "message_dict"):
            exc = ValidationError(exc.message_dict)
        else:
            exc = ValidationError(exc.messages)

    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, ValidationError):
        message = "Validation failed."
    elif isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
        message = "Authentication credentials were not provided or are invalid."
    elif isinstance(exc, PermissionDenied):
        message = str(exc.detail) if getattr(exc, "detail", None) else "You do not have permission to perform this action."
    elif isinstance(exc, Http404):
        message = "Resource not found."
    elif isinstance(exc, Throttled):
        message = "Too many requests. Please try again later."
    else:
        detail = getattr(exc, "detail", None)
        message = str(detail) if isinstance(detail, str) else "Request failed."

    errors = _normalize_errors(response.data)
    return Response(
        {
            "success": False,
            "message": message,
            "errors": errors,
        },
        status=response.status_code,
        headers=getattr(response, "headers", None),
    )
