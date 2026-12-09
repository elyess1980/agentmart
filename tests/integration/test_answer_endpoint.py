"""Integration tests for the paid /answer endpoint.

Each test runs against a fresh in-memory database injected through
FastAPI dependency overrides, so the real database is never touched.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.deps import get_db
from api.main import create_app
from core.db.models import ApiKey, Base, Buyer, Transaction, Wallet
from core.security import hash_api_key

RAW_KEY = "am_integration_test_key"
HEADERS = {"X-API-Key": RAW_KEY}
GOOD_QUESTION = "What measures help mitigate supply chain disruption?"
BAD_QUESTION = "How do I repair an airplane turbine engine?"


@pytest.fixture()
def client_and_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    maker = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = maker()

    buyer = Buyer(name="integration_agent", is_active=True)
    db.add(buyer)
    db.flush()
    db.add(ApiKey(buyer_id=buyer.id, key_hash=hash_api_key(RAW_KEY)))
    db.add(Wallet(buyer_id=buyer.id, balance_micro_usdc=10_000_000))
    db.commit()

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db

    with TestClient(app) as client:
        yield client, db

    db.close()


def test_missing_api_key_is_rejected(client_and_db):
    client, _ = client_and_db
    response = client.post("/answer", json={"question": GOOD_QUESTION})

    assert response.status_code == 401


def test_invalid_api_key_is_rejected(client_and_db):
    client, _ = client_and_db
    response = client.post(
        "/answer",
        json={"question": GOOD_QUESTION},
        headers={"X-API-Key": "am_wrong_key"},
    )

    assert response.status_code == 401


def test_paid_answer_returns_citations_and_charges_once(client_and_db):
    client, db = client_and_db
    response = client.post("/answer", json={"question": GOOD_QUESTION}, headers=HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["found"] is True
    assert body["citations"]
    assert body["price_usdc"] == 0.05
    assert body["payment"]["charged"] is True
    assert body["payment"]["balance_after"] == 9.95
    assert db.query(Transaction).count() == 1


def test_same_idempotency_key_charges_only_once(client_and_db):
    client, db = client_and_db
    payload = {"question": GOOD_QUESTION, "idempotency_key": "req-001"}

    first = client.post("/answer", json=payload, headers=HEADERS).json()
    second = client.post("/answer", json=payload, headers=HEADERS).json()

    assert first["payment"]["charged"] is True
    assert second["payment"]["replayed"] is True
    assert second["payment"]["balance_after"] == 9.95
    assert db.query(Transaction).count() == 1


def test_no_answer_means_no_charge(client_and_db):
    client, db = client_and_db
    response = client.post("/answer", json={"question": BAD_QUESTION}, headers=HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["found"] is False
    assert body["price_usdc"] == 0.0
    assert body["payment"]["charged"] is False
    assert body["payment"]["balance_after"] == 10.0
    assert db.query(Transaction).count() == 0


def test_empty_question_is_rejected(client_and_db):
    client, _ = client_and_db
    response = client.post("/answer", json={"question": "   "}, headers=HEADERS)

    assert response.status_code in (400, 422)


def test_same_idempotency_key_with_different_question_is_rejected(client_and_db):
    client, db = client_and_db

    first = client.post(
        "/answer",
        json={
            "question": GOOD_QUESTION,
            "idempotency_key": "req-conflict",
        },
        headers=HEADERS,
    )

    second = client.post(
        "/answer",
        json={
            "question": "How long does sea freight take on long routes?",
            "idempotency_key": "req-conflict",
        },
        headers=HEADERS,
    )

    assert first.status_code == 200
    assert second.status_code == 409
    assert "different question" in second.json()["detail"]
    assert db.query(Transaction).count() == 1

