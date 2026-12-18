"""Correlation identifier handling."""

from __future__ import annotations

import asyncio
import uuid

import pytest

from edith.core.correlation import (
    bind_correlation_id,
    generate_correlation_id,
    get_correlation_id,
    normalize_correlation_id,
    reset_correlation_id,
)


class TestGeneration:
    def test_generates_a_uuid(self) -> None:
        uuid.UUID(generate_correlation_id())

    def test_values_are_distinct(self) -> None:
        values = {generate_correlation_id() for _ in range(100)}
        assert len(values) == 100


class TestNormalization:
    def test_adopts_a_valid_uuid(self) -> None:
        provided = str(uuid.uuid4())
        assert normalize_correlation_id(provided) == provided

    def test_trims_surrounding_whitespace(self) -> None:
        provided = str(uuid.uuid4())
        assert normalize_correlation_id(f"  {provided}  ") == provided

    def test_generates_when_absent(self) -> None:
        uuid.UUID(normalize_correlation_id(None))

    @pytest.mark.parametrize(
        "hostile",
        [
            "",
            "not-a-uuid",
            "../../etc/passwd",
            "a" * 5000,
            '{"injected": true}',
            "line1\nline2",
        ],
    )
    def test_replaces_anything_that_is_not_a_uuid(self, hostile: str) -> None:
        """The header is attacker-controlled and ends up in log fields.

        Accepting arbitrary text there invites log injection and unbounded field sizes, so
        anything that is not a well-formed UUID is discarded rather than sanitized.
        """
        result = normalize_correlation_id(hostile)
        uuid.UUID(result)
        assert result != hostile


class TestBinding:
    def test_unbound_context_returns_none(self) -> None:
        assert get_correlation_id() is None

    def test_bind_and_reset(self) -> None:
        token = bind_correlation_id("abc")
        assert get_correlation_id() == "abc"
        reset_correlation_id(token)
        assert get_correlation_id() is None

    def test_nested_binding_restores_the_outer_value(self) -> None:
        outer = bind_correlation_id("outer")
        inner = bind_correlation_id("inner")
        assert get_correlation_id() == "inner"
        reset_correlation_id(inner)
        assert get_correlation_id() == "outer"
        reset_correlation_id(outer)

    async def test_tasks_do_not_share_bindings(self) -> None:
        """Each task copies the context at creation, so concurrent requests stay isolated.

        This is the property that lets the middleware leave a correlation ID bound on the
        error path without leaking it into another request.
        """
        observed: list[str | None] = []

        async def bind_then_observe(value: str) -> None:
            bind_correlation_id(value)
            await asyncio.sleep(0)
            observed.append(get_correlation_id())

        await asyncio.gather(bind_then_observe("one"), bind_then_observe("two"))

        assert sorted(filter(None, observed)) == ["one", "two"]
        assert get_correlation_id() is None
