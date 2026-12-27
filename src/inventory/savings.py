"""Convierte los indicadores en decisiones de ahorro y compra."""

import math
from dataclasses import dataclass

from inventory.analytics import Metrics, purchase_priority


@dataclass(frozen=True)
class PlanItem:
    metrics: Metrics
    quantity: int
    cost: int


@dataclass(frozen=True)
class PurchasePlan:
    items: list[PlanItem]
    cost: int
    full_cost: int
    unfunded: list[Metrics]


def releasable_capital(metrics: list[Metrics]) -> list[Metrics]:
    """Productos con excedente, de mayor a menor monto."""
    return sorted(
        (m for m in metrics if m.excess_value > 0),
        key=lambda m: (-m.excess_value, m.product.id),
    )


def stockout_risks(metrics: list[Metrics]) -> list[Metrics]:
    """Productos que se agotarían antes de recibir una compra hecha hoy.

    Sin demanda reciente solo cuentan los críticos sin stock.
    """
    def at_risk(m: Metrics) -> bool:
        if m.coverage_days is None:
            return m.product.is_critical and m.stock == 0
        return m.coverage_days < m.product.lead_time_days

    return sorted(
        filter(at_risk, metrics),
        key=lambda m: (
            not m.product.is_critical,
            (m.coverage_days or 0) - m.product.lead_time_days,
            m.product.id,
        ),
    )


def purchase_plan(
    metrics: list[Metrics], budget: int | None = None
) -> PurchasePlan:
    """Reparte el presupuesto por prioridad, en dos vueltas.

    La primera lleva cada producto a su punto de reorden y la segunda al
    nivel objetivo, para proteger más repuestos con el mismo monto.
    """
    wanted = purchase_priority(metrics)
    full_cost = sum(m.suggested_quantity * m.product.unit_cost for m in wanted)
    available = math.inf if budget is None else budget
    bought = {m.product.id: 0 for m in wanted}
    for limit in (
        lambda m: min(m.suggested_quantity, m.reorder_point - m.stock),
        lambda m: m.suggested_quantity,
    ):
        for m in wanted:
            missing = limit(m) - bought[m.product.id]
            if missing > 0:
                units = int(min(missing, available // m.product.unit_cost))
                bought[m.product.id] += units
                available -= units * m.product.unit_cost
    items = [
        PlanItem(m, bought[m.product.id],
                 bought[m.product.id] * m.product.unit_cost)
        for m in wanted if bought[m.product.id]
    ]
    return PurchasePlan(
        items=items,
        cost=sum(item.cost for item in items),
        full_cost=full_cost,
        unfunded=[m for m in wanted if not bought[m.product.id]],
    )
