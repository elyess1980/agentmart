"""Tests for LLM verification inside /answer. No network: fake verifiers."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.deps import get_answer_verifier, get_db
from api.main import create_app
from core.db.models import ApiKey, AuditLog, Base, Buyer, Transaction, Wallet
from core.security import hash_api_key
from llm.verifier import Verdict

RAW_KEY = "am_verification_test_key"
HEADERS = {"X-API-Key": RAW_KEY}
QUESTION = "What measures help mitigate supply chain disruption?"


def _passing(question, answer, snippets):
    return Verdict(True, "Supported by sources.", True, "fake-model")


def _failing(question, answer, snippets):
    return Verdict(False, "Sources do not support this claim.", True, "fake-model")


@pytest.fixture()
def make_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False, autocommit=False)()

    buyer = Buyer(name="verification_agent", is_active=True)
    db.add(buyer)
    db.flush()
    db.add(ApiKey(buyer_id=buyer.id, key_hash=hash_api_key(RAW_KEY)))
    db.add(Wallet(buyer_id=buyer.id, balance_micro_usdc=10_000_000))
    db.commit()

    created = []

    def _build(verifier):
        app = create_app()
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_answer_verifier] = lambda: verifier
        client = TestClient(app)
        client.__enter__()
        created.append(client)
        return client, db

    yield _build

    for client in created:
        client.__exit__(None, None, None)
    db.close()


def test_verified_answer_is_charged(make_client):
    client, db = make_client(_passing)

    body = client.post("/answer", json={"question": QUESTION}, headers=HEADERS).json()

    assert body["found"] is True
    assert body["verified"] is True
    assert body["payment"]["charged"] is True
    assert body["payment"]["balance_after"] == 9.95
    assert db.query(Transaction).count() == 1


def test_failed_verification_is_not_charged(make_client):
    client, db = make_client(_failing)

    response = client.post("/answer", json={"question": QUESTION}, headers=HEADERS)
    body = response.json()

    assert response.status_code == 200
    assert body["found"] is False
    assert body["verified"] is False
    assert body["price_usdc"] == 0.0
    assert body["payment"]["charged"] is False
    assert body["payment"]["balance_after"] == 10.0
    assert db.query(Transaction).count() == 0


def test_failed_verification_is_audited(make_client):
    client, db = make_client(_failing)

    client.post("/answer", json={"question": QUESTION}, headers=HEADERS)

    audited = db.query(AuditLog).filter_by(event_type="answer_failed_verification")
    assert audited.count() == 1


def test_verification_disabled_means_no_verified_flag(make_client):
    client, db = make_client(None)

    body = client.post("/answer", json={"question": QUESTION}, headers=HEADERS).json()

    assert body["found"] is True
    assert body["verified"] is None
    assert body["payment"]["charged"] is True


def test_replay_is_not_verified_again(make_client):
    client, db = make_client(_passing)
    payload = {"question": QUESTION, "idempotency_key": "verify-001"}

    first = client.post("/answer", json=payload, headers=HEADERS).json()
    second = client.post("/answer", json=payload, headers=HEADERS).json()

    assert first["verified"] is True
    assert second["verified"] is None
    assert second["payment"]["replayed"] is True
    assert db.query(Transaction).count() == 1

def test_llm_down_fail_open_bills_with_verified_null(make_client):
    """LLM unavailable + fail-open: charged, verified=null (never true)."""

    def unavailable(question, answer, snippets):
        return Verdict(
            True,
            "LLM unavailable; billed by default.",
            False,
        )

    client, db = make_client(unavailable)

    body = client.post(
        "/answer",
        json={"question": QUESTION},
        headers=HEADERS,
    ).json()

    assert body["found"] is True
    assert body["verified"] is None
    assert body["payment"]["charged"] is True
    assert db.query(Transaction).count() == 1


def test_llm_down_fail_closed_does_not_charge(make_client, monkeypatch):
    """LLM unavailable + fail-closed: not charged, verified=false."""
    from core.config import settings

    monkeypatch.setattr(settings, "llm_verify_fail_closed", True)

    def unavailable(question, answer, snippets):
        return Verdict(
            True,
            "LLM unavailable; billed by default.",
            False,
        )

    client, db = make_client(unavailable)

    body = client.post(
        "/answer",
        json={"question": QUESTION},
        headers=HEADERS,
    ).json()

    assert body["found"] is False
    assert body["verified"] is False
    assert body["payment"]["charged"] is False
    assert db.query(Transaction).count() == 0
