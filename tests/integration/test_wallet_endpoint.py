"""Integration tests for the read-only /wallet endpoint."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.deps import get_db
from api.main import create_app
from core.config import settings
from core.db.models import ApiKey, Base, Buyer, Transaction, Wallet
from core.money import to_micro, to_usdc
from core.security import hash_api_key

RAW_KEY = "am_wallet_test_key"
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

    buyer = Buyer(name="wallet_agent", is_active=True)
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


def test_wallet_requires_api_key(client_and_db):
    client, _ = client_and_db
    response = client.get("/wallet")

    assert response.status_code == 401


def test_wallet_shows_initial_balance(client_and_db):
    client, _ = client_and_db
    response = client.get("/wallet", headers=HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["buyer_name"] == "wallet_agent"
    assert body["balance_usdc"] == 10.0
    assert body["spent_today_usdc"] == 0.0
    assert body["remaining_today_usdc"] == body["daily_cap_usdc"]
    assert body["payment_mode"] == "simulated"


def test_wallet_reflects_a_paid_answer(client_and_db):
    client, _ = client_and_db
    paid = client.post("/answer", json={"question": GOOD_QUESTION}, headers=HEADERS)
    assert paid.status_code == 200

    body = client.get("/wallet", headers=HEADERS).json()
    expected_remaining = to_usdc(to_micro(settings.daily_spend_cap_usdc) - 50_000)

    assert body["balance_usdc"] == 9.95
    assert body["spent_today_usdc"] == 0.05
    assert body["remaining_today_usdc"] == expected_remaining


def test_reading_the_wallet_never_charges(client_and_db):
    client, db = client_and_db
    client.get("/wallet", headers=HEADERS)
    client.get("/wallet", headers=HEADERS)

    assert db.query(Transaction).count() == 0
    assert client.get("/wallet", headers=HEADERS).json()["balance_usdc"] == 10.0