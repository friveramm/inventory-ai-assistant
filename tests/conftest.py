"""Entrega a cada prueba una base temporal copiada de una plantilla."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from inventory.db import make_engine, migrate
from inventory.load import load
from inventory.synthetic import generate


@pytest.fixture(scope="session")
def admin():
    engine = make_engine().execution_options(isolation_level="AUTOCOMMIT")
    try:
        engine.connect().close()
    except OperationalError:
        if os.environ.get("REQUIRE_DB"):
            raise
        pytest.skip("PostgreSQL no está disponible")
    yield engine
    engine.dispose()


def temporary_database(admin, template="template0"):
    name = f"inventory_test_{uuid4().hex}"
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name} TEMPLATE {template}"))
    engine = make_engine(admin.url.set(database=name))
    try:
        yield engine
    finally:
        engine.dispose()
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name}"))


@pytest.fixture
def empty_engine(admin):
    yield from temporary_database(admin)


@pytest.fixture(scope="session")
def template(admin):
    for engine in temporary_database(admin):
        migrate(engine)
        with Session(engine) as session, session.begin():
            load(session, generate())
        engine.dispose()
        yield engine.url.database


@pytest.fixture
def engine(admin, template):
    yield from temporary_database(admin, template)
