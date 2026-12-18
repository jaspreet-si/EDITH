"""Service metadata.

Deliberately minimal. This endpoint is reachable without authentication, so it reports
only what a client legitimately needs to know in order to talk to this deployment:
nothing about hosts, drivers, dependency versions or configuration.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from apps.api.app.config.settings import Settings
from apps.api.app.dependencies.providers import get_request_settings

router = APIRouter(tags=["meta"])


class MetaResponse(BaseModel):
    """Non-sensitive description of this deployment."""

    name: str = Field(description="Application name")
    version: str = Field(description="Application version")
    environment: str = Field(description="Deployment environment")
    api_version: str = Field(description="Version of this API surface")


@router.get(
    "/meta",
    response_model=MetaResponse,
    summary="Service metadata",
    description="Returns the application name, version, environment and API version.",
)
async def read_meta(
    settings: Annotated[Settings, Depends(get_request_settings)],
) -> MetaResponse:
    return MetaResponse(
        name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env.value,
        api_version="v1",
    )
