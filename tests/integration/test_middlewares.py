"""Tests for middlewares and audit of refusals."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.deps import get_db
from api.main import create_app
from api.middleware.ratelimit import RateLimitMiddleware
from core.db.models import ApiKey, AuditLog, Base, Buyer, Wallet
from core.security import hash_api_key

RAW_KEY = "am_integration_test_key"
HEADERS = {"X-API-Key": RAW_KEY}
GOOD_QUESTION = "What measures help mitigate supply chain disruption?"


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
    for middleware in app.user_middleware:
        if middleware.cls is RateLimitMiddleware:
            middleware.kwargs["limit_per_minute"] = 3
    app.dependency_overrides[get_db] = lambda: db

    with TestClient(app) as client:
        yield client, db

    db.close()


def test_response_contains_request_id_header(client_and_db):
    client, _ = client_and_db
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.headers.get("X-Request-ID")


def test_rate_limit_returns_429_after_threshold(client_and_db):
    client, _ = client_and_db
    payload = {"question": GOOD_QUESTION, "idempotency_key": "rl-001"}

    statuses = [
        client.post("/answer", json=payload, headers=HEADERS).status_code
        for _ in range(4)
    ]

    assert statuses.count(200) == 3
    assert statuses[-1] == 429


def test_missing_key_is_audited(client_and_db):
    client, db = client_and_db
    response = client.post("/answer", json={"question": GOOD_QUESTION})

    assert response.status_code == 401
    assert db.query(AuditLog).filter_by(event_type="auth_missing_key").count() == 1


def test_invalid_key_is_audited(client_and_db):
    client, db = client_and_db
    response = client.post(
        "/answer",
        json={"question": GOOD_QUESTION},
        headers={"X-API-Key": "am_wrong_key"},
    )

    assert response.status_code == 401
    assert db.query(AuditLog).filter_by(event_type="auth_invalid_key").count() == 1


def test_idempotency_conflict_is_audited(client_and_db):
    client, db = client_and_db
    client.post(
        "/answer",
        json={"question": GOOD_QUESTION, "idempotency_key": "req-audit"},
        headers=HEADERS,
    )
    response = client.post(
        "/answer",
        json={
            "question": "How long does sea freight take on long routes?",
            "idempotency_key": "req-audit",
        },
        headers=HEADERS,
    )

    assert response.status_code == 409
    assert (
        db.query(AuditLog).filter_by(event_type="idempotency_conflict").count() == 1
    )

