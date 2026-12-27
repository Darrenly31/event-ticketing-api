"""create tables

Revision ID: 63e1d8090b2e
Revises: 
Create Date: 2026-12-27 17:33:41.003342

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '63e1d8090b2e'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    op.execute("""
        CREATE TABLE events (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid()
        )
    """)
    op.execute("""
        CREATE TABLE orders (
            id      BIGSERIAL PRIMARY KEY,
            status  TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid', 'expired', 'failed'))
        )
    """)
    op.execute("""
        CREATE TABLE seats (
            id          BIGSERIAL PRIMARY KEY,
            event_id    UUID NOT NULL REFERENCES events(id),
            section     TEXT NOT NULL CHECK (section ~ '^[A-Z]$'),
            row_label   TEXT NOT NULL CHECK (row_label ~ '^[A-Z]{1,2}$'),
            number      INT NOT NULL
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX no_duplicate_seats_per_event
            ON seats(event_id, section, row_label, number)
    """)
    op.execute("""
        CREATE TABLE tickets (
            id          BIGSERIAL PRIMARY KEY,
            order_id    BIGINT NOT NULL REFERENCES orders(id),
            seat_id     BIGINT NOT NULL REFERENCES seats(id),
            status      TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'refunded'))
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX one_active_ticket_per_seat
            ON tickets(seat_id) WHERE status = 'active'
    """)


def downgrade() -> None:
    op.execute("DROP TABLE tickets")
    op.execute("DROP TABLE seats")
    op.execute("DROP TABLE orders")
    op.execute("DROP TABLE events")