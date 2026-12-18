"""Health endpoints.

Served outside the versioned prefix: an orchestrator's probe configuration should not have
to change when the API version does.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, Field

from apps.api.app.core.health import HealthCheckResult, HealthService
from apps.api.app.dependencies.providers import get_health_service

router = APIRouter(tags=["health"])


class LivenessResponse(BaseModel):
    """Reported when the process is responsive."""

    status: Literal["alive"] = "alive"


class DependencyCheck(BaseModel):
    """The outcome of probing one dependency."""

    name: str = Field(description="Dependency identifier, for example 'postgresql'")
    healthy: bool
    latency_ms: float = Field(description="Probe duration in milliseconds")
    error: str | None = Field(
        default=None,
        description="Short, non-sensitive failure reason when the probe failed",
    )

    @classmethod
    def from_result(cls, result: HealthCheckResult) -> Self:
        return cls(
            name=result.name,
            healthy=result.healthy,
            latency_ms=result.latency_ms,
            error=result.error,
        )


class ReadinessResponse(BaseModel):
    """Aggregate readiness verdict with per-dependency detail."""

    status: Literal["ready", "not_ready"]
    checks: list[DependencyCheck]


@router.get(
    "/health/live",
    response_model=LivenessResponse,
    summary="Liveness probe",
    description=(
        "Returns 200 whenever the process can serve a request. Touches no dependency: "
        "liveness answers whether this process is wedged, not whether the database is up."
    ),
)
async def liveness() -> LivenessResponse:
    return LivenessResponse()


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    summary="Readiness probe",
    description=(
        "Probes PostgreSQL and Redis concurrently under a timeout. Returns 200 when every "
        "dependency is reachable and 503 otherwise, so an orchestrator stops routing "
        "traffic to a replica that cannot serve it."
    ),
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "At least one dependency is unavailable",
            "model": ReadinessResponse,
        }
    },
)
async def readiness(
    response: Response,
    health_service: Annotated[HealthService, Depends(get_health_service)],
) -> ReadinessResponse:
    report = await health_service.check_all()
    if not report.healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="ready" if report.healthy else "not_ready",
        checks=[DependencyCheck.from_result(check) for check in report.checks],
    )
