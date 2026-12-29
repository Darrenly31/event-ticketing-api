## EVENT TICKETING API 
I built a ticketing API that can't sell a seat twice. Redis holds seats while buyers pay, and a Postgres unique index makes the final guarantee. Retried payments only charge once. I load tested it with 1000 buyers on 50 seats, used a connection pool to cut p95 by about 50% for holds and 65% for checkouts, and CI repeats the test on every push. 

## How to run it

You need [Docker](https://www.docker.com/products/docker-desktop/) installed and running.

```bash
git clone https://github.com/Darrenly31/event-ticketing-api.git
cd event-ticketing-api
docker compose up
```

This starts the API, Postgres and Redis, and adds one event with 50 seats. When you see `Uvicorn running`, open http://127.0.0.1:8000/docs.

### Try it

Click **Try it out** on each endpoint:

1. `GET /events`: copy the event's `id`.
2. `GET /events/{event_id}/seats`: pick a seat that is `available`.
3. `POST /events/{event_id}/holds`: hold it for 10 minutes with `{"seat_ids": [1]}`, and copy the `order_id`. Send it again to get a `409`, because the seat is taken.
4. `POST /orders/{order_id}/checkout`: pay with `{"card_token": "tok_test"}`. `Idempotency-Key` can be any text. Send the same request again, and you get the same reply without being charged twice.

To see a payment time out, hold another seat and pay with `tok_timeout`. The first try returns a `504`. Retry with the same `Idempotency-Key`, and it succeeds with a single charge.

Press `Ctrl+C` to stop. `docker compose down -v` removes the containers and their data.

## Why is Redis the fast path and Postgres the guarantee?

Redis is the fast path because it keeps holds in memory, so it can turn away a second buyer instantly, before they reach payment. It can't be the guarantee because holds can expire or be lost if Redis goes down. Postgres is the guarantee because it will prevent duplicate seat ids amongst the active tickets, even if we accidentally wipe out all of the holds.

## Load test: 1,000 buyers, 50 seats

| | Before | After, run 1 | After, run 2 |
|---|---|---|---|
| Seats sold / sold twice | 50 / 0 | 50 / 0 | 50 / 0 |
| Request p50 | 125 ms | 74 ms | 64 ms |
| Request p95 | 363 ms | 198 ms | 128 ms |
| Whole visit p95 | 4 s | 2.1 s | 2.1 s |
| Error rate | 0% | 0% | 0% |
| Throughput (requests/s) | 260 | 262 | 490 |

### Hold and checkout, timed separately

Middle result of 5 runs each, on the same machine.

| | Before the pool | After the pool |
|---|---|---|
| Hold p95 | 369 ms | 179 ms |
| Checkout p95 | 277 ms | 97 ms |

### What I found

- The load test showed that when a buyer gets access to the purchasing floor, a typical request is really fast (125 ms). However, the slowest 5% of the entire process from entering the queue to purchase took 4 seconds or more, which highlights that the majority of latency is getting a buyer to connect to the server.
- From testing and timing postgres (getting a connection from server to purchase) on its own, getting a single connection takes around 1.7ms whereas if we were to reuse the connection, it would take around 0.05ms. So we decided to implement a pool of connections to decrease the latency of a buyer being able to select a seat and purchase it. 
- although this reduced overall request and visit times by approximately 50%, the request times and visit times are relatively the same ratio. the bottleneck is still the time it takes for a buyer to get a connection to the server in order to select a seat to purchase. 

## What happens if Redis dies?

I sent 1,000 buyers after 50 seats and killed Redis while they were still arriving. You can repeat it with `bash load/kill_redis.sh` (it needs Docker and [k6](https://k6.io)).

| | Run 1 | Run 2 | Run 3 | Run 4 |
|---|---|---|---|---|
| Seats sold / sold twice | 50 / 0 | 50 / 0 | 50 / 0 | 50 / 0 |
| Checkouts refused by Postgres | 8 | 12 | 15 | 0 |
| Crashes | 0 | 0 | 0 | 0 |

- **The sale carries on.** Without Redis there are no holds, so the API skips the hold check and several buyers can reach checkout for the same seat.
- **Postgres stops the double sales.** The unique index `one_active_ticket_per_seat` lets one buyer have the seat and refuses the rest. Tickets are inserted before the card is charged, so refused buyers never pay.
- **It found a real bug.** My code handled Redis being gone (`ConnectionError`), but not Redis failing to answer (`TimeoutError`), so 6 requests crashed in one early run. My tests had only faked the first kind. The API now handles both, and the four runs above are from after the fix.
- **Still to improve:** a few buyers waited about 5 seconds, which is how long the API waits for a dead Redis before giving up.
