"""Ejecuta las migraciones con la conexión recibida o con la del proyecto."""

from alembic import context

from inventory.db import make_engine
from inventory.models import Base


def run(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


connection = context.config.attributes.get("connection")
if connection is not None:
    run(connection)
else:
    with make_engine().begin() as connection:
        run(connection)
