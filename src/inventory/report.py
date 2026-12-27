"""Muestra en consola un resumen de los indicadores."""

from collections import Counter

import psycopg

from inventory import analytics, repository
from inventory.load import database_url


def _clp(value: int) -> str:
    return "$" + f"{value:,}".replace(",", ".")


def main() -> None:
    with psycopg.connect(database_url()) as connection:
        as_of = repository.fetch_last_date(connection)
        if as_of is None:
            raise SystemExit("La base no tiene movimientos.")
        metrics = analytics.compute(
            repository.fetch_products(connection),
            repository.fetch_daily_movements(connection),
            as_of,
        )

    total = sum(m.value for m in metrics)
    inactive = [m for m in metrics if m.inactive]
    excess = sum(m.excess_value for m in metrics)
    print(f"Fecha de corte: {as_of} (datos sintéticos)")
    print(f"Inventario a costo: {_clp(total)}")
    print(f"Sin salidas en {analytics.INACTIVE_DAYS} días: "
          f"{len(inactive)} productos, {_clp(sum(m.value for m in inactive))}")
    print(f"Excedente sobre el nivel objetivo: {_clp(excess)}")

    by_category = Counter()
    for m in metrics:
        by_category[m.product.category] += m.value
    print("\nValor por categoría")
    for category, value in by_category.most_common():
        print(f"  {category:<36}{_clp(value):>14}")

    print("\nMatriz ABC/XYZ (cantidad de productos)")
    matrix = Counter(m.abc + m.xyz for m in metrics)
    for abc in "ABC":
        print("  " + "  ".join(f"{abc}{x}: {matrix[abc + x]:>3}" for x in "XYZ"))

    suggestions = analytics.purchase_priority(metrics)
    print(f"\nCompras sugeridas: {len(suggestions)} (primeras 10)")
    for m in suggestions[:10]:
        coverage = "s/d" if m.coverage_days is None else f"{m.coverage_days:.0f}"
        kind = "crítico" if m.product.is_critical else ""
        print(f"  {m.product.sku}  stock {m.stock:>3}  cobertura {coverage:>3} d"
              f"  comprar {m.suggested_quantity:>3}  {m.abc}{m.xyz} {kind}")


if __name__ == "__main__":
    main()
