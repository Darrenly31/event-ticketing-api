from uuid import uuid4

from fastapi.testclient import TestClient

from main import app, r, release_hold

client = TestClient(app)
KEY = "hold:test:1"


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

def test_seat_status_changes(event_with_seats):
    event_id, seat_a, _ = event_with_seats

    check = client.get(f"/events/{event_id}/seats")
    assert check.json()[0]['status'] == 'available'

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a]})
    order_id = response.json()['order_id']
    check = client.get(f"/events/{event_id}/seats")
    assert check.json()[0]['status'] == 'held'

    key = str(uuid4())
    checkout_response = client.post(f"/orders/{order_id}/checkout", json={'card_token': 'tok_test'}, headers={'Idempotency-Key': key})    

    check = client.get(f"/events/{event_id}/seats")
    assert check.json()[0]['status'] == 'sold'
    assert checkout_response.status_code == 200 
