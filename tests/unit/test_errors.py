"""The error hierarchy and its public envelope."""

from __future__ import annotations

import pytest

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

ALL_ERRORS: list[type[EdithError]] = [
    ValidationError,
    AuthenticationRequiredError,
    PermissionDeniedError,
    ResourceNotFoundError,
    ConflictError,
    RateLimitedError,
]


class TestErrorContract:
    @pytest.mark.parametrize("error_class", ALL_ERRORS)
    def test_every_error_declares_a_code_and_status(self, error_class: type[EdithError]) -> None:
        error = error_class()
        assert isinstance(error.code, ErrorCode)
        assert 400 <= error.http_status < 600
        assert error.message

    @pytest.mark.parametrize("error_class", ALL_ERRORS)
    def test_codes_are_unique(self, error_class: type[EdithError]) -> None:
        """Two errors sharing a code would make the code useless for branching."""
        codes = [cls.code for cls in ALL_ERRORS]
        assert codes.count(error_class.code) == 1

    def test_custom_message_overrides_the_default(self) -> None:
        error = ResourceNotFoundError("Conversation not found")
        assert error.message == "Conversation not found"

    def test_every_error_is_catchable_as_the_base(self) -> None:
        with pytest.raises(EdithError):
            raise ConflictError


class TestEnvelope:
    def test_payload_shape(self) -> None:
        error = ValidationError("Bad input", details={"fields": ["name"]})
        payload = error.to_payload("corr-123")
        assert payload == {
            "error": {
                "code": "validation_error",
                "message": "Bad input",
                "correlation_id": "corr-123",
                "details": {"fields": ["name"]},
            }
        }

    def test_payload_without_correlation_id(self) -> None:
        payload = ConflictError().to_payload(None)
        assert payload["error"]["correlation_id"] is None

    def test_details_default_to_an_empty_mapping(self) -> None:
        assert ResourceNotFoundError().to_payload("c")["error"]["details"] == {}


class TestStatusMapping:
    @pytest.mark.parametrize(
        ("error_class", "expected_status"),
        [
            (ValidationError, 422),
            (AuthenticationRequiredError, 401),
            (PermissionDeniedError, 403),
            (ResourceNotFoundError, 404),
            (ConflictError, 409),
            (RateLimitedError, 429),
        ],
    )
    def test_http_status(self, error_class: type[EdithError], expected_status: int) -> None:
        assert error_class.http_status == expected_status


class TestDependencyUnavailable:
    def test_names_the_subsystem_not_the_host(self) -> None:
        """The dependency name is safe to expose; a connection string is not."""
        error = DependencyUnavailableError("postgresql")
        assert error.dependency == "postgresql"
        assert error.details == {"dependency": "postgresql"}
        assert error.http_status == 503

    def test_merges_extra_details(self) -> None:
        error = DependencyUnavailableError("redis", details={"retry_after": 5})
        assert error.details == {"dependency": "redis", "retry_after": 5}
