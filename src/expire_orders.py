import os
import time

import psycopg

def expire_stale_orders(conn):
    result = conn.execute("""
        UPDATE orders SET status = 'expired' WHERE status = 'pending' AND created_at < now() - interval '11 minutes'
    """)
    return result.rowcount