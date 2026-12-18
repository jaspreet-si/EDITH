"""Bootstrap the database.

Enables the PostgreSQL extensions that later phases depend on, and proves the migration
path works end to end before any table exists.

No tables are created here. Phase 1 defines no domain entities, and creating speculative
tables ahead of the module that owns them is how a schema ends up with columns nobody can
explain. Identity tables arrive in Phase 2.

``pgcrypto``  — ``gen_random_uuid()`` and digest functions, used by later defaults.
``citext``    — case-insensitive text, used for email uniqueness in Phase 2.

Revision ID: 0001_bootstrap
Revises:
Created: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_bootstrap"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EXTENSIONS = ("pgcrypto", "citext")


def upgrade() -> None:
    for extension in EXTENSIONS:
        op.execute(sa.text(f'CREATE EXTENSION IF NOT EXISTS "{extension}"'))


def downgrade() -> None:
    # Extensions are not dropped. Another schema in the same database may depend on them,
    # and dropping one cascades into objects this migration never created.
    pass
