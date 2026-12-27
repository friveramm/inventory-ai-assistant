"""Integra migraciones, carga e indicadores con PostgreSQL."""

from collections import defaultdict
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text
from sqlalchemy.orm import Session

from inventory import services
from inventory.db import migrate
from inventory.load import load
from inventory.migrations.versions import __path__ as versions
from inventory.models import Base
from inventory.synthetic import generate


def test_models_match_migrations(engine):
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []


def test_migration_adopts_a_previous_database(empty_engine):
    source = Path(next(iter(versions)), "0001_initial.py")
    scope: dict = {}
    exec(source.read_text(encoding="utf-8"), scope)
    with empty_engine.begin() as connection:
        for statement in scope["SCHEMA"].split(";"):
            if statement.strip():
                connection.execute(text(statement))
        connection.execute(text("INSERT INTO categories VALUES (7, 'Previa')"))
    migrate(empty_engine)
    with empty_engine.begin() as connection:
        new_id = connection.scalar(text(
            "INSERT INTO categories (name) VALUES ('Nueva') RETURNING id"))
        assert new_id == 8


def test_load_is_idempotent_and_stock_matches(engine):
    dataset = generate()
    with Session(engine) as session:
        assert load(session, dataset) is False
        count = session.scalar(text("SELECT count(*) FROM movements"))
        assert count == len(dataset.movements)

        expected = defaultdict(int)
        for product_id, kind, quantity, _ in dataset.movements:
            expected[product_id] += -quantity if kind == "out" else quantity
        rows = session.execute(
            text("SELECT product_id, stock FROM product_stock"))
        assert {key: stock for key, stock in rows} == dict(expected)


def test_metrics_agree_with_independent_sql(engine):
    with Session(engine) as session:
        current = services.snapshot(session)
        metrics, cutoff = current.metrics, {"as_of": current.as_of}

        assert sum(m.value for m in metrics) == session.scalar(text("""
            SELECT sum(s.stock * p.unit_cost)::bigint
            FROM product_stock s JOIN products p ON p.id = s.product_id
        """))
        assert sum(m.consumption_value for m in metrics) == session.scalar(
            text("""
                SELECT sum(m.quantity * p.unit_cost)::bigint
                FROM movements m JOIN products p ON p.id = m.product_id
                WHERE m.kind = 'out'
                  AND m.moved_at::date > CAST(:as_of AS date) - 365
            """), cutoff)
        assert sum(m.inactive for m in metrics) == session.scalar(text("""
            SELECT count(*) FROM product_stock s
            WHERE s.stock > 0 AND NOT EXISTS (
                SELECT 1 FROM movements m
                WHERE m.product_id = s.product_id AND m.kind = 'out'
                  AND m.moved_at::date > CAST(:as_of AS date) - 180)
        """), cutoff)
