import json 
import os
import sys

import psycopg

with open("load/event.json") as f:
    seat_ids = json.load(f)['seat_ids']

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    rows = conn.execute(
        """
        SELECT seat_id, count(*) FROM tickets
        WHERE status = 'active' and seat_id = ANY(%s)
        GROUP by seat_id
        """, 
        (seat_ids,),
    ).fetchall()

    sold_twice = [row[0] for row in rows if row[1] > 1]
    print(f"{len(rows)} were sold, {len(sold_twice)} were sold twice")

    if (not rows) or sold_twice:
        sys.exit(1)