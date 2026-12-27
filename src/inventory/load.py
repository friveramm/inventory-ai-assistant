"""Crea el esquema y carga los datos sintéticos una sola vez."""

import os
from pathlib import Path

import psycopg

from inventory.synthetic import Dataset, generate

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = (
    f"host={ROOT / '.pgrun'} port=54329 user=inventory dbname=inventory"
)
TABLES = {
    "categories": "id, name",
    "suppliers": "id, name, lead_time_days",
    "products": (
        "id, sku, name, category_id, supplier_id, unit_cost, "
        "min_stock, is_critical"
    ),
    "movements": "product_id, kind, quantity, moved_at",
}


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_URL)


def load(connection: psycopg.Connection, dataset: Dataset) -> bool:
    """Devuelve False, sin escribir datos, si la base ya tiene productos."""
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute((ROOT / "sql" / "schema.sql").read_text())
        cursor.execute("LOCK TABLE products IN EXCLUSIVE MODE")
        if cursor.execute("SELECT 1 FROM products LIMIT 1").fetchone():
            return False
        for table, columns in TABLES.items():
            with cursor.copy(f"COPY {table} ({columns}) FROM STDIN") as copy:
                for row in getattr(dataset, table):
                    copy.write_row(row)
    return True


def main() -> None:
    dataset = generate()
    with psycopg.connect(database_url()) as connection:
        loaded = load(connection, dataset)
    if loaded:
        print(f"Cargados {len(dataset.products)} productos y "
              f"{len(dataset.movements)} movimientos sintéticos.")
    else:
        print("La base ya tiene datos; no se modificó.")


if __name__ == "__main__":
    main()
