"""Correlation ID middleware.

Adopts a well-formed inbound ``X-Correlation-ID`` or generates one, binds it to the
logging context for the duration of the request, and echoes it on the response.

This is written as raw ASGI middleware rather than a ``BaseHTTPMiddleware`` subclass on
purpose. ``BaseHTTPMiddleware`` runs the downstream application in a separate task, and a
``ContextVar`` set in its ``dispatch`` method does not reach the endpoint — which would
silently strip the correlation ID from every log line the handler emits.
"""

from __future__ import annotations

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from edith.core.correlation import (
    CORRELATION_ID_HEADER,
    bind_correlation_id,
    normalize_correlation_id,
    reset_correlation_id,
)


class CorrelationIdMiddleware:
    """Bind a correlation ID to the request context and return it to the client."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        inbound = Headers(scope=scope).get(CORRELATION_ID_HEADER)
        correlation_id = normalize_correlation_id(inbound)
        token = bind_correlation_id(correlation_id)

        async def send_with_correlation_header(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)[CORRELATION_ID_HEADER] = correlation_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_correlation_header)
        except Exception:
            # Deliberately not reset here. Starlette's outermost error handler runs after
            # this frame unwinds and needs the correlation ID for the error envelope.
            # Each request runs in its own task with its own context, so leaving the value
            # bound cannot leak into another request.
            raise
        else:
            reset_correlation_id(token)
