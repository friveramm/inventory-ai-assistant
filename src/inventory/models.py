"""Define las tablas del inventario."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {str: Text}


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)


class Supplier(Base):
    __tablename__ = "suppliers"
    __table_args__ = (CheckConstraint("lead_time_days > 0"),)

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    lead_time_days: Mapped[int]


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("unit_cost > 0"),
        CheckConstraint("min_stock >= 0"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    sku: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 0))
    min_stock: Mapped[int]
    is_critical: Mapped[bool]

    category: Mapped[Category] = relationship()
    supplier: Mapped[Supplier] = relationship()


class Movement(Base):
    __tablename__ = "movements"
    __table_args__ = (
        CheckConstraint("kind IN ('in', 'out', 'adjustment')"),
        CheckConstraint(
            "quantity <> 0 AND (kind = 'adjustment' OR quantity > 0)"
        ),
        Index("movements_product_date", "product_id", "moved_at"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    kind: Mapped[str]
    quantity: Mapped[int]
    moved_at: Mapped[datetime]
    request_id: Mapped[UUID | None] = mapped_column(unique=True)
