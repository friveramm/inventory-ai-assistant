from inventory.analytics import Metrics, Product
from inventory.savings import purchase_plan, releasable_capital, stockout_risks


def metric(id, *, critical=False, stock=0, coverage=0.0, lead=10, cost=100,
           point=10, suggested=30, excess=0):
    product = Product(id, f"FIL-{id:04d}", "Filtro", "Filtros", cost, 0,
                      critical, lead)
    return Metrics(product, stock, stock * cost, 0, 0, False, 1.0, coverage,
                   "A", "X", point, point, suggested, excess)


def bought(plan):
    return {i.metrics.product.id: i.quantity for i in plan.items}


def test_releasable_capital_orders_by_amount():
    found = releasable_capital(
        [metric(1, excess=5), metric(2), metric(3, excess=9)])
    assert [m.product.id for m in found] == [3, 1]


def test_stockout_risk_compares_coverage_with_lead_time():
    found = stockout_risks([
        metric(1, coverage=9), metric(2, coverage=10),
        metric(3, coverage=2), metric(4, coverage=9, critical=True),
        metric(5, coverage=None), metric(6, coverage=None, critical=True),
    ])
    assert [m.product.id for m in found] == [6, 4, 3, 1]


def test_plan_without_budget_buys_everything():
    plan = purchase_plan([metric(1), metric(2, critical=True)])
    assert bought(plan) == {2: 30, 1: 30}
    assert plan.cost == plan.full_cost == 6_000
    assert plan.unfunded == []


def test_plan_covers_reorder_points_before_filling_up():
    metrics = [metric(1), metric(2, critical=True)]
    # 25 unidades: 10 para cada punto de reorden y 5 más para el crítico.
    plan = purchase_plan(metrics, 2_599)
    assert bought(plan) == {2: 15, 1: 10}
    assert plan.cost == 2_500


def test_insufficient_budget_reports_unfunded_products():
    plan = purchase_plan([metric(1), metric(2, critical=True)], 700)
    assert bought(plan) == {2: 7}
    assert [m.product.id for m in plan.unfunded] == [1]
    assert purchase_plan([metric(1)], 0).items == []
