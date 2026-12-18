"""Structured logging configuration.

Every log line is a structured event carrying the correlation ID of the request that
produced it, so a multi-hop failure is one query away rather than a timestamp-matching
exercise.

Logs from libraries that use the standard library (uvicorn, SQLAlchemy, alembic) are
routed through the same ``structlog`` pipeline. Mixing rendered formats in one stream
would defeat the point of structured logging the moment uvicorn reported the error you
actually cared about.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog

from apps.api.app.config.settings import LogFormat, Settings
from edith.core.correlation import get_correlation_id

# Loggers that would otherwise install their own handler and emit a second, differently
# formatted copy of every line.
_HIJACKED_LOGGERS = (
    "uvicorn",
    "uvicorn.error",
    "uvicorn.access",
    "sqlalchemy.engine",
    "alembic",
)


def _add_correlation_id(
    _logger: Any,
    _method_name: str,
    event_dict: structlog.typing.EventDict,
) -> structlog.typing.EventDict:
    """Attach the current correlation ID, if one is bound.

    Reading from the contextvar here rather than at each call site is the whole reason
    correlation actually ends up on every line instead of only the ones someone remembered.
    """
    correlation_id = get_correlation_id()
    if correlation_id is not None:
        event_dict["correlation_id"] = correlation_id
    return event_dict


def configure_logging(settings: Settings) -> None:
    """Configure ``structlog`` and the standard library root logger.

    Safe to call more than once; the configuration is replaced rather than appended, so
    repeated calls in a test session do not stack handlers.
    """
    use_json = settings.resolved_log_format is LogFormat.JSON

    shared_processors: list[structlog.typing.Processor] = [
        structlog.contextvars.merge_contextvars,
        _add_correlation_id,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
    ]

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    renderer: structlog.typing.Processor = (
        structlog.processors.JSONRenderer()
        if use_json
        else structlog.dev.ConsoleRenderer(colors=sys.stdout.isatty())
    )
    # JSON needs exceptions flattened into the event dict; the console renderer formats
    # them itself and would print the traceback twice if we did it here as well.
    exception_processors: list[structlog.typing.Processor] = (
        [structlog.processors.format_exc_info] if use_json else []
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            *exception_processors,
            renderer,
        ],
    )

    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers = [handler]
    root_logger.setLevel(settings.log_level)

    for logger_name in _HIJACKED_LOGGERS:
        library_logger = logging.getLogger(logger_name)
        library_logger.handlers = []
        library_logger.propagate = True


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound structured logger."""
    logger: structlog.stdlib.BoundLogger = structlog.get_logger(name)
    return logger
