"""Configura la conexión a PostgreSQL y aplica las migraciones."""

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, Engine, create_engine

PROJECT = Path(__file__).resolve().parents[2]
MIGRATIONS = Path(__file__).resolve().parent / "migrations"
DEFAULT_URL = URL.create(
    "postgresql+psycopg",
    username="inventory",
    database="inventory",
    port=54329,
    query={"host": str(PROJECT / ".pgrun")},
)


def make_engine(url: str | URL | None = None) -> Engine:
    return create_engine(
        url or os.environ.get("DATABASE_URL") or DEFAULT_URL,
        pool_pre_ping=True,
    )


def migrate(engine: Engine) -> None:
    """Lleva el esquema a la última versión."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.set_main_option("path_separator", "os")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
