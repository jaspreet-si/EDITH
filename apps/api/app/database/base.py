"""Re-exports of the shared declarative base.

The definitions live in :mod:`edith.core.database` because domain modules own their ORM
models and may not import from ``apps/``. This module exists so that the API runtime and
``migrations/env.py`` keep a stable import path.
"""

from edith.core.database import (
    NAMING_CONVENTION,
    PRINCIPAL_SETTING,
    TENANT_SETTING,
    Base,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    metadata,
)

__all__ = [
    "NAMING_CONVENTION",
    "PRINCIPAL_SETTING",
    "TENANT_SETTING",
    "Base",
    "TenantMixin",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
    "metadata",
]
