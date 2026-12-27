import os 
from uuid import UUID 

import psycopg
import redis
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

HOLD_MS = 600_000

app = FastAPI()
r = redis.Redis(decode_responses=True)

class HoldRequest(BaseModel):
    seat_id: int

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/events/{event_id}/holds", status_code=201)
def create_hold(event_id: UUID, body: HoldRequest):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        seat = conn.execute(
            "SELECT id FROM seats WHERE id = %s and event_id = %s",
            (body.seat_id, event_id),
        ).fetchone()
        if seat is None: 
            raise HTTPException(404, "Seat not found for this event")

        order_id = conn.execute(
            "INSERT INTO orders DEFAULT VALUES RETURNING id"
        ).fetchone()[0]

        key = f"hold:{event_id}:{body.seat_id}"
        if not r.set(key, order_id, nx=True, px=HOLD_MS):
            raise HTTPException(409, {"taken": [body.seat_id]})

    return {"order_id": order_id, "seat_id": body.seat_id}