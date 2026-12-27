"""add created_at to orders

Revision ID: a23803d95b26
Revises: 63e1d8090b2e
Create Date: 2026-12-27 18:11:34.263130

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a23803d95b26'
down_revision: Union[str, Sequence[str], None] = '63e1d8090b2e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE orders ADD COLUMN created_at TIMESTAMPTZ NOT NULL DEFAULT now()")


def downgrade() -> None:
    op.execute("ALTER TABLE orders DROP COLUMN created_at")
