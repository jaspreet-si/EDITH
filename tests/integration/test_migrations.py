"""Migrations applied against a real database.

A migration that has never run is a migration that does not work. These tests apply the
revision history to the live database, confirm the recorded head, and verify the
extensions the bootstrap revision is responsible for.
"""

from __future__ import annotations

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from apps.api.app.config.settings import Settings
from apps.api.app.database.base import NAMING_CONVENTION, Base

pytestmark = pytest.mark.integration

EXPECTED_EXTENSIONS = {"pgcrypto", "citext"}


@pytest.fixture
def alembic_config() -> Config:
    return Config("alembic.ini")


class TestRevisionHistory:
    def test_history_has_a_single_head(self, alembic_config: Config) -> None:
        """Two heads mean two branches that nobody merged, and an ambiguous upgrade."""
        script = ScriptDirectory.from_config(alembic_config)
        assert len(script.get_heads()) == 1

    def test_bootstrap_is_the_base_revision(self, alembic_config: Config) -> None:
        script = ScriptDirectory.from_config(alembic_config)
        assert script.get_base() == "0001_bootstrap"


class TestAppliedSchema:
    async def test_database_is_at_head(
        self, live_services: Settings, alembic_config: Config
    ) -> None:
        """The developer or CI ran 'alembic upgrade head' before the suite."""
        script = ScriptDirectory.from_config(alembic_config)
        expected_head = script.get_current_head()

        engine = create_async_engine(
            live_services.database_url, connect_args={"statement_cache_size": 0}
        )
        try:
            async with engine.connect() as connection:
                result = await connection.execute(text("SELECT version_num FROM alembic_version"))
                applied = result.scalar_one_or_none()
        finally:
            await engine.dispose()

        assert applied == expected_head, (
            "Database is not at the migration head. Run 'alembic upgrade head'."
        )

    async def test_bootstrap_extensions_are_installed(self, live_services: Settings) -> None:
        engine = create_async_engine(
            live_services.database_url, connect_args={"statement_cache_size": 0}
        )
        try:
            async with engine.connect() as connection:
                result = await connection.execute(text("SELECT extname FROM pg_extension"))
                installed = {row[0] for row in result}
        finally:
            await engine.dispose()

        assert installed >= EXPECTED_EXTENSIONS


class TestMetadataConventions:
    def test_naming_convention_is_registered(self) -> None:
        """Without deterministic names, a later revision cannot drop what an earlier made."""
        assert Base.metadata.naming_convention == NAMING_CONVENTION

    def test_phase_one_defines_no_tables(self) -> None:
        """Phase 1 owns no domain entities; identity tables arrive in Phase 2."""
        assert not Base.metadata.tables
