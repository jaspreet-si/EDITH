"""Access logging middleware.

Emits one structured event per request with its method, path, status and duration. The
correlation ID is attached automatically by the logging pipeline.

What is deliberately absent: request and response bodies, headers, and the query string.
Bodies carry credentials and document content, and query strings routinely carry tokens
and filter values. None of that belongs in a log aggregator.
"""

from __future__ import annotations

import time

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from apps.api.app.core.logging import get_logger

logger = get_logger("edith.api.access")


class AccessLogMiddleware:
    """Log the outcome and duration of every HTTP request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        status_code = 500

        async def send_capturing_status(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_capturing_status)
        except Exception:
            # The status stays 500: the response was never started, and the exception is
            # logged with its traceback by the error handler.
            self._log(scope, status_code, started)
            raise
        else:
            self._log(scope, status_code, started)

    def _log(self, scope: Scope, status_code: int, started: float) -> None:
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            "http.request",
            method=scope.get("method"),
            path=scope.get("path"),
            status_code=status_code,
            duration_ms=duration_ms,
        )
