"""Lee de PostgreSQL los datos que necesitan los indicadores y servicios."""

from datetime import date

from sqlalchemy import Date, case, cast, func, select, text
from sqlalchemy.orm import Session

from inventory import analytics
from inventory.models import Category, Movement, Product, Supplier


def fetch_products(session: Session) -> list[analytics.Product]:
    rows = session.execute(
        select(Product, Category.name, Supplier.lead_time_days)
        .join(Product.category)
        .join(Product.supplier)
        .order_by(Product.id)
    )
    return [
        analytics.Product(p.id, p.sku, p.name, category, int(p.unit_cost),
                          p.min_stock, p.is_critical, lead_time)
        for p, category, lead_time in rows
    ]


def fetch_daily_movements(session: Session) -> list[analytics.DailyMovement]:
    day = cast(Movement.moved_at, Date)
    is_out = Movement.kind == "out"
    rows = session.execute(
        select(
            Movement.product_id,
            day,
            func.sum(case((is_out, -Movement.quantity),
                          else_=Movement.quantity)),
            func.sum(case((is_out, Movement.quantity), else_=0)),
        ).group_by(Movement.product_id, day)
    )
    return [analytics.DailyMovement(*row) for row in rows]


def fetch_last_date(session: Session) -> date | None:
    return session.scalar(select(cast(func.max(Movement.moved_at), Date)))


def fetch_stock(session: Session, product_ids: list[int]) -> dict[int, int]:
    rows = session.execute(
        text("SELECT product_id, stock FROM product_stock "
             "WHERE product_id = ANY(:ids)"),
        {"ids": product_ids},
    )
    return {product_id: stock for product_id, stock in rows}
