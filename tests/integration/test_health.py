"""Integration test for the health endpoint using FastAPI's test client."""

from fastapi.testclient import TestClient

from api.main import create_app


def test_healthz_reports_ready_retriever():
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["payment_mode"] == "simulated"
    assert body["retriever_ready"] is True
    assert body["chunks_loaded"] >= 1
