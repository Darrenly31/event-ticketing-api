import json 
import os
import sys 

import psycopg

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    existing = conn.execute("SELECT count(*) FROM events").fetchone()[0]
    if "--once" in sys.argv and existing > 0:
        print("There's already an event, so nothing to add")
        sys.exit(0)
        
    event_id = conn.execute(
        """INSERT INTO events DEFAULT VALUES RETURNING id"""
    ).fetchone()[0]

    seat_ids = []
    for i in range(50):
        seat_id = conn.execute("""
            INSERT INTO seats (event_id, section, row_label, number) VALUES (%s, %s, %s, %s) RETURNING id""",
            (event_id, "A", "ZZ", i)).fetchone()[0]

        seat_ids.append(seat_id)

    with open("load/event.json", "w") as f:
        json.dump({"event_id": str(event_id), "seat_ids": seat_ids}, f)

    print(f"Created event {event_id} with {len(seat_ids)} seats")