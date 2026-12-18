"""Exception handlers producing one uniform error envelope.

Clients parse errors once. Every failure, whether it came from request validation, a
domain rule, a routing miss or an unhandled bug, is rendered as::

    {"error": {"code", "message", "correlation_id", "details"}}

Unexpected exceptions are logged with a traceback and returned as ``internal_error`` with
no internal detail in the body. The correlation ID is the bridge: a user can quote it and
an operator can find the traceback.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from apps.api.app.core.logging import get_logger
from edith.core.correlation import CORRELATION_ID_HEADER, get_correlation_id
from edith.core.errors import EdithError, ErrorCode

logger = get_logger(__name__)

# Starlette raises bare HTTPExceptions for routing and method failures. Mapping the ones
# clients actually encounter keeps those responses in the same envelope as everything else.
_STATUS_TO_CODE: dict[int, ErrorCode] = {
    401: ErrorCode.AUTHENTICATION_REQUIRED,
    403: ErrorCode.PERMISSION_DENIED,
    404: ErrorCode.RESOURCE_NOT_FOUND,
    405: ErrorCode.VALIDATION_ERROR,
    409: ErrorCode.CONFLICT,
    422: ErrorCode.VALIDATION_ERROR,
    429: ErrorCode.RATE_LIMITED,
    503: ErrorCode.DEPENDENCY_UNAVAILABLE,
}


def _envelope(
    code: ErrorCode,
    message: str,
    *,
    details: dict[str, object] | None = None,
) -> dict[str, object]:
    return {
        "error": {
            "code": code.value,
            "message": message,
            "correlation_id": get_correlation_id(),
            "details": details or {},
        }
    }


def _headers(extra: dict[str, str] | None = None) -> dict[str, str] | None:
    """Build response headers carrying the correlation ID.

    The middleware already stamps this header on normal responses. Error responses need it
    stamped here as well: Starlette's error middleware is the outermost layer, so a
    response it produces for an unhandled exception never passes back through the
    correlation middleware's send wrapper. Setting it in both places means every response
    carries the header regardless of which layer produced it.
    """
    correlation_id = get_correlation_id()
    headers = dict(extra or {})
    if correlation_id is not None:
        headers[CORRELATION_ID_HEADER] = correlation_id
    return headers or None


async def handle_edith_error(_request: Request, exc: Exception) -> JSONResponse:
    """Render an anticipated domain failure."""
    assert isinstance(exc, EdithError)
    logger.info(
        "request.failed",
        error_code=exc.code.value,
        status_code=exc.http_status,
        reason=exc.message,
    )
    return JSONResponse(
        status_code=exc.http_status,
        content=exc.to_payload(get_correlation_id()),
        headers=_headers(),
    )


async def handle_validation_error(_request: Request, exc: Exception) -> JSONResponse:
    """Render a request that failed schema validation.

    Pydantic's raw error list is reshaped into a stable, JSON-safe structure. The raw
    payload can contain arbitrary submitted values, which must not be echoed verbatim.
    """
    assert isinstance(exc, RequestValidationError)
    fields = [
        {
            "location": ".".join(str(part) for part in error.get("loc", ())),
            "message": error.get("msg", "Invalid value"),
            "type": error.get("type", "unknown"),
        }
        for error in exc.errors()
    ]
    logger.info("request.validation_failed", field_count=len(fields))
    return JSONResponse(
        status_code=422,
        content=_envelope(
            ErrorCode.VALIDATION_ERROR,
            "Request validation failed",
            details={"fields": fields},
        ),
        headers=_headers(),
    )


async def handle_http_exception(_request: Request, exc: Exception) -> JSONResponse:
    """Render a Starlette ``HTTPException`` in the EDITH envelope."""
    assert isinstance(exc, StarletteHTTPException)
    code = _STATUS_TO_CODE.get(exc.status_code, ErrorCode.INTERNAL_ERROR)
    message = exc.detail if isinstance(exc.detail, str) else code.value.replace("_", " ")
    return JSONResponse(
        status_code=exc.status_code,
        content=_envelope(code, message),
        headers=_headers(getattr(exc, "headers", None)),
    )


async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
    """Render an unhandled exception.

    The traceback goes to the logs, never to the client: exception text routinely contains
    connection strings, SQL and file paths.
    """
    logger.exception("request.unhandled_exception", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content=_envelope(ErrorCode.INTERNAL_ERROR, "An unexpected error occurred"),
        headers=_headers(),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach every handler to ``app``."""
    app.add_exception_handler(EdithError, handle_edith_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(Exception, handle_unexpected_error)
