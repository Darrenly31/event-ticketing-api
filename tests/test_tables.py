import os 
import psycopg
import pytest

@pytest.fixture
def conn():
    connection = psycopg.connect(os.environ["DATABASE_URL"])
    yield connection
    connection.rollback()
    connection.close()

@pytest.fixture
def seat_id(conn):
    event_id = conn.execute(
        "INSERT INTO events DEFAULT VALUES RETURNING id"
    ).fetchone()[0]

    sql = "INSERT INTO seats (event_id, section, row_label, number) VALUES (%s, %s, %s, %s) RETURNING id"
    return conn.execute(sql, (event_id, "B", "AZ", 3)).fetchone()[0]

@pytest.fixture
def order_id(conn):
    return conn.execute(
        "INSERT INTO orders DEFAULT VALUES RETURNING id"
    ).fetchone()[0]

def test_duplicate_seat_is_rejected(conn):
    event_id = conn.execute(
        "INSERT INTO events DEFAULT VALUES RETURNING id"
    ).fetchone()[0]

    sql = "INSERT INTO seats (event_id, section, row_label, number) VALUES (%s, %s, %s, %s)"
    conn.execute(sql, (event_id, "A", "B", 1))

    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute(sql, (event_id, "A", "B", 1))

def test_one_active_ticket_per_seat(conn, seat_id, order_id):
    ticket_sql = "INSERT INTO tickets (order_id, seat_id) VALUES (%s, %s)"
    conn.execute(ticket_sql, (order_id, seat_id))

    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute(ticket_sql, (order_id, seat_id))

def test_refunded_seat_can_be_resold(conn, seat_id, order_id):
    ticket_sql = "INSERT INTO tickets (order_id, seat_id) VALUES (%s, %s)"
    conn.execute(ticket_sql, (order_id, seat_id))

    conn.execute("UPDATE tickets SET status = 'refunded' WHERE seat_id = %s", (seat_id,))
    conn.execute(ticket_sql, (order_id, seat_id))