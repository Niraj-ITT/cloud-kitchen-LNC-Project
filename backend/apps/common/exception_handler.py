from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.common.errors import KitchenError


def kitchen_exception_handler(exc, context):
    if isinstance(exc, KitchenError):
        return Response(
            {"error": exc.code, "message": exc.message},
            status=exc.http_status,
        )

    if isinstance(exc, ValidationError):
        return Response(
            {
                "error": "VALIDATION_ERROR",
                "message": "Invalid input.",
                "details": exc.detail,
            },
            status=400,
        )

    return exception_handler(exc, context)
