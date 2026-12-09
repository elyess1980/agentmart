"""Unit tests for the simulated wallet.

Each test runs on a fresh in-memory database, so the real
database/agentmart.sqlite file is never touched.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.db.models import AuditLog, Base, Buyer, Transaction, Wallet
from payments import wallet as w


@pytest.fixture()
def session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    maker = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = maker()

    buyer = Buyer(name="test_agent", is_active=True)
    db.add(buyer)
    db.flush()
    db.add(Wallet(buyer_id=buyer.id, balance_micro_usdc=10_000_000))
    db.commit()

    yield db
    db.close()


def test_charge_debits_the_balance(session):
    result = w.charge(session, buyer_id=1, amount_usdc=0.05, daily_cap_usdc=1.0)

    assert result.replayed is False
    assert result.amount_usdc == 0.05
    assert result.balance_after == 9.95
    assert w.get_balance(session, 1) == 9.95
    assert session.query(Transaction).count() == 1
    assert session.query(AuditLog).count() == 1


def test_same_idempotency_key_charges_only_once(session):
    first = w.charge(session, 1, 0.05, idempotency_key="req-123", daily_cap_usdc=1.0)
    second = w.charge(session, 1, 0.05, idempotency_key="req-123", daily_cap_usdc=1.0)
    third = w.charge(session, 1, 0.05, idempotency_key="req-123", daily_cap_usdc=1.0)

    assert first.replayed is False
    assert second.replayed is True
    assert third.replayed is True
    assert second.transaction_id == first.transaction_id
    assert w.get_balance(session, 1) == 9.95
    assert session.query(Transaction).count() == 1


def test_insufficient_funds_leaves_balance_unchanged(session):
    with pytest.raises(w.InsufficientFunds):
        w.charge(session, 1, amount_usdc=99.0, daily_cap_usdc=1000.0)

    assert w.get_balance(session, 1) == 10.0
    assert session.query(Transaction).count() == 0


def test_daily_cap_blocks_the_second_charge(session):
    w.charge(session, 1, 0.05, idempotency_key="a", daily_cap_usdc=0.05)

    with pytest.raises(w.DailyCapExceeded):
        w.charge(session, 1, 0.05, idempotency_key="b", daily_cap_usdc=0.05)

    assert w.get_balance(session, 1) == 9.95
    assert w.spent_today(session, 1) == 0.05


def test_inactive_buyer_cannot_be_charged(session):
    buyer = session.get(Buyer, 1)
    buyer.is_active = False
    session.commit()

    with pytest.raises(w.BuyerInactive):
        w.charge(session, 1, 0.05, daily_cap_usdc=1.0)

    assert w.get_balance(session, 1) == 10.0


def test_credit_adds_funds(session):
    new_balance = w.credit(session, 1, 5.0, reason="manual topup")

    assert new_balance == 15.0
    assert session.query(Transaction).filter_by(kind="credit").count() == 1


def test_unknown_buyer_raises(session):
    with pytest.raises(w.BuyerNotFound):
        w.charge(session, 999, 0.05, daily_cap_usdc=1.0)

