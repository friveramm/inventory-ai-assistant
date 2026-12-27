from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from inventory import agent, api
from inventory.db import make_engine
from inventory.tools import Evidence

NEW_PRODUCT = {
    "sku": "fil-9001", "name": "Filtro de prueba", "category_id": 2,
    "supplier_id": 1, "unit_cost": 5000, "min_stock": 3, "is_critical": True,
}


@pytest.fixture
def client(engine, monkeypatch):
    monkeypatch.setattr(api, "engine", engine)
    return TestClient(api.app, base_url="http://localhost")


def move(client, product_id, kind, quantity, request_id=None):
    return client.post("/api/movements", json={
        "product_id": product_id, "kind": kind, "quantity": quantity,
        "request_id": str(request_id or uuid4()),
    })


@pytest.fixture
def product_id(client):
    return client.post("/api/products", json=NEW_PRODUCT).json()["id"]


def test_create_find_and_update_product(client):
    created = client.post("/api/products", json=NEW_PRODUCT)
    assert created.status_code == 201
    product = created.json()
    assert (product["sku"], product["stock"]) == ("FIL-9001", 0)

    [found] = client.get("/api/products", params={"search": "9001"}).json()
    assert found == product

    url = f"/api/products/{product['id']}"
    changed = client.patch(url, json={"min_stock": 9}).json()
    assert changed == {**product, "min_stock": 9}
    assert client.get(url).json() == changed


def test_product_errors(client):
    client.post("/api/products", json=NEW_PRODUCT)
    repeated = client.post("/api/products", json=NEW_PRODUCT)
    assert repeated.status_code == 409
    orphan = {**NEW_PRODUCT, "sku": "FIL-9002", "category_id": 999}
    assert client.post("/api/products", json=orphan).status_code == 404
    assert client.get("/api/products/99999").status_code == 404
    for bad in ({"unit_cost": 0}, {"unit_cost": None}, {"otro": 1}):
        assert client.patch("/api/products/1", json=bad).status_code == 422


def test_search_treats_wildcards_as_text(client):
    assert client.get("/api/products", params={"search": "%"}).json() == []


def test_categories_and_suppliers(client):
    assert len(client.get("/api/categories").json()) == 8
    assert client.post("/api/categories", json={"name": "Válvulas"}).status_code == 201
    assert client.post("/api/categories", json={"name": "Válvulas"}).status_code == 409
    supplier = {"name": "Proveedor nuevo", "lead_time_days": 5}
    assert client.post("/api/suppliers", json=supplier).status_code == 201


def test_movements_update_stock_and_history(client, product_id):
    assert move(client, product_id, "in", 10).json()["resulting_stock"] == 10
    assert move(client, product_id, "out", 4).json()["resulting_stock"] == 6
    assert move(client, product_id, "adjustment", -1).json()[
        "resulting_stock"] == 5
    assert client.get(f"/api/products/{product_id}").json()["stock"] == 5
    history = client.get("/api/movements", params={"product_id": product_id})
    assert [m["quantity"] for m in history.json()] == [-1, 4, 10]


def test_stock_cannot_become_negative(client, product_id):
    move(client, product_id, "in", 3)
    assert move(client, product_id, "out", 4).status_code == 409
    assert move(client, product_id, "adjustment", -4).status_code == 409
    assert client.get(f"/api/products/{product_id}").json()["stock"] == 3


@pytest.mark.parametrize("kind, quantity", [
    ("in", 0), ("in", -1), ("out", -1), ("robo", 1), ("in", 10**12),
])
def test_invalid_movements_are_rejected(client, kind, quantity):
    assert move(client, 1, kind, quantity).status_code == 422


def test_repeated_request_is_not_duplicated(client, product_id):
    key = uuid4()
    first = move(client, product_id, "in", 5, key)
    assert move(client, product_id, "in", 5, key).json() == first.json()
    assert move(client, product_id, "in", 6, key).status_code == 409
    assert client.get(f"/api/products/{product_id}").json()["stock"] == 5


def test_simultaneous_exits_respect_stock(client, product_id):
    move(client, product_id, "in", 5)
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(
            lambda _: move(client, product_id, "out", 1).status_code,
            range(12)))
    assert (codes.count(201), codes.count(409)) == (5, 7)
    assert client.get(f"/api/products/{product_id}").json()["stock"] == 0


def test_indicators_are_consistent(client):
    summary = client.get("/api/indicators/summary").json()
    items = client.get("/api/indicators/products").json()["items"]
    purchases = client.get("/api/indicators/purchases").json()["items"]
    assert summary["products"] == len(items) == 150
    assert summary["inventory_value"] == sum(i["value"] for i in items)
    assert summary["inventory_value"] == sum(
        c["value"] for c in summary["categories"])
    assert summary["purchases_suggested"] == len(purchases) > 0


def test_foreign_host_is_rejected(client):
    response = client.get("/api/categories", headers={"host": "example.com"})
    assert response.status_code == 400


def test_database_failure_hides_details(client, monkeypatch):
    broken = make_engine("postgresql+psycopg://nadie@127.0.0.1:1/nada")
    monkeypatch.setattr(api, "engine", broken)
    response = client.get("/api/categories")
    assert response.status_code == 503
    assert response.json() == {"detail": "La base de datos no está disponible."}


def test_assistant_returns_answer_with_evidence(client, monkeypatch):
    received = {}

    def fake_ask(question, snapshot, history):
        received.update(question=question, history=history)
        evidence = [Evidence("resumen_inventario", {}, {"productos": 150})]
        return agent.Answer("Hay 150 productos.", evidence, "model")

    monkeypatch.setattr(agent, "ask", fake_ask)
    response = client.post("/api/assistant", json={
        "question": " ¿Cuántos hay? ",
        "history": [{"role": "user", "text": "Hola"}],
    })
    assert response.json() == {
        "text": "Hay 150 productos.",
        "evidence": [{"tool": "resumen_inventario", "arguments": {},
                      "result": {"productos": 150}}],
        "source": "model",
    }
    assert received == {
        "question": "¿Cuántos hay?", "history": [("user", "Hola")]}
    assert client.post("/api/assistant", json={"question": ""}).status_code == 422


def test_assistant_answers_without_the_model(client, monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:1")
    response = client.post("/api/assistant", json={"question": "¿Total?"})
    assert response.status_code == 200
    assert response.json()["source"] == "system"
    assert "$320.094.409" in response.json()["text"]


def test_plan_and_risks(client):
    summary = client.get("/api/indicators/summary").json()
    risks = client.get("/api/indicators/risks").json()["items"]
    assert summary["critical_at_risk"] == sum(r["is_critical"] for r in risks)
    assert all(r["coverage_days"] < r["lead_time_days"] for r in risks)

    full = client.get("/api/indicators/plan").json()
    assert full["cost"] == full["full_cost"]
    limited = client.get("/api/indicators/plan?budget=2000000").json()
    assert limited["cost"] == sum(i["cost"] for i in limited["items"])
    assert 0 < limited["cost"] <= 2_000_000
    assert limited["unfunded"] > 0
    assert client.get("/api/indicators/plan?budget=-1").status_code == 422
