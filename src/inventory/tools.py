"""Define las herramientas de solo lectura que puede usar el agente.

Operan sobre una fotografía de los indicadores: el modelo no recibe una
sesión de base de datos ni puede modificar el inventario. Los montos se
entregan ya formateados y la recomendación sale de reglas fijas, para que
el modelo solo tenga que comunicarlos.
"""

import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import wraps

from strands import tool

from inventory import savings
from inventory.analytics import Metrics
from inventory.services import Snapshot

MAX_ROWS = 10


@dataclass
class Evidence:
    tool: str
    arguments: dict
    result: dict


@dataclass
class Toolbox:
    snapshot: Snapshot
    evidence: list[Evidence] = field(default_factory=list)


def clp(value: int) -> str:
    return "$" + f"{value:,}".replace(",", ".")


def _days(value: float | None) -> int | str:
    """Redondea hacia abajo para no exagerar la cobertura."""
    return "sin demanda reciente" if value is None else int(value)


def _row(m: Metrics, **extra) -> dict:
    return {
        "producto": f"{m.product.sku} ({m.product.name})",
        "repuesto_critico": "sí" if m.product.is_critical else "no",
        "stock": m.stock,
        **extra,
    }


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _limit(value: int) -> int:
    return max(1, min(value, MAX_ROWS))


def _names(found: list[Metrics]) -> str:
    return ", ".join(m.product.sku for m in found)


def build_tools(box: Toolbox) -> list:
    """Crea las herramientas y registra cada resultado como evidencia."""
    metrics = box.snapshot.metrics

    def recorded(function: Callable[..., dict]):
        @wraps(function)
        def wrapper(**arguments) -> dict:
            result = {
                "datos_actualizados_al": box.snapshot.as_of.isoformat(),
                **function(**arguments),
            }
            box.evidence.append(
                Evidence(function.__name__, arguments, result))
            return result
        return tool(wrapper)

    @recorded
    def resumen_inventario() -> dict:
        """Entrega totales del inventario: valor total, excedente, valor sin
        movimiento, cantidad de compras sugeridas y valor por categoría.
        Sirve para preguntas generales, no para productos específicos.
        """
        by_category = Counter()
        for m in metrics:
            by_category[m.product.category] += m.value
        inactive = [m for m in metrics if m.inactive]
        plan = savings.purchase_plan(metrics)
        return {
            "productos": len(metrics),
            "valor_total": clp(sum(m.value for m in metrics)),
            "excedente_total": clp(sum(m.excess_value for m in metrics)),
            "productos_sin_salidas_180_dias": len(inactive),
            "valor_sin_salidas_180_dias": clp(sum(m.value for m in inactive)),
            "compras_sugeridas": len(plan.items),
            "costo_de_compras_sugeridas": clp(plan.full_cost),
            "valor_por_categoria": {
                name: clp(value) for name, value in by_category.most_common(MAX_ROWS)
            },
            "recomendacion": (
                "Frenar compras de los productos con excedente y destinar "
                "el dinero a las compras sugeridas, con los críticos primero."
            ),
        }

    @recorded
    def buscar_producto(texto: str) -> dict:
        """Busca productos y entrega su detalle: stock, costo, cobertura,
        punto de reorden y clase ABC/XYZ.

        Args:
            texto: SKU, nombre o categoría, por ejemplo "SEL-0084" o "sensor".
        """
        wanted = _plain(texto.strip())
        found = [m for m in metrics if wanted and wanted in _plain(
            f"{m.product.sku} {m.product.name} {m.product.category}")]
        return {"encontrados": len(found), "productos": [
            _row(
                m,
                categoria=m.product.category,
                costo_unitario=clp(m.product.unit_cost),
                valor_en_stock=clp(m.value),
                cobertura_dias=_days(m.coverage_days),
                plazo_proveedor_dias=m.product.lead_time_days,
                punto_de_reorden=m.reorder_point,
                compra_sugerida=m.suggested_quantity,
                excedente=clp(m.excess_value),
                clase=m.abc + m.xyz,
                recomendacion=(
                    f"Comprar {m.suggested_quantity} unidades."
                    if m.suggested_quantity
                    else "No comprar: tiene excedente." if m.excess_value
                    else "No requiere compra por ahora."
                ),
            ) for m in found[:MAX_ROWS]
        ]}

    @recorded
    def capital_liberable(cantidad: int = 5) -> dict:
        """Indica dónde ahorrar: productos con más dinero inmovilizado en
        stock sobre el nivel necesario (excedente).

        Args:
            cantidad: Número de productos a mostrar, máximo 10.
        """
        found = savings.releasable_capital(metrics)
        shown = found[:_limit(cantidad)]
        return {
            "excedente_total": clp(sum(m.excess_value for m in found)),
            "productos_con_excedente": len(found),
            "productos_mostrados": len(shown),
            "excedente_de_los_mostrados": clp(
                sum(m.excess_value for m in shown)),
            "productos": [_row(
                m,
                excedente=clp(m.excess_value),
                accion=(
                    "evaluar liquidación o devolución"
                    if m.inactive and not m.product.is_critical
                    else "no comprar hasta consumir el excedente"
                ),
            ) for m in shown],
            "recomendacion": (
                "No comprar estos productos hasta consumir el excedente."
                if shown else "No hay excedente que liberar."
            ),
        }

    @recorded
    def riesgo_de_quiebre(cantidad: int = 5) -> dict:
        """Indica qué repuestos se agotarían antes de que llegue una compra
        hecha hoy, con los críticos primero.

        Args:
            cantidad: Número de productos a mostrar, máximo 10.
        """
        found = savings.stockout_risks(metrics)
        critical = [m for m in found if m.product.is_critical]
        first = (critical or found)[:3]
        return {
            "productos_en_riesgo": len(found),
            "criticos_en_riesgo": len(critical),
            "productos": [_row(
                m,
                cobertura_dias=_days(m.coverage_days),
                plazo_proveedor_dias=m.product.lead_time_days,
            ) for m in found[:_limit(cantidad)]],
            "recomendacion": (
                f"Pedir primero {_names(first)} y consultar al proveedor si "
                "puede adelantar la entrega."
                if first else "No hay productos en riesgo."
            ),
        }

    @recorded
    def plan_de_compra(presupuesto_clp: int = 0) -> dict:
        """Indica qué comprar o reponer primero, cuántas unidades y cuánto
        cuesta. Con presupuesto, elige las compras que caben en ese monto.

        Args:
            presupuesto_clp: Monto máximo en pesos, por ejemplo 2000000 para
                dos millones. Usar 0 si la persona no indicó un monto.
        """
        budget = presupuesto_clp if presupuesto_clp > 0 else None
        plan = savings.purchase_plan(metrics, budget)
        result = {
            "costo_de_comprar_todo_lo_sugerido": clp(plan.full_cost),
            "productos_en_el_plan": len(plan.items),
            "costo_del_plan": clp(plan.cost),
        }
        if budget is not None:
            result |= {
                "presupuesto": clp(budget),
                "saldo_sin_usar": clp(budget - plan.cost),
                "productos_sin_financiar": len(plan.unfunded),
            }
        result["compras"] = [
            {"prioridad": number} | _row(
                item.metrics, comprar_unidades=item.quantity,
                costo=clp(item.cost))
            for number, item in enumerate(plan.items[:MAX_ROWS], start=1)
        ]
        first = [item.metrics for item in plan.items[:1]]
        result["recomendacion"] = (
            f"Comprar en el orden de prioridad, partiendo por {_names(first)}."
            if first else "Ninguna compra sugerida cabe en el presupuesto."
            if plan.unfunded else "No hay compras sugeridas."
        )
        return result

    @recorded
    def productos_sin_salidas(dias: int = 180) -> dict:
        """Lista productos con stock que no han tenido salidas en los últimos
        días indicados, ordenados por dinero detenido.

        Args:
            dias: Días sin salidas, por ejemplo 60 o 180.
        """
        dias = max(1, dias)
        found = sorted(
            (m for m in metrics if m.stock > 0 and (
                m.days_without_sales is None or m.days_without_sales >= dias)),
            key=lambda m: (-m.value, m.product.id),
        )
        return {
            "dias": dias,
            "productos_sin_salidas": len(found),
            "criticos_sin_salidas": sum(m.product.is_critical for m in found),
            "valor_detenido": clp(sum(m.value for m in found)),
            "productos": [_row(
                m,
                valor_en_stock=clp(m.value),
                dias_sin_salidas=(
                    "sin salidas registradas" if m.days_without_sales is None
                    else m.days_without_sales),
            ) for m in found[:MAX_ROWS]],
            "recomendacion": (
                "No comprar más de estos productos. Evaluar la venta o "
                "devolución de los no críticos y conservar los críticos."
                if found else "No hay productos detenidos en ese período."
            ),
        }

    @recorded
    def mayor_rotacion(cantidad: int = 5) -> dict:
        """Lista los productos con mayor rotación anual, es decir, los que
        más veces renuevan su stock.

        Args:
            cantidad: Número de productos a mostrar, máximo 10.
        """
        found = sorted(
            (m for m in metrics if m.turnover is not None),
            key=lambda m: (-m.turnover, m.product.id),
        )
        return {"productos": [
            _row(m, rotacion_anual=round(m.turnover, 1))
            for m in found[:_limit(cantidad)]
        ], "recomendacion": (
            "Vigilar su stock: una rotación alta puede indicar buena venta o "
            "poco inventario."
        )}

    return [
        resumen_inventario, buscar_producto, capital_liberable,
        riesgo_de_quiebre, plan_de_compra, productos_sin_salidas,
        mayor_rotacion,
    ]
