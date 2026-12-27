"""Calcula los indicadores de inventario a partir del historial diario.

Las funciones son puras: no consultan la base. Las fórmulas están
documentadas en docs/indicadores.md.
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean, pstdev

TURNOVER_DAYS = 365
DEMAND_DAYS = 90
INACTIVE_DAYS = 180
REVIEW_DAYS = 30
BUCKETS, BUCKET_DAYS = 12, 30
ABC_LIMITS = (0.80, 0.95)
XYZ_LIMITS = (0.5, 1.0)
Z_CRITICAL, Z_REGULAR = 2.05, 1.28


@dataclass(frozen=True)
class Product:
    id: int
    sku: str
    name: str
    category: str
    unit_cost: int
    min_stock: int
    is_critical: bool
    lead_time_days: int


@dataclass(frozen=True)
class DailyMovement:
    product_id: int
    day: date
    net: int
    units_out: int


@dataclass(frozen=True)
class Metrics:
    product: Product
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


def classify_abc(values: dict[int, int]) -> dict[int, str]:
    """Asigna la clase según la participación acumulada previa al producto."""
    total = sum(values.values())
    classes, accumulated = {}, 0
    for key, value in sorted(values.items(), key=lambda item: (-item[1], item[0])):
        share = accumulated / total if total else 1.0
        if value == 0:
            classes[key] = "C"
        elif share < ABC_LIMITS[0]:
            classes[key] = "A"
        elif share < ABC_LIMITS[1]:
            classes[key] = "B"
        else:
            classes[key] = "C"
        accumulated += value
    return classes


def classify_xyz(bucket_demand: list[int]) -> str:
    """Clasifica por coeficiente de variación; sin demanda corresponde Z."""
    mean = fmean(bucket_demand)
    if mean == 0:
        return "Z"
    variation = pstdev(bucket_demand) / mean
    if variation <= XYZ_LIMITS[0]:
        return "X"
    return "Y" if variation <= XYZ_LIMITS[1] else "Z"


def reorder_point(product: Product, daily_demand: list[int]) -> int:
    """Demanda durante el plazo más stock de seguridad.

    Los repuestos críticos nunca bajan de su stock mínimo configurado.
    """
    z = Z_CRITICAL if product.is_critical else Z_REGULAR
    lead = product.lead_time_days
    point = math.ceil(
        fmean(daily_demand) * lead + z * pstdev(daily_demand) * math.sqrt(lead)
    )
    return max(point, product.min_stock) if product.is_critical else point


def _days_until(as_of: date, days: int) -> list[date]:
    return [as_of - timedelta(days=n) for n in range(days - 1, -1, -1)]


def compute(
    products: list[Product],
    movements: list[DailyMovement],
    as_of: date,
) -> list[Metrics]:
    """Evalúa todos los productos a la fecha de corte indicada."""
    history: dict[int, dict[date, DailyMovement]] = {p.id: {} for p in products}
    first_day = as_of
    for movement in movements:
        if movement.day <= as_of:
            history[movement.product_id][movement.day] = movement
            first_day = min(first_day, movement.day)
    observed = (as_of - first_day).days + 1

    partial, consumption = [], {}
    for product in products:
        days = history[product.id]
        stock = sum(m.net for m in days.values())

        def sold(span: int) -> list[int]:
            return [
                days[d].units_out if d in days else 0
                for d in _days_until(as_of, span)
            ]

        year = _days_until(as_of, min(TURNOVER_DAYS, observed))
        running = stock - sum(days[d].net for d in year if d in days)
        levels = []
        for day in year:
            running += days[day].net if day in days else 0
            levels.append(running)
        units = sum(sold(len(year)))
        average = fmean(levels)

        recent = sold(min(DEMAND_DAYS, observed))
        daily = fmean(recent)
        horizon = sold(BUCKETS * BUCKET_DAYS)
        buckets = [
            sum(horizon[i:i + BUCKET_DAYS])
            for i in range(0, len(horizon), BUCKET_DAYS)
        ]
        point = reorder_point(product, recent)
        target = point + math.ceil(daily * REVIEW_DAYS)

        consumption[product.id] = units * product.unit_cost
        last_sale = max((d for d, m in days.items() if m.units_out), default=None)
        idle = (as_of - last_sale).days if last_sale else None

        partial.append(dict(
            product=product,
            stock=stock,
            value=stock * product.unit_cost,
            consumption_value=consumption[product.id],
            days_without_sales=idle,
            inactive=stock > 0 and (idle is None or idle >= INACTIVE_DAYS),
            turnover=(
                units / average * TURNOVER_DAYS / len(year) if average else None
            ),
            coverage_days=stock / daily if daily else None,
            xyz=classify_xyz(buckets),
            reorder_point=point,
            target_stock=target,
            suggested_quantity=target - stock if stock <= point else 0,
            excess_value=max(0, stock - target) * product.unit_cost,
        ))

    abc = classify_abc(consumption)
    return [Metrics(abc=abc[row["product"].id], **row) for row in partial]


def purchase_priority(metrics: list[Metrics]) -> list[Metrics]:
    """Ordena por criticidad, cobertura y clase ABC."""
    return sorted(
        (m for m in metrics if m.suggested_quantity > 0),
        key=lambda m: (
            not m.product.is_critical,
            math.inf if m.coverage_days is None else m.coverage_days,
            m.abc,
            m.product.id,
        ),
    )
