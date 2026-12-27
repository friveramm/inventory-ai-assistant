from collections import defaultdict
from datetime import timedelta

from inventory.synthetic import END_DATE, START_DATE, generate

DATASET = generate()


def test_generation_is_reproducible():
    assert generate() == DATASET
    assert generate(seed=1) != DATASET


def test_volumes():
    assert len(DATASET.categories) == 8
    assert len(DATASET.suppliers) == 15
    assert len(DATASET.products) == 150
    assert 9_000 <= len(DATASET.movements) <= 11_000


def test_stock_never_becomes_negative():
    stock = defaultdict(int)
    for product_id, kind, quantity, _ in sorted(
        DATASET.movements, key=lambda movement: movement[3]
    ):
        stock[product_id] += -quantity if kind == "out" else quantity
        assert stock[product_id] >= 0


def test_dates_stay_in_the_period():
    for *_, moment in DATASET.movements:
        assert START_DATE <= moment.date() <= END_DATE


def test_some_products_have_no_recent_sales():
    cutoff = END_DATE - timedelta(days=180)
    recent = {
        product_id
        for product_id, kind, _, moment in DATASET.movements
        if kind == "out" and moment.date() > cutoff
    }
    assert 0 < len(DATASET.products) - len(recent) < 40
