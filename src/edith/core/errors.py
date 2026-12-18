"""The EDITH error hierarchy.

Every failure a client can observe is represented here with a stable machine-readable
code. Clients branch on :class:`ErrorCode`, never on the human-readable message, so
messages can be reworded without breaking consumers.

The hierarchy also owns the mapping from error to HTTP status. Keeping that here rather
than in the HTTP layer means workers and the desktop agent classify failures the same way
the API does.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any


class ErrorCode(StrEnum):
    """Stable, machine-readable failure codes exposed to clients."""

    VALIDATION_ERROR = "validation_error"
    AUTHENTICATION_REQUIRED = "authentication_required"
    PERMISSION_DENIED = "permission_denied"
    RESOURCE_NOT_FOUND = "resource_not_found"
    CONFLICT = "conflict"
    RATE_LIMITED = "rate_limited"
    DEPENDENCY_UNAVAILABLE = "dependency_unavailable"
    INTERNAL_ERROR = "internal_error"


class EdithError(Exception):
    """Base class for every expected EDITH failure.

    An ``EdithError`` is a failure the system anticipated: bad input, a missing resource, a
    dependency that is down. Anything that escapes as a bare :class:`Exception` is a bug and
    is reported as :attr:`ErrorCode.INTERNAL_ERROR` with no internal detail leaked.

    ``details`` is included verbatim in the response body, so it must never carry secrets,
    credentials, connection strings or stack traces.
    """

    code: ErrorCode = ErrorCode.INTERNAL_ERROR
    http_status: int = 500
    default_message: str = "An unexpected error occurred"

    def __init__(
        self,
        message: str | None = None,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.details: dict[str, Any] = details or {}
        super().__init__(self.message)

    def to_payload(self, correlation_id: str | None = None) -> dict[str, Any]:
        """Render the public error envelope.

        The shape is fixed across the whole API so a client writes one error parser.
        """
        return {
            "error": {
                "code": self.code.value,
                "message": self.message,
                "correlation_id": correlation_id,
                "details": self.details,
            }
        }


class ValidationError(EdithError):
    """Input failed schema or business-rule validation."""

    code = ErrorCode.VALIDATION_ERROR
    http_status = 422
    default_message = "Request validation failed"


class AuthenticationRequiredError(EdithError):
    """Credentials are missing, malformed or expired."""

    code = ErrorCode.AUTHENTICATION_REQUIRED
    http_status = 401
    default_message = "Authentication is required"


class PermissionDeniedError(EdithError):
    """The caller is authenticated but not authorized for this action.

    Not for cross-tenant access: a resource owned by another tenant must raise
    :class:`ResourceNotFoundError`, because confirming that it exists is itself a leak.
    """

    code = ErrorCode.PERMISSION_DENIED
    http_status = 403
    default_message = "You do not have permission to perform this action"


class ResourceNotFoundError(EdithError):
    """The resource does not exist, or is not visible to the caller's tenant."""

    code = ErrorCode.RESOURCE_NOT_FOUND
    http_status = 404
    default_message = "The requested resource was not found"


class ConflictError(EdithError):
    """The request conflicts with current state, such as an illegal state transition."""

    code = ErrorCode.CONFLICT
    http_status = 409
    default_message = "The request conflicts with the current state of the resource"


class RateLimitedError(EdithError):
    """The caller exceeded an allowed request or cost quota."""

    code = ErrorCode.RATE_LIMITED
    http_status = 429
    default_message = "Rate limit exceeded"


class DependencyUnavailableError(EdithError):
    """A required downstream dependency is unreachable or timed out.

    ``dependency`` names the subsystem (``postgresql``, ``redis``) rather than a host or
    connection string, so the response never exposes topology.
    """

    code = ErrorCode.DEPENDENCY_UNAVAILABLE
    http_status = 503
    default_message = "A required dependency is unavailable"

    def __init__(
        self,
        dependency: str,
        message: str | None = None,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.dependency = dependency
        merged = {"dependency": dependency, **(details or {})}
        super().__init__(message or f"Dependency unavailable: {dependency}", details=merged)
