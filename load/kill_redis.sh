#!/bin/bash
# Sell 50 seats to 1,000 buyers, and kill Redis while they are arriving

docker compose up -d --build
curl -s --retry 20 --retry-delay 1 --retry-all-errors http://127.0.0.1:8000/health
docker compose exec api .venv/bin/python load/seed.py
docker compose cp api:/app/load/event.json load/event.json

k6 run -e BUYERS=1000 -e OUTAGE=1 load/buyers.js &
sleep 0.5
docker compose kill redis
wait

docker compose exec api .venv/bin/python load/check.py
docker compose start redis
