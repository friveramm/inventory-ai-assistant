"""Genera datos sintéticos y reproducibles de repuestos industriales."""

import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

SEED = 42
START_DATE = date(2025, 12, 1)
END_DATE = date(2026, 11, 30)

# Categoría: prefijo de SKU, nombre base y rango de costo en CLP.
CATEGORIES = {
    "Rodamientos": ("ROD", "Rodamiento", 3_000, 90_000),
    "Filtros": ("FIL", "Filtro", 4_000, 60_000),
    "Correas de transmisión": ("COR", "Correa", 3_500, 45_000),
    "Sellos y juntas": ("SEL", "Sello", 500, 15_000),
    "Fusibles y protecciones eléctricas": ("FUS", "Fusible", 800, 35_000),
    "Sensores": ("SEN", "Sensor", 12_000, 180_000),
    "Lubricantes": ("LUB", "Lubricante", 5_000, 80_000),
    "Tornillería": ("TOR", "Perno", 50, 1_500),
}
SUPPLIER_COUNT = 15
PRODUCT_COUNT = 150

# Perfil de demanda: proporción de productos, peso relativo y unidades por salida.
PROFILES = {
    "fast": (0.20, 20.0, (1, 8)),
    "medium": (0.40, 6.0, (1, 5)),
    "slow": (0.28, 1.0, (1, 3)),
    "inactive": (0.12, 3.0, (1, 3)),
}
INACTIVE_AFTER = date(2026, 4, 30)
DEMAND_EVENTS = 9_900


@dataclass(frozen=True)
class Dataset:
    categories: list[tuple]
    suppliers: list[tuple]
    products: list[tuple]
    movements: list[tuple]


def _moment(rng: random.Random, day: date) -> datetime:
    return datetime.combine(day, time(rng.randint(8, 17), rng.randint(0, 59)))


def generate(seed: int = SEED) -> Dataset:
    """Simula un año de demanda y reposición sin permitir stock negativo."""
    rng = random.Random(seed)
    categories = [(i, name) for i, name in enumerate(CATEGORIES, start=1)]
    suppliers = [
        (i, f"Proveedor ficticio {i:02d}", rng.randint(3, 45))
        for i in range(1, SUPPLIER_COUNT + 1)
    ]

    profiles = [
        name
        for name, (share, _, _) in PROFILES.items()
        for _ in range(round(share * PRODUCT_COUNT))
    ]
    rng.shuffle(profiles)

    products = []
    for product_id, profile in enumerate(profiles, start=1):
        category_id, category = categories[(product_id - 1) % len(categories)]
        prefix, base, low, high = CATEGORIES[category]
        low_units, high_units = PROFILES[profile][2]
        min_stock = rng.randint(2, 6) * (low_units + high_units)
        products.append((
            product_id,
            f"{prefix}-{product_id:04d}",
            f"{base} modelo {product_id:04d}",
            category_id,
            rng.randint(1, SUPPLIER_COUNT),
            rng.randint(low, high),
            min_stock,
            rng.random() < 0.25,
        ))

    days = (END_DATE - START_DATE).days + 1
    inactive_days = (INACTIVE_AFTER - START_DATE).days + 1
    weights = [PROFILES[profile][1] for profile in profiles]
    demand: dict[date, list[int]] = {}
    for index in rng.choices(range(PRODUCT_COUNT), weights, k=DEMAND_EVENTS):
        span = inactive_days if profiles[index] == "inactive" else days
        day = START_DATE + timedelta(days=rng.randrange(span))
        demand.setdefault(day, []).append(index)

    stock = [0] * PRODUCT_COUNT
    pending: dict[date, list[tuple[int, int]]] = {}
    waiting: set[int] = set()
    movements = []

    def record(index: int, kind: str, quantity: int, moment: datetime) -> None:
        stock[index] += -quantity if kind == "out" else quantity
        movements.append((index + 1, kind, quantity, moment))

    for index, product in enumerate(products):
        opening = product[6] * rng.randint(2, 4)
        record(index, "in", opening, datetime.combine(START_DATE, time(7)))

    for offset in range(days):
        day = START_DATE + timedelta(days=offset)
        for index, quantity in pending.pop(day, []):
            record(index, "in", quantity, datetime.combine(day, time(7, 30)))
            waiting.discard(index)

        sales = sorted((_moment(rng, day), i) for i in demand.get(day, []))
        for moment, index in sales:
            low_units, high_units = PROFILES[profiles[index]][2]
            quantity = min(rng.randint(low_units, high_units), stock[index])
            if quantity:
                record(index, "out", quantity, moment)
            min_stock = products[index][6]
            if stock[index] <= min_stock and index not in waiting:
                lead_time = suppliers[products[index][4] - 1][2]
                arrival = day + timedelta(days=lead_time)
                order = min_stock * rng.randint(2, 5)
                pending.setdefault(arrival, []).append((index, order))
                waiting.add(index)

        if offset % 30 == 29:
            for index in rng.sample(range(PRODUCT_COUNT), 5):
                change = max(rng.choice((-2, -1, 1, 2)), -stock[index])
                if change:
                    record(index, "adjustment", change,
                           datetime.combine(day, time(18)))

    return Dataset(categories, suppliers, products, movements)
