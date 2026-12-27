"""Valida las entradas y define las respuestas de la API."""

from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

MAX_UNITS = 1_000_000
Id = Annotated[int, Field(ge=1, le=2_147_483_647)]
Name = Annotated[str, StringConstraints(
    strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00]+$")]
Sku = Annotated[str, StringConstraints(
    strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9-]{3,30}$")]
Cost = Annotated[int, Field(ge=1, le=1_000_000_000)]
Units = Annotated[int, Field(ge=0, le=MAX_UNITS)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CategoryIn(Input):
    name: Name


class CategoryOut(Output):
    id: int
    name: str


class SupplierIn(CategoryIn):
    lead_time_days: Annotated[int, Field(ge=1, le=365)]


class SupplierOut(CategoryOut):
    lead_time_days: int


class ProductIn(Input):
    sku: Sku
    name: Name
    category_id: Id
    supplier_id: Id
    unit_cost: Cost
    min_stock: Units = 0
    is_critical: bool = False


class ProductPatch(Input):
    sku: Sku = None
    name: Name = None
    category_id: Id = None
    supplier_id: Id = None
    unit_cost: Cost = None
    min_stock: Units = None
    is_critical: bool = None


class ProductOut(Output):
    id: int
    sku: str
    name: str
    category_id: int
    supplier_id: int
    unit_cost: int
    min_stock: int
    is_critical: bool
    stock: int


class MovementIn(Input):
    product_id: Id
    kind: Literal["in", "out", "adjustment"]
    quantity: Annotated[int, Field(ge=-MAX_UNITS, le=MAX_UNITS)]
    request_id: UUID

    @model_validator(mode="after")
    def check_sign(self) -> Self:
        if self.quantity == 0 or (
            self.kind != "adjustment" and self.quantity < 0
        ):
            raise ValueError("Solo los ajustes admiten cantidades negativas "
                             "y ninguna cantidad puede ser cero.")
        return self


class MovementOut(Output):
    id: int
    product_id: int
    kind: str
    quantity: int
    moved_at: datetime


class MovementCreated(MovementOut):
    resulting_stock: int


class IndicatorOut(Output):
    product_id: int
    sku: str
    name: str
    category: str
    is_critical: bool
    stock: int
    value: int
    consumption_value: int
    days_without_sales: int | None
    inactive: bool
    turnover: float | None
    coverage_days: float | None
    abc: str
    xyz: str
    reorder_point: int
    target_stock: int
    suggested_quantity: int
    excess_value: int
    lead_time_days: int
    unit_cost: int


class Indicators(BaseModel):
    as_of: date
    items: list[IndicatorOut]


class CategoryValue(BaseModel):
    name: str
    value: int
    excess_value: int


class PlanItemOut(BaseModel):
    product: IndicatorOut
    quantity: int
    cost: int


class PlanOut(BaseModel):
    as_of: date
    items: list[PlanItemOut]
    cost: int
    full_cost: int
    unfunded: int


class Summary(BaseModel):
    as_of: date
    products: int
    inventory_value: int
    inactive_products: int
    inactive_value: int
    excess_value: int
    purchases_suggested: int
    critical_at_risk: int
    categories: list[CategoryValue]


class Turn(Input):
    role: Literal["user", "assistant"]
    text: Annotated[str, Field(min_length=1, max_length=2000)]


class Question(Input):
    question: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=2, max_length=500)]
    history: Annotated[list[Turn], Field(max_length=6)] = []


class Evidence(Output):
    tool: str
    arguments: dict
    result: dict


class Answer(Output):
    """"source" vale "system" cuando el modelo no pudo responder."""

    text: str
    evidence: list[Evidence]
    source: Literal["model", "system"]
