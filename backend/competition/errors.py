"""Domain errors → HTTP. Used as the REST framework exception handler for the whole API."""
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from domain.errors import InvalidState, PendingRuleError, PermissionDenied, RegistrationClosed

from .runtime import CompetitionNotFound

DOMAIN_ERRORS = (
    (CompetitionNotFound, 404, "NOT_FOUND"),
    (PermissionDenied, 403, "PERMISSION_DENIED"),
    (RegistrationClosed, 409, "REGISTRATION_CLOSED"),
    (InvalidState, 409, "INVALID_STATE"),
    (PendingRuleError, 409, "PENDING_RULE"),
    (ValueError, 422, "INVALID_VALUE"),
    (KeyError, 404, "NOT_FOUND"),         # unknown entry, panel, class … in the domain
)


class PayloadTooLarge(APIException):
    status_code = 413
    default_detail = "request body too large"
    default_code = "PAYLOAD_TOO_LARGE"


class Conflict(APIException):
    status_code = 409
    default_detail = "conflict"
    default_code = "CONFLICT"


def exception_handler(exc, context):
    for cls, status, code in DOMAIN_ERRORS:
        if isinstance(exc, cls):
            detail = str(exc.args[0]) if exc.args else code
            return Response({"detail": detail, "code": code}, status=status)
    return drf_exception_handler(exc, context)
