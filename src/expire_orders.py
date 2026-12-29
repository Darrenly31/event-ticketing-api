import os
import time

import psycopg


def expire_stale_orders(conn):
    result = conn.execute("""
        UPDATE orders SET status = 'expired' WHERE status = 'pending' AND created_at < now() - interval '11 minutes'
    """)
    return result.rowcount

if __name__ == "__main__":
    while True: 
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            result = expire_stale_orders(conn)
            print(f"{result} orders expired")

        time.sleep(59)


