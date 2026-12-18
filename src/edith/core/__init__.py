"""Cross-cutting primitives shared by every EDITH runtime.

Contents here must be useful to the API, the workers and the desktop agent alike, and must
not depend on any framework. A helper used by a single module belongs in that module, not
here.
"""

from edith.core.cache import CachePort, InMemoryCache
from edith.core.correlation import (
    CORRELATION_ID_HEADER,
    bind_correlation_id,
    generate_correlation_id,
    get_correlation_id,
    normalize_correlation_id,
    reset_correlation_id,
)
from edith.core.errors import (
    AuthenticationRequiredError,
    ConflictError,
    DependencyUnavailableError,
    EdithError,
    ErrorCode,
    PermissionDeniedError,
    RateLimitedError,
    ResourceNotFoundError,
    ValidationError,
)

__all__ = [
    "CORRELATION_ID_HEADER",
    "AuthenticationRequiredError",
    "CachePort",
    "ConflictError",
    "DependencyUnavailableError",
    "EdithError",
    "ErrorCode",
    "InMemoryCache",
    "PermissionDeniedError",
    "RateLimitedError",
    "ResourceNotFoundError",
    "ValidationError",
    "bind_correlation_id",
    "generate_correlation_id",
    "get_correlation_id",
    "normalize_correlation_id",
    "reset_correlation_id",
]
