from rest_framework import status
from rest_framework.response import Response


def success_response(
    data=None,
    message="Data retrieved successfully.",
    meta=None,
    status_code=status.HTTP_200_OK,
):
    payload = {
        "success": True,
        "message": message,
        "data": {} if data is None else data,
        "meta": meta or {},
    }
    return Response(payload, status=status_code)


def error_response(
    message="Request failed.",
    errors=None,
    status_code=status.HTTP_400_BAD_REQUEST,
):
    payload = {
        "success": False,
        "message": message,
        "errors": errors or {},
    }
    return Response(payload, status=status_code)
