"""Prueba el agente con un modelo simulado, sin Ollama."""

import asyncio
import json
from datetime import date

import pytest
from strands.models import Model

from inventory import agent
from inventory.agent import ask, find_unverified
from inventory.analytics import DailyMovement, Product, compute
from inventory.services import Snapshot
from inventory.tools import Evidence, Toolbox, build_tools

AS_OF = date(2026, 11, 30)


@pytest.fixture
def snapshot():
    products = [
        Product(1, "SEN-0001", "Sensor A", "Sensores", 1_000, 0, True, 10),
        Product(2, "FUS-0002", "Fusible B", "Protecciones eléctricas", 500, 0,
                False, 10),
    ]
    movements = [
        DailyMovement(1, date(2026, 9, 1), 91, 0),
        *(DailyMovement(1, date(2026, 9, d), -3, 3) for d in range(2, 31)),
        DailyMovement(2, date(2026, 1, 1), 40, 0),
    ]
    return Snapshot(AS_OF, compute(products, movements, AS_OF))


class ScriptedModel(Model):
    """Emite en orden llamadas a herramientas o textos definidos."""

    def __init__(self, *steps):
        self.steps = list(steps)
        self.requests = []

    def update_config(self, **_):
        pass

    def get_config(self):
        return {}

    def structured_output(self, *_, **__):
        raise NotImplementedError

    async def stream(self, messages, *_, **__):
        self.requests.append(json.dumps(messages))
        step = self.steps.pop(0) if len(self.steps) > 1 else self.steps[0]
        yield {"messageStart": {"role": "assistant"}}
        if isinstance(step, str):
            start, delta, reason = {}, {"text": step}, "end_turn"
        else:
            name, arguments = step
            start = {"toolUse": {
                "name": name, "toolUseId": f"id{len(self.requests)}"}}
            delta = {"toolUse": {"input": json.dumps(arguments)}}
            reason = "tool_use"
        yield {"contentBlockStart": {"start": start}}
        yield {"contentBlockDelta": {"delta": delta}}
        yield {"contentBlockStop": {}}
        yield {"messageStop": {"stopReason": reason}}


def test_answer_uses_tool_results(snapshot):
    model = ScriptedModel(
        ("capital_liberable", {"cantidad": 3}),
        "Revisa FUS-0002: $20.000 de excedente.",
    )
    answer = ask("¿Dónde ahorro?", snapshot, model=model)
    [evidence] = answer.evidence
    assert evidence.tool == "capital_liberable"
    assert evidence.result["excedente_total"] == "$20.000"
    assert "$20.000" in model.requests[1]
    assert answer.source == "model"


def test_invented_figures_are_never_delivered(snapshot):
    model = ScriptedModel(
        ("resumen_inventario", {}), "Compra SEN-9999 por $123.456.")
    answer = ask("¿Qué compro?", snapshot, model=model)
    assert answer.source == "system"
    assert "$123.456" not in answer.text
    assert "$24.000" in answer.text


def test_invented_figures_can_be_corrected(snapshot):
    model = ScriptedModel(
        ("resumen_inventario", {}), "Son $123.456.", "Son $24.000.")
    answer = ask("¿Total?", snapshot, model=model)
    assert "$123.456" in model.requests[-1]
    assert (answer.text, answer.source) == ("Son $24.000.", "model")


def test_internal_key_is_not_shown_as_heading(snapshot):
    model = ScriptedModel("Total.\n**recomendacion**: Comprar.")
    answer = ask("¿Qué hago?", snapshot, model=model)
    assert answer.text == "Total.\n**Recomendación**: Comprar."


def test_history_reaches_the_model(snapshot):
    model = ScriptedModel("Hola.")
    ask("¿Y ahora?", snapshot, [("user", "antes"), ("assistant", "sí")], model)
    assert "antes" in model.requests[0]


def test_endless_tool_calls_are_stopped(snapshot):
    model = ScriptedModel(("resumen_inventario", {}))
    assert ask("¿Total?", snapshot, model=model).source == "system"
    assert len(model.requests) == 5


class BrokenModel(ScriptedModel):
    async def stream(self, *_, **__):
        raise ValueError("detalle interno")
        yield


class SlowModel(ScriptedModel):
    async def stream(self, *_, **__):
        yield {"messageStart": {"role": "assistant"}}
        yield {"contentBlockStart": {"start": {}}}
        while True:
            await asyncio.sleep(0.01)
            yield {"contentBlockDelta": {"delta": {"text": "bla "}}}


@pytest.mark.parametrize("model", [
    BrokenModel(""), SlowModel(""), ScriptedModel(" "),
    ScriptedModel(("herramienta_inexistente", {})),
])
def test_any_model_failure_still_answers(snapshot, monkeypatch, model):
    monkeypatch.setattr(agent, "DEADLINE_SECONDS", 0.3)
    answer = ask("¿Total?", snapshot, model=model)
    assert answer.source == "system"
    assert "$24.000" in answer.text
    assert "detalle interno" not in answer.text


@pytest.mark.parametrize("name, arguments", [
    ("capital_liberable", {"cantidad": -5}),
    ("riesgo_de_quiebre", {"cantidad": 10**9}),
    ("plan_de_compra", {"presupuesto_clp": -1}),
    ("plan_de_compra", {"presupuesto_clp": 10**18}),
    ("productos_sin_salidas", {"dias": -1}),
    ("buscar_producto", {"texto": "%'; DROP TABLE products; --"}),
])
def test_tools_tolerate_unusual_arguments(snapshot, name, arguments):
    tools = {t.tool_name: t for t in build_tools(Toolbox(snapshot))}
    assert tools[name](**arguments)["recomendacion" if name not in (
        "buscar_producto",) else "productos"] is not None


def test_answers_with_an_empty_inventory():
    empty = Snapshot(AS_OF, [])
    assert ask("¿Total?", empty, model=BrokenModel("")).source == "system"


def test_rounded_amounts_are_not_accepted():
    evidence = [Evidence("x", {}, {"total": "$1.234.567", "dias": 7.2})]
    text = "Son $1.234.567, cerca de $1,2 millones, para 7,2 días."
    assert find_unverified(text, evidence, "") == ["$1,2 millones"]


@pytest.mark.parametrize("text, expected", [
    ("Llevan más de dos años sin moverse.", ["dos años"]),
    ("Alcanza para 3 semanas.", ["3 semanas"]),
    ("Vale $19M.", ["$19M"]),
    ("Rota 26 veces.", []),
    ("Con $2 millones compras 12 unidades.", []),
])
def test_deduced_periods_and_abbreviations(text, expected):
    evidence = [Evidence("x", {}, {"stock": 12, "rotacion": 26.0, "valor": "$19.014.510"})]
    question = "Tengo 2 millones de pesos, ¿qué compro?"
    assert find_unverified(text, evidence, question) == expected


def test_search_ignores_accents_and_rejects_blank(snapshot):
    box = Toolbox(snapshot)
    search = next(t for t in build_tools(box)
                  if t.tool_name == "buscar_producto")
    assert search(texto="ELECTRICAS")["encontrados"] == 1
    assert search(texto="  ")["encontrados"] == 0


def test_products_without_sales_respects_the_period(snapshot):
    box = Toolbox(snapshot)
    idle = next(t for t in build_tools(box)
                if t.tool_name == "productos_sin_salidas")
    assert idle(dias=61)["productos_sin_salidas"] == 2
    assert idle(dias=62)["productos_sin_salidas"] == 1
