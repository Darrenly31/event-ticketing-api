from main import app, r
from fastapi.testclient import TestClient

client = TestClient(app)

def test_checkout_process(event_with_seats):
    event_id, seat_a, seat_b = event_with_seats

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a, seat_b]})
    assert response.status_code == 201
    order_id = response.json()['order_id']

    checkout_response = client.post(f"/orders/{order_id}/checkout")
    assert checkout_response.status_code == 200
    assert checkout_response.json()['seat_ids'] == [seat_a, seat_b]

    checkout_response = client.post(f"/orders/{order_id}/checkout")
    assert checkout_response.status_code == 409