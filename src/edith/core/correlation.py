"""Correlation identifiers.

A single EDITH instruction fans out across an API request, an agent run, queue messages,
desktop executions and a stream of results. The correlation ID is the one value that ties
all of those together, which is why it is generated at the edge and carried everywhere
rather than reconstructed later from timestamps.

The identifier lives in a :class:`~contextvars.ContextVar` so logging can pick it up
without every call site passing it along. Code that spawns work with
``asyncio.create_task`` inherits the current context automatically; code that hands work to
a thread or process pool must pass the value explicitly.
"""

from __future__ import annotations

import uuid
from contextvars import ContextVar, Token

CORRELATION_ID_HEADER = "X-Correlation-ID"

_correlation_id: ContextVar[str | None] = ContextVar("edith_correlation_id", default=None)


def generate_correlation_id() -> str:
    """Return a fresh correlation identifier."""
    return str(uuid.uuid4())


def get_correlation_id() -> str | None:
    """Return the correlation ID bound to the current context, if any."""
    return _correlation_id.get()


def bind_correlation_id(correlation_id: str) -> Token[str | None]:
    """Bind ``correlation_id`` to the current context.

    Returns the token needed to restore the previous value with
    :func:`reset_correlation_id`. Middleware binds on the way in and resets on the way out
    so a correlation ID cannot leak into an unrelated request handled by the same worker.
    """
    return _correlation_id.set(correlation_id)


def reset_correlation_id(token: Token[str | None]) -> None:
    """Restore the correlation ID that was bound before ``token`` was issued."""
    _correlation_id.reset(token)


def normalize_correlation_id(raw: str | None) -> str:
    """Adopt a client-supplied correlation ID, or generate one.

    An inbound value is accepted only if it is a well-formed UUID. Anything else is
    replaced: the header is attacker-controlled, and it ends up in log fields and event
    envelopes, so unbounded or structured input does not belong there.
    """
    if raw is None:
        return generate_correlation_id()
    candidate = raw.strip()
    try:
        return str(uuid.UUID(candidate))
    except ValueError:
        return generate_correlation_id()
