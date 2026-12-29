## EVENT TICKETING API 
I built a ticketing API that can't sell a seat twice. Redis holds seats while buyers pay, and a Postgres unique index makes the final guarantee. Retried payments only charge once. I load tested it with 1000 buyers on 50 seats, used a connection pool to cut p95 by about 50% for holds and 65% for checkouts, and CI repeats the test on every push. 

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
