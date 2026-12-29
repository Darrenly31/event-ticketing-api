import hashlib
import os
from uuid import UUID

import psycopg
import redis
from fastapi import FastAPI, Header, HTTPException
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

import payments

HOLD_MS = 600_000
db = ConnectionPool(os.environ["DATABASE_URL"], min_size=20, max_size=20, open=True)

app = FastAPI()
r = redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379"), decode_responses=True)
release_script = r.register_script("""
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
""")

def release_hold(key, order_id):
    return release_script(keys=[key], args=[order_id]) == 1

class HoldRequest(BaseModel):
    seat_ids: list[int] = Field(min_length=1, max_length=10)

class CheckoutRequest(BaseModel):
    card_token: str

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/events")
def list_events():
    with db.connection() as conn: 
        rows = conn.execute(
            "SELECT id FROM events"
        ).fetchall() 

        event_ids = [{"id": row[0]} for row in rows]

    return event_ids

@app.get("/events/{event_id}/seats")
def list_seats(event_id: UUID):
    with db.connection() as conn:
        rows = conn.execute(
            "SELECT id, section, row_label, number FROM seats WHERE event_id = %s ORDER BY id", 
            (event_id,)
        ).fetchall()

        seat_ids = [row[0] for row in rows]

        sold = conn.execute(
            "SELECT seat_id FROM tickets WHERE status = 'active' AND seat_id = ANY(%s)", 
            (seat_ids,)
        ).fetchall()

        sold_ids = [s[0] for s in sold]

        seat_status = []
        for seat in rows: 
            if seat[0] in sold_ids:
                status = 'sold'
            elif r.get(f"hold:{event_id}:{seat[0]}"):
                status = 'held'
            else: 
                status = 'available'

            seat_status.append({'id': seat[0], 'section': seat[1], 'row': seat[2], 'number': seat[3], 'status': status})

    return seat_status

@app.post("/events/{event_id}/holds", status_code=201)
def create_hold(event_id: UUID, body: HoldRequest):
    seat_ids = sorted(set(body.seat_ids))

    with db.connection() as conn:
        found = conn.execute(
            "SELECT id FROM seats WHERE event_id = %s AND id = ANY(%s)",
            (event_id, seat_ids)
        ).fetchall()
        if len(found) != len(seat_ids):
            raise HTTPException(404, "Seat not found for this event")

        sold = conn.execute(
            "SELECT seat_id FROM tickets WHERE status = 'active' AND seat_id = ANY(%s)",
            (seat_ids,),
        ).fetchall()
        if sold:
            raise HTTPException(409, {"taken": [row[0] for row in sold]})

        order_id = conn.execute(
            "INSERT INTO orders DEFAULT VALUES RETURNING id"
        ).fetchone()[0]

        got = []
        taken = []
        for seat_id in seat_ids:
            key = f"hold:{event_id}:{seat_id}"
            try: 
                res = r.set(key, order_id, nx=True, px=HOLD_MS)
            except (redis.exceptions.ConnectionError, redis.exceptions.TimeoutError):
                break 

            if res: 
                got.append(key)
            else: 
                taken.append(seat_id) 

        if taken: 
            for key in got:
                release_hold(key, order_id)
            raise HTTPException(409, {"taken": taken})   

        for seat_id in seat_ids:
            conn.execute(
                "INSERT INTO order_seats (order_id, seat_id) VALUES (%s, %s)",
                (order_id, seat_id)
            )   

    return {"order_id": order_id, "seat_ids": seat_ids}

@app.post("/orders/{order_id}/checkout")
def checkout(order_id: int, body: CheckoutRequest, idempotency_key: str = Header()): 
    request_hash = hashlib.sha256(f"{order_id}:{body.model_dump_json()}".encode()).hexdigest()

    with db.connection() as conn: 
        order_status = conn.execute(
            "SELECT status FROM orders WHERE id = (%s) FOR UPDATE",
            (order_id,)
        ).fetchone()
        
        saved = conn.execute(
            "SELECT request_hash, response FROM idempotency_keys WHERE key = %s", 
            (idempotency_key,)
        ).fetchone()

        if saved is not None:
            if saved[0] != request_hash:
                raise HTTPException(422, "This key has already been used for a difference response")
            return saved[1]

        if order_status == None: 
            raise HTTPException(404, "order doesn't exist")
        elif order_status[0] != 'pending':
            raise HTTPException(409, f"order has been {order_status[0]}")
        
        rows = conn.execute(
            "SELECT seats.event_id, seats.id FROM order_seats JOIN seats on seats.id = order_seats.seat_id WHERE order_seats.order_id = %s",
            (order_id,)
        ).fetchall()

        if not rows: 
            raise HTTPException(409, "This order has no seats")
        seat_ids = [row[1] for row in rows]

        for event_id, seat_id in rows:
            key = f"hold:{event_id}:{seat_id}"

            try: 
                holder = r.get(key)
            except (redis.exceptions.ConnectionError, redis.exceptions.TimeoutError):
                break 
            if holder != str(order_id):
                raise HTTPException(409, "Your hold has expired ")

        try: 
            for seat_id in seat_ids:
                conn.execute(
                    "INSERT INTO tickets (order_id, seat_id) VALUES (%s, %s)",
                    (order_id, seat_id)
                )
        except psycopg.errors.UniqueViolation: 
            raise HTTPException(409, "One of these seats has just been sold")

        try: 
            payments.charge(idempotency_key, body.card_token)
        except payments.PaymentTimeout:
            raise HTTPException(504, "Payment timed out, please try again")

        conn.execute(
            "UPDATE orders SET status = 'paid' WHERE status = 'pending' AND id = %s", 
            (order_id,)
        )

        response = {"order_id": order_id, "seat_ids": seat_ids}
        conn.execute(
            "INSERT INTO idempotency_keys (key, request_hash, status_code, response) VALUES (%s, %s, %s, %s)",
            (idempotency_key, request_hash, 200, Jsonb(response))
        )   

    return response