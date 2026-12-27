"""Aplica las migraciones y carga los datos sintéticos una sola vez."""

from sqlalchemy import insert, select, text
from sqlalchemy.orm import Session

from inventory.db import make_engine, migrate
from inventory.models import Base, Category, Movement, Product, Supplier
from inventory.synthetic import Dataset, generate

COLUMNS: dict[type[Base], tuple[str, ...]] = {
    Category: ("id", "name"),
    Supplier: ("id", "name", "lead_time_days"),
    Product: ("id", "sku", "name", "category_id", "supplier_id",
              "unit_cost", "min_stock", "is_critical"),
    Movement: ("product_id", "kind", "quantity", "moved_at"),
}


def load(session: Session, dataset: Dataset) -> bool:
    """Devuelve False, sin escribir datos, si la base ya tiene productos."""
    session.execute(text("LOCK TABLE products IN EXCLUSIVE MODE"))
    if session.scalar(select(Product.id).limit(1)) is not None:
        return False
    for model, columns in COLUMNS.items():
        table = model.__tablename__
        rows = getattr(dataset, table)
        session.execute(insert(model), [dict(zip(columns, r)) for r in rows])
        if "id" in columns:
            # Los identificadores explícitos no avanzan la secuencia.
            session.execute(text(
                f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                f"(SELECT max(id) FROM {table}))"
            ))
    return True


def main() -> None:
    engine = make_engine()
    migrate(engine)
    dataset = generate()
    with Session(engine) as session, session.begin():
        loaded = load(session, dataset)
    if loaded:
        print(f"Cargados {len(dataset.products)} productos y "
              f"{len(dataset.movements)} movimientos sintéticos.")
    else:
        print("La base ya tiene datos; no se modificaron.")


if __name__ == "__main__":
    main()
