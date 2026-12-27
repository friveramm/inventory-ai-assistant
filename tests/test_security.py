"""Protecciones HTTP; ninguna de estas peticiones necesita la base."""

import pytest
from fastapi.testclient import TestClient

from inventory import api

client = TestClient(api.app, base_url="http://localhost")


@pytest.mark.parametrize("path", ["/api/no-existe", "/openapi.json"])
def test_responses_carry_security_headers(path):
    headers = client.get(path).headers
    policy = headers["content-security-policy"]
    assert "default-src 'self'" in policy
    assert "script-src" not in policy
    assert "frame-ancestors 'none'" in policy
    assert headers["x-content-type-options"] == "nosniff"


def test_interactive_docs_keep_working():
    headers = client.get("/docs").headers
    assert "content-security-policy" not in headers
    assert headers["x-frame-options"] == "DENY"


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
def test_other_sites_cannot_write(site):
    response = client.post(
        "/api/movements", json={}, headers={"Sec-Fetch-Site": site})
    assert response.status_code == 403


@pytest.mark.parametrize("headers", [{}, {"Sec-Fetch-Site": "same-origin"}])
def test_own_requests_reach_validation(headers):
    response = client.post("/api/movements", json={}, headers=headers)
    assert response.status_code == 422


def test_oversized_bodies_are_rejected():
    response = client.post("/api/movements", content=b"a" * (api.MAX_BODY + 1))
    assert response.status_code == 413


def test_bodies_without_size_are_rejected():
    response = client.post("/api/movements", content=iter([b"{}"]))
    assert response.status_code == 411


def test_longest_question_fits():
    turn = {"role": "user", "text": "\U0001f600" * 2001}
    response = client.post("/api/assistant", json={
        "question": "¿Qué compro?", "history": [turn] * 6})
    assert response.status_code == 422


def test_unknown_hosts_are_rejected():
    assert client.get("/docs", headers={"Host": "malo.example"}).status_code == 400
