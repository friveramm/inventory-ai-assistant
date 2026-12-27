"""Aplica las reglas de negocio que comparten la API y el agente."""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from inventory import analytics, repository
from inventory.models import Base, Category, Movement, Product, Supplier


class NotFound(Exception):
    """El recurso solicitado no existe."""


class Conflict(Exception):
    """La operación contradice el estado actual del inventario."""


@dataclass(frozen=True)
class ProductStock:
    product: Product
    stock: int


@dataclass(frozen=True)
class Snapshot:
    as_of: date
    metrics: list[analytics.Metrics]


def list_all(session: Session, model: type[Base]) -> list:
    return list(session.scalars(select(model).order_by(model.name)))


def _flush_unique(session: Session, message: str) -> None:
    try:
        session.flush()
    except IntegrityError as error:
        raise Conflict(message) from error


def create_named(session: Session, item: Category | Supplier):
    session.add(item)
    _flush_unique(session, "Ya existe un registro con ese nombre.")
    return item


def search_products(
    session: Session,
    text: str | None = None,
    category_id: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[ProductStock]:
    query = select(Product).order_by(Product.sku).limit(limit).offset(offset)
    if text:
        query = query.where(or_(
            Product.sku.icontains(text, autoescape=True),
            Product.name.icontains(text, autoescape=True),
        ))
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    products = list(session.scalars(query))
    stock = repository.fetch_stock(session, [p.id for p in products])
    return [ProductStock(p, stock[p.id]) for p in products]


def get_product(session: Session, product_id: int) -> ProductStock:
    product = session.get(Product, product_id)
    if product is None:
        raise NotFound("El producto no existe.")
    stock = repository.fetch_stock(session, [product_id])
    return ProductStock(product, stock[product_id])


def save_product(
    session: Session, values: dict, product_id: int | None = None
) -> ProductStock:
    """Crea un producto o modifica solo los campos recibidos."""
    for model, key, message in (
        (Category, "category_id", "La categoría no existe."),
        (Supplier, "supplier_id", "El proveedor no existe."),
    ):
        if key in values and session.get(model, values[key]) is None:
            raise NotFound(message)
    if product_id is None:
        product = Product(**values)
        session.add(product)
    else:
        product = get_product(session, product_id).product
        for key, value in values.items():
            setattr(product, key, value)
    _flush_unique(session, "Ya existe un producto con ese SKU.")
    return get_product(session, product.id)


def list_movements(
    session: Session,
    product_id: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Movement]:
    query = (
        select(Movement)
        .order_by(Movement.moved_at.desc(), Movement.id.desc())
        .limit(limit)
        .offset(offset)
    )
    if product_id is not None:
        query = query.where(Movement.product_id == product_id)
    return list(session.scalars(query))


def register_movement(
    session: Session,
    product_id: int,
    kind: str,
    quantity: int,
    request_id: UUID,
) -> tuple[Movement, int]:
    """Registra un movimiento y devuelve también el stock resultante.

    Bloquea el producto para que dos salidas simultáneas no dejen stock
    negativo. Repetir la misma solicitud no duplica el movimiento.
    """
    locked = session.scalar(
        select(Product.id).where(Product.id == product_id).with_for_update()
    )
    if locked is None:
        raise NotFound("El producto no existe.")
    stock = repository.fetch_stock(session, [product_id])[product_id]

    previous = session.scalar(
        select(Movement).where(Movement.request_id == request_id)
    )
    if previous is not None:
        same = (previous.product_id, previous.kind, previous.quantity) == (
            product_id, kind, quantity)
        if not same:
            raise Conflict("El identificador de solicitud ya fue usado.")
        return previous, stock

    resulting = stock + (-quantity if kind == "out" else quantity)
    if resulting < 0:
        raise Conflict(f"Stock insuficiente: hay {stock} unidades.")
    movement = Movement(
        product_id=product_id,
        kind=kind,
        quantity=quantity,
        moved_at=datetime.now().replace(microsecond=0),
        request_id=request_id,
    )
    session.add(movement)
    _flush_unique(session, "El identificador de solicitud ya fue usado.")
    return movement, resulting


def snapshot(session: Session) -> Snapshot:
    """Calcula los indicadores a la fecha del último movimiento."""
    as_of = repository.fetch_last_date(session) or date.today()
    return Snapshot(as_of, analytics.compute(
        repository.fetch_products(session),
        repository.fetch_daily_movements(session),
        as_of,
    ))
