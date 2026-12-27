from datetime import date, timedelta

from inventory.analytics import (
    DailyMovement,
    Product,
    classify_abc,
    classify_xyz,
    compute,
    purchase_priority,
    reorder_point,
)

AS_OF = date(2026, 11, 30)


def product(id=1, critical=False, min_stock=0, lead=4, cost=100):
    return Product(id, f"SKU-{id}", "Repuesto", "Filtros", cost, min_stock,
                   critical, lead)


def history(opening, daily_out, days, product_id=1):
    start = AS_OF - timedelta(days=days - 1)
    return [
        DailyMovement(product_id, start + timedelta(days=n),
                      (opening if n == 0 else 0) - daily_out, daily_out)
        for n in range(days)
    ]


def test_abc_uses_cumulative_share():
    assert classify_abc({1: 80, 2: 15, 3: 5, 4: 0}) == {
        1: "A", 2: "B", 3: "C", 4: "C",
    }


def test_xyz_thresholds():
    assert classify_xyz([10] * 12) == "X"
    assert classify_xyz([0, 20] * 6) == "Y"
    assert classify_xyz([0] * 11 + [12]) == "Z"
    assert classify_xyz([0] * 12) == "Z"


def test_reorder_point_with_constant_demand():
    assert reorder_point(product(lead=4), [2] * 90) == 8
    assert reorder_point(product(critical=True, min_stock=20), [2] * 90) == 20


def test_compute_matches_hand_calculation():
    # 100 unidades iniciales y 1 salida diaria durante 90 días.
    [m] = compute([product()], history(100, 1, 90), AS_OF)

    assert m.stock == 10
    assert m.value == 1_000
    assert m.coverage_days == 10
    # Los saldos van de 99 a 10: promedio 54,5.
    assert round(m.turnover, 4) == round(90 / 54.5 * 365 / 90, 4)
    assert m.reorder_point == 4
    assert m.suggested_quantity == 0
    assert m.excess_value == 0
    assert not m.inactive


def test_low_stock_suggests_up_to_target():
    [m] = compute([product(lead=20)], history(100, 1, 90), AS_OF)
    assert m.reorder_point == 20
    assert m.suggested_quantity == 20 + 30 - 10


def test_product_without_sales_is_inactive_and_excess():
    movements = [DailyMovement(1, AS_OF - timedelta(days=200), 5, 0)]
    [m] = compute([product()], movements, AS_OF)
    assert m.inactive
    assert m.coverage_days is None
    assert m.excess_value == 500


def test_movements_after_cutoff_are_ignored():
    movements = [
        DailyMovement(1, AS_OF, 5, 0),
        DailyMovement(1, AS_OF + timedelta(days=1), 50, 0),
    ]
    assert compute([product()], movements, AS_OF)[0].stock == 5


def test_critical_products_are_bought_first():
    products = [product(1, lead=30), product(2, critical=True, lead=30)]
    movements = history(95, 1, 90, 1) + history(100, 1, 90, 2)
    ordered = purchase_priority(compute(products, movements, AS_OF))
    assert [m.product.id for m in ordered] == [2, 1]
