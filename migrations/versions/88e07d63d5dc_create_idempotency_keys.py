"""create idempotency_keys

Revision ID: 88e07d63d5dc
Revises: 59fcad6deb1e
Create Date: 2026-12-28 11:11:07.200578

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '88e07d63d5dc'
down_revision: Union[str, Sequence[str], None] = '59fcad6deb1e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE idempotency_keys (
            key             TEXT PRIMARY KEY,
            request_hash    TEXT NOT NULL, 
            status_code     INT NOT NULL , 
            response        JSONB NOT NULL
        )
    """)

def downgrade() -> None:
    op.execute("DROP TABLE idempotency_keys")
    
