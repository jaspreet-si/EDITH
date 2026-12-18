"""Aggregate router for API version 1.

Later phases mount their routers here: ``auth`` and ``audit`` in Phase 2, ``devices`` in
Phase 3, ``tasks`` and ``projects`` in Phase 4, ``tools`` in Phase 6, ``conversations`` in
Phase 7 and ``knowledge`` in Phase 8. The planned contract for each is recorded in
``docs/api/api-design.md``.
"""

from fastapi import APIRouter

from apps.api.app.api.v1 import meta

v1_router = APIRouter()
v1_router.include_router(meta.router)
