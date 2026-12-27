"""Integra la carga con PostgreSQL usando un esquema temporal."""

from collections import defaultdict

import psycopg
import pytest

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
