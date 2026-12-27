"""Lee de PostgreSQL los datos que necesitan los indicadores."""

from datetime import date

import psycopg

from inventory.analytics import DailyMovement, Product


def fetch_products(connection: psycopg.Connection) -> list[Product]:
    rows = connection.execute("""
        SELECT p.id, p.sku, p.name, c.name, p.unit_cost::bigint,
               p.min_stock, p.is_critical, s.lead_time_days
        FROM products p
        JOIN categories c ON c.id = p.category_id
        JOIN suppliers s ON s.id = p.supplier_id
        ORDER BY p.id
    """)
    return [Product(*row) for row in rows]


def fetch_daily_movements(
    connection: psycopg.Connection,
) -> list[DailyMovement]:
    rows = connection.execute("""
        SELECT product_id, moved_at::date,
               SUM(CASE WHEN kind = 'out' THEN -quantity
                        ELSE quantity END)::integer,
               COALESCE(SUM(quantity) FILTER (WHERE kind = 'out'), 0)::integer
        FROM movements
        GROUP BY product_id, moved_at::date
    """)
    return [DailyMovement(*row) for row in rows]


def fetch_last_date(connection: psycopg.Connection) -> date | None:
    return connection.execute(
        "SELECT max(moved_at)::date FROM movements"
    ).fetchone()[0]
