from expire_orders import expire_stale_orders


def test_expire_old_pending_orders(conn):
    order_id = conn.execute("""
        INSERT INTO orders (created_at) VALUES (now() - interval '20 minutes') RETURNING id
    """).fetchone()[0]

    expire_stale_orders(conn)

    result = conn.execute("""
        SELECT status FROM orders WHERE id = (%s)
    """, (order_id,)).fetchone()[0]

    assert result == 'expired'

def test_pending_orders_within_10_minutes(conn):
    order_id = conn.execute("""
        INSERT INTO orders (created_at) VALUES (now() - interval '5 minutes') RETURNING id
    """).fetchone()[0]

    expire_stale_orders(conn)

    result = conn.execute("""
        SELECT status FROM orders WHERE id = (%s)
    """, (order_id,)).fetchone()[0]

    assert result == 'pending'

def test_paid_orders_cannot_expire(conn):
    order_id = conn.execute("""
        INSERT INTO orders (created_at, status) VALUES (now() - interval '30 minutes', 'paid') RETURNING id
    """).fetchone()[0]

    expire_stale_orders(conn)

    result = conn.execute("""
        SELECT status FROM orders WHERE id = (%s)
    """, (order_id,)).fetchone()[0]

    assert result == 'paid'