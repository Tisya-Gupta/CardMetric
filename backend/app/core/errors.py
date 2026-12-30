from typing import Any


class DomainError(Exception):
    """An expected failure with a stable code that the web app can translate."""

    status = 400
    code = "BAD_REQUEST"
    title = "The request could not be processed"

    def __init__(
        self,
        detail: str | None = None,
        *,
        code: str | None = None,
        errors: list[dict[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.detail = detail or self.title
        self.code = code or self.code
        self.errors = errors
        self.headers = headers
        super().__init__(self.detail)


class Unauthenticated(DomainError):
    status, code, title = 401, "UNAUTHENTICATED", "Please log in"


class Forbidden(DomainError):
    status, code, title = 403, "FORBIDDEN", "You do not have permission to do this"


class NotFound(DomainError):
    status, code, title = 404, "NOT_FOUND", "Not found"


class Conflict(DomainError):
    status, code, title = 409, "CONFLICT", "This conflicts with existing data"


class PayloadTooLarge(DomainError):
    status, code, title = 413, "PAYLOAD_TOO_LARGE", "The file is too large"


class UnsupportedMedia(DomainError):
    status, code, title = 415, "UNSUPPORTED_MEDIA_TYPE", "This file type is not supported"


class ValidationFailed(DomainError):
    status, code, title = 422, "VALIDATION_FAILED", "Some details need attention"


class RateLimited(DomainError):
    status, code, title = 429, "RATE_LIMITED", "Too many attempts. Try again shortly"


class Unavailable(DomainError):
    status, code, title = 503, "UNAVAILABLE", "This service is temporarily unavailable"


def field_error(field: str, message: str) -> ValidationFailed:
    return ValidationFailed(errors=[{"field": field, "message": message}])
