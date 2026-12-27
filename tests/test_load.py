"""Integra la carga con PostgreSQL usando un esquema temporal."""

from collections import defaultdict

import psycopg
import pytest

from inventory import analytics, repository
from inventory.load import database_url, load
from inventory.synthetic import generate


@pytest.fixture
def connection():
    try:
        connection = psycopg.connect(database_url())
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL no está disponible")
    # La transacción externa se revierte y no deja rastro en la base.
    connection.execute("CREATE SCHEMA test_load")
    connection.execute("SET LOCAL search_path TO test_load")
    yield connection
    connection.rollback()
    connection.close()


def test_load_is_idempotent_and_stock_matches(connection):
    dataset = generate()
    assert load(connection, dataset) is True
    assert load(connection, dataset) is False

    count = connection.execute("SELECT count(*) FROM movements").fetchone()[0]
    assert count == len(dataset.movements)

    expected = defaultdict(int)
    for product_id, kind, quantity, _ in dataset.movements:
        expected[product_id] += -quantity if kind == "out" else quantity
    rows = connection.execute("SELECT product_id, stock FROM product_stock")
    assert dict(rows.fetchall()) == dict(expected)


def test_metrics_agree_with_independent_sql(connection):
    load(connection, generate())
    as_of = repository.fetch_last_date(connection)
    metrics = analytics.compute(
        repository.fetch_products(connection),
        repository.fetch_daily_movements(connection),
        as_of,
    )

    value = connection.execute("""
        SELECT sum(s.stock * p.unit_cost)::bigint
        FROM product_stock s JOIN products p ON p.id = s.product_id
    """).fetchone()[0]
    assert sum(m.value for m in metrics) == value

    consumption = connection.execute("""
        SELECT sum(m.quantity * p.unit_cost)::bigint
        FROM movements m JOIN products p ON p.id = m.product_id
        WHERE m.kind = 'out' AND m.moved_at::date > %s - 365
    """, (as_of,)).fetchone()[0]
    assert sum(m.consumption_value for m in metrics) == consumption

    inactive = connection.execute("""
        SELECT count(*) FROM product_stock s
        WHERE s.stock > 0 AND NOT EXISTS (
            SELECT 1 FROM movements m
            WHERE m.product_id = s.product_id AND m.kind = 'out'
              AND m.moved_at::date > %s - 180)
    """, (as_of,)).fetchone()[0]
    assert sum(m.inactive for m in metrics) == inactive
