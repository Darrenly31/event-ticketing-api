from main import r, release_hold, app
import pytest, psycopg,os
from fastapi.testclient import TestClient

client = TestClient(app)
KEY = "hold:test:1"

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
            conn.execute("DELETE FROM order_seats WHERE seat_id = %s", (seat_id,))
        conn.execute("DELETE FROM seats WHERE event_id = %s", (event_id,))
        conn.execute("DELETE FROM events WHERE id = %s", (event_id,))

def test_hold_a_seat(event_with_seats):
    event_id, seat_a, seat_b = event_with_seats

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a, seat_b]})
    assert response.status_code == 201

def test_hold_all_or_nothing(event_with_seats):
    event_id, seat_a, seat_b = event_with_seats

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a]})
    assert response.status_code == 201

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a, seat_b]})
    assert response.status_code == 409
    assert response.json()['detail']['taken'] == [seat_a]

    assert r.get(f"hold:{event_id}:{seat_b}") is None

def test_only_the_owner_can_release_a_hold():
    r.set(KEY, 100, px=5000)

    assert release_hold(KEY, 200) is False
    assert r.get(KEY) == "100"

    assert release_hold(KEY, 100) is True
    assert r.get(KEY) is None