import os

import psycopg
import pytest

from main import r


@pytest.fixture
def conn():
    connection = psycopg.connect(os.environ["DATABASE_URL"])
    yield connection
    connection.rollback()
    connection.close()

@pytest.fixture
def event_with_seats():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        event_id = conn.execute("""
            INSERT INTO events DEFAULT VALUES RETURNING id
        """).fetchone()[0]

        seat_a = conn.execute("""
            INSERT INTO seats (event_id, section, row_label, number) VALUES (%s, %s, %s, %s) RETURNING id""",
            (event_id, "C", "AE", 1)).fetchone()[0]
        seat_b = conn.execute("""
            INSERT INTO seats (event_id, section, row_label, number) VALUES (%s, %s, %s, %s) RETURNING id""",
            (event_id, "C", "AE", 2)).fetchone()[0]

    yield event_id, seat_a, seat_b

    for seat_id in (seat_a, seat_b):
        r.delete(f"hold:{event_id}:{seat_id}")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        for seat_id in (seat_a, seat_b):
            conn.execute("DELETE FROM tickets WHERE seat_id = %s", (seat_id,))
            conn.execute("DELETE FROM order_seats WHERE seat_id = %s", (seat_id,))
        conn.execute("DELETE FROM seats WHERE event_id = %s", (event_id,))
        conn.execute("DELETE FROM events WHERE id = %s", (event_id,))