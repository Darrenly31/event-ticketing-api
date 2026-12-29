from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import redis
from fastapi.testclient import TestClient

import payments
from main import app, r

client = TestClient(app)

def test_checkout_process(event_with_seats):
    event_id, seat_a, seat_b = event_with_seats

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a, seat_b]})
    assert response.status_code == 201
    order_id = response.json()['order_id']

    checkout_response = client.post(f"/orders/{order_id}/checkout", json={'card_token': 'tok_test'}, headers={'Idempotency-Key': str(uuid4())})
    assert checkout_response.status_code == 200
    assert checkout_response.json()['seat_ids'] == [seat_a, seat_b]

    checkout_response = client.post(f"/orders/{order_id}/checkout",  json={'card_token': 'tok_test'}, headers={'Idempotency-Key': str(uuid4())})
    assert checkout_response.status_code == 409

def test_seat_cannot_be_sold_twice(event_with_seats):
    event_id, seat_a, _ = event_with_seats

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a]})
    order_1_id = response.json()['order_id']
    assert response.status_code == 201

    r.delete(f"hold:{event_id}:{seat_a}")

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a]})
    assert response.status_code == 201
    order_2_id = response.json()['order_id']

    checkout_response = client.post(f"/orders/{order_2_id}/checkout",  json={'card_token': 'tok_test'}, headers={'Idempotency-Key': str(uuid4())})
    assert checkout_response.status_code == 200
    assert checkout_response.json()['seat_ids'] == [seat_a]
    r.set(f"hold:{event_id}:{seat_a}", order_1_id)

    checkout_response = client.post(f"/orders/{order_1_id}/checkout",  json={'card_token': 'tok_test'}, headers={'Idempotency-Key': str(uuid4())})
    assert checkout_response.status_code == 409
    assert checkout_response.json()['detail'] == "One of these seats has just been sold"
    

def test_retry_returns_the_same_reply(event_with_seats):
    event_id, seat_a, _ = event_with_seats

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a]})
    order_id = response.json()['order_id']

    key = str(uuid4())
    first = client.post(f"/orders/{order_id}/checkout", json={'card_token': 'tok_test'}, headers={'Idempotency-Key': key})
    second = client.post(f"/orders/{order_id}/checkout", json={'card_token': 'tok_test'}, headers={'Idempotency-Key': key})
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()

    third = client.post(f"/orders/{order_id}/checkout", json={'card_token': 'kakjda'}, headers={'Idempotency-Key': key})
    assert third.status_code == 422

def test_payment_timeout_then_retry_charges_once(event_with_seats, conn):
    event_id, seat_a, _ = event_with_seats

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a]})
    order_id = response.json()['order_id']

    key = str(uuid4())
    checkout_response = client.post(f"/orders/{order_id}/checkout", json={'card_token': 'tok_timeout'}, headers={'Idempotency-Key': key})
    assert checkout_response.status_code == 504
    checkout_response = client.post(f"/orders/{order_id}/checkout", json={'card_token': 'tok_timeout'}, headers={'Idempotency-Key': key})
    assert checkout_response.status_code == 200
    assert payments.charges.count(key) == 1

    tickets = conn.execute(
        "SELECT count(*) FROM tickets WHERE order_id = %s", 
        (order_id,)
    ).fetchone()[0]
    
    assert tickets == 1

def test_double_check_gets_the_same_reply(event_with_seats):
    event_id, seat_a, _ = event_with_seats

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids':[seat_a]})
    order_id = response.json()['order_id']

    key = str(uuid4())

    def pay():
        return client.post(f"/orders/{order_id}/checkout", json={'card_token': 'tok_slow'}, headers={'Idempotency-Key': key})

    with ThreadPoolExecutor() as pool:
        first_click = pool.submit(pay)
        second_click = pool.submit(pay)

    first = first_click.result()
    second = second_click.result()

    assert first.status_code == second.status_code == 200
    assert payments.charges.count(key) == 1
    assert first.json() == second.json()

def redis_is_down(*args, **kwargs):
    raise redis.exceptions.ConnectionError()

def test_checkout_works_without_redis(event_with_seats, monkeypatch):
    event_id, seat_a, _ = event_with_seats

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids': [seat_a]})
    assert response.status_code == 201
    order_id = response.json()['order_id']

    monkeypatch.setattr(r, "get", redis_is_down)

    checkout_response = client.post(f"/orders/{order_id}/checkout", json={'card_token': 'tok_test'}, headers={'Idempotency-Key': str(uuid4())})
    assert checkout_response.status_code == 200

def test_one_sale_per_seat_without_redis(event_with_seats, monkeypatch):
    event_id, seat_a, _ = event_with_seats

    monkeypatch.setattr(r, 'get', redis_is_down)
    monkeypatch.setattr(r, 'set', redis_is_down)

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids': [seat_a]})
    assert response.status_code == 201
    order_1_id = response.json()['order_id']

    response = client.post(f"/events/{event_id}/holds", json={'seat_ids': [seat_a]})
    assert response.status_code == 201
    order_2_id = response.json()['order_id']

    checkout_response = client.post(f"/orders/{order_1_id}/checkout", json={'card_token': 'tok_test'}, headers={'Idempotency-Key': str(uuid4())})
    assert checkout_response.status_code == 200

    checkout_response = client.post(f"/orders/{order_2_id}/checkout", json={'card_token': 'tok_test'}, headers={'Idempotency-Key': str(uuid4())})
    assert checkout_response.status_code == 409
    assert checkout_response.json()['detail'] == "One of these seats has just been sold"