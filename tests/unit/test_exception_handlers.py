"""Error rendering for domain failures, validation failures and non-HTTP traffic.

``tests/unit/test_api.py`` covers the routing-level failures (404, 405, unhandled
exceptions). This file covers the two handlers that need a route to raise on purpose, plus
the middleware's behaviour on scopes that are not HTTP.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from pydantic import BaseModel, Field

from apps.api.app.middleware.access_log import AccessLogMiddleware
from apps.api.app.middleware.correlation import CorrelationIdMiddleware
from edith.core.correlation import CORRELATION_ID_HEADER
from edith.core.errors import ConflictError, DependencyUnavailableError, ResourceNotFoundError


class Payload(BaseModel):
    name: str = Field(min_length=1)
    count: int


class TestDomainErrors:
    async def test_resource_not_found_is_rendered_from_its_own_metadata(
        self, app: FastAPI, client: httpx.AsyncClient
    ) -> None:
        @app.get("/_test/missing")
        async def missing() -> None:
            raise ResourceNotFoundError("Conversation not found")

        response = await client.get("/_test/missing")
        error = response.json()["error"]

        assert response.status_code == 404
        assert error["code"] == "resource_not_found"
        assert error["message"] == "Conversation not found"
        assert error["correlation_id"] == response.headers[CORRELATION_ID_HEADER]

    async def test_conflict_uses_its_default_message(
        self, app: FastAPI, client: httpx.AsyncClient
    ) -> None:
        @app.get("/_test/conflict")
        async def conflict() -> None:
            raise ConflictError

        response = await client.get("/_test/conflict")
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "conflict"

    async def test_dependency_failure_reports_503_and_names_the_subsystem(
        self, app: FastAPI, client: httpx.AsyncClient
    ) -> None:
        @app.get("/_test/dependency")
        async def dependency() -> None:
            raise DependencyUnavailableError("postgresql")

        response = await client.get("/_test/dependency")
        payload = response.json()

        assert response.status_code == 503
        assert payload["error"]["code"] == "dependency_unavailable"
        assert payload["error"]["details"] == {"dependency": "postgresql"}


class TestValidationErrors:
    async def test_missing_fields_are_reported_with_locations(
        self, app: FastAPI, client: httpx.AsyncClient
    ) -> None:
        @app.post("/_test/echo")
        async def echo(payload: Payload) -> dict[str, Any]:
            return payload.model_dump()

        response = await client.post("/_test/echo", json={})
        error = response.json()["error"]
        locations = {field["location"] for field in error["details"]["fields"]}

        assert response.status_code == 422
        assert error["code"] == "validation_error"
        assert locations == {"body.name", "body.count"}

    async def test_field_entries_have_a_stable_shape(
        self, app: FastAPI, client: httpx.AsyncClient
    ) -> None:
        @app.post("/_test/echo2")
        async def echo2(payload: Payload) -> dict[str, Any]:
            return payload.model_dump()

        response = await client.post("/_test/echo2", json={"name": "", "count": "not-a-number"})
        fields = response.json()["error"]["details"]["fields"]

        assert fields
        assert all({"location", "message", "type"} == field.keys() for field in fields)

    async def test_valid_payload_is_accepted(self, app: FastAPI, client: httpx.AsyncClient) -> None:
        """Guards against a handler that rejects everything and looks like it validates."""

        @app.post("/_test/echo3")
        async def echo3(payload: Payload) -> dict[str, Any]:
            return payload.model_dump()

        response = await client.post("/_test/echo3", json={"name": "edith", "count": 2})
        assert response.status_code == 200
        assert response.json() == {"name": "edith", "count": 2}


class TestNonHttpScopes:
    """Middleware must pass non-HTTP traffic through untouched.

    WebSockets carry device connections from Phase 3 onward. Middleware that assumes an
    HTTP scope would break them in ways that are awkward to debug later.
    """

    @pytest.mark.parametrize("middleware_class", [CorrelationIdMiddleware, AccessLogMiddleware])
    async def test_websocket_scope_is_forwarded_unchanged(
        self, middleware_class: type[Any]
    ) -> None:
        seen: list[dict[str, Any]] = []

        async def inner_app(scope: Any, receive: Any, send: Any) -> None:
            seen.append(scope)

        async def receive() -> dict[str, Any]:
            return {"type": "websocket.connect"}

        async def send(_message: dict[str, Any]) -> None:
            return None

        scope = {"type": "websocket", "path": "/ws/v1/devices/abc"}
        await middleware_class(inner_app)(scope, receive, send)

        assert seen == [scope]
