"""create order_seats

Revision ID: 59fcad6deb1e
Revises: a23803d95b26
Create Date: 2026-12-27 20:32:20.210983

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '59fcad6deb1e'
down_revision: Union[str, Sequence[str], None] = 'a23803d95b26'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE order_seats (
            order_id        BIGINT NOT NULL REFERENCES orders(id),
            seat_id         BIGINT NOT NULL REFERENCES seats(id),
            PRIMARY KEY     (order_id, seat_id)
        )
    """)



def downgrade() -> None:
    op.execute("DROP TABLE order_seats")
