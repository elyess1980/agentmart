"""Simulated wallet operations for AgentMart v1.

No real money and no blockchain. Balances are plain numbers in SQLite.

Guarantees:
1. Atomic: wallet update, transaction row and audit row commit together.
2. Daily cap: a buyer cannot spend more than the cap in one UTC day.
3. Idempotent: the same idempotency key never charges twice.

Known limit: SQLite has no SELECT FOR UPDATE, so true row locking is not
available. The unique index on idempotency_key is what prevents double
charges under concurrent retries.
"""

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.config import settings
from core.db.models import AuditLog, Buyer, Transaction, Wallet


class WalletError(Exception):
    """Base error for wallet operations."""


class BuyerNotFound(WalletError):
    """The buyer id does not exist."""


class BuyerInactive(WalletError):
    """The buyer exists but is disabled."""


class InsufficientFunds(WalletError):
    """The balance is too low for this charge."""


class DailyCapExceeded(WalletError):
    """This charge would pass the daily spend cap."""


@dataclass
class ChargeResult:
    transaction_id: int
    amount_usdc: float
    balance_after: float
    replayed: bool


def _start_of_utc_day() -> datetime:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def _round(value: float) -> float:
    return round(float(value), 6)


def get_balance(session: Session, buyer_id: int) -> float:
    wallet = session.query(Wallet).filter_by(buyer_id=buyer_id).one_or_none()
    if wallet is None:
        raise BuyerNotFound(f"No wallet for buyer_id={buyer_id}")
    return _round(wallet.balance_usdc)


def spent_today(session: Session, buyer_id: int) -> float:
    total = (
        session.query(func.coalesce(func.sum(Transaction.amount_usdc), 0.0))
        .filter(
            Transaction.buyer_id == buyer_id,
            Transaction.kind == "charge",
            Transaction.created_at >= _start_of_utc_day(),
        )
        .scalar()
    )
    return _round(total or 0.0)


def _replay(session: Session, existing: Transaction) -> ChargeResult:
    return ChargeResult(
        transaction_id=existing.id,
        amount_usdc=_round(existing.amount_usdc),
        balance_after=get_balance(session, existing.buyer_id),
        replayed=True,
    )


def charge(
    session: Session,
    buyer_id: int,
    amount_usdc: float | None = None,
    idempotency_key: str | None = None,
    reason: str = "answer",
    daily_cap_usdc: float | None = None,
) -> ChargeResult:
    """Debit a buyer wallet. Raises a WalletError subclass when refused."""
    amount = settings.answer_price_usdc if amount_usdc is None else float(amount_usdc)
    cap = settings.daily_spend_cap_usdc if daily_cap_usdc is None else float(daily_cap_usdc)

    if amount <= 0:
        raise ValueError("amount_usdc must be greater than zero")

    if idempotency_key:
        seen = session.query(Transaction).filter_by(idempotency_key=idempotency_key).one_or_none()
        if seen is not None:
            return _replay(session, seen)

    buyer = session.get(Buyer, buyer_id)
    if buyer is None:
        raise BuyerNotFound(f"No buyer with id={buyer_id}")
    if not buyer.is_active:
        raise BuyerInactive(f"Buyer id={buyer_id} is not active")

    wallet = session.query(Wallet).filter_by(buyer_id=buyer_id).one_or_none()
    if wallet is None:
        raise BuyerNotFound(f"No wallet for buyer_id={buyer_id}")

    if _round(wallet.balance_usdc) < _round(amount):
        raise InsufficientFunds(
            f"balance={_round(wallet.balance_usdc)} < amount={_round(amount)}"
        )

    already = spent_today(session, buyer_id)
    if _round(already + amount) > _round(cap):
        raise DailyCapExceeded(f"spent_today={already} + {amount} > cap={_round(cap)}")

    transaction = Transaction(
        buyer_id=buyer_id,
        amount_usdc=_round(amount),
        kind="charge",
        reason=reason,
        idempotency_key=idempotency_key,
    )
    session.add(transaction)
    wallet.balance_usdc = _round(wallet.balance_usdc - amount)
    session.add(
        AuditLog(
            buyer_id=buyer_id,
            event_type="charge",
            detail=f"reason={reason} key={idempotency_key or 'none'}",
            amount_usdc=_round(amount),
        )
    )

    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        seen = session.query(Transaction).filter_by(idempotency_key=idempotency_key).one_or_none()
        if seen is not None:
            return _replay(session, seen)
        raise

    return ChargeResult(
        transaction_id=transaction.id,
        amount_usdc=_round(amount),
        balance_after=_round(wallet.balance_usdc),
        replayed=False,
    )


def credit(
    session: Session,
    buyer_id: int,
    amount_usdc: float,
    reason: str = "topup",
) -> float:
    """Add funds to a wallet. Admin routes must check human approval first."""
    if amount_usdc <= 0:
        raise ValueError("amount_usdc must be greater than zero")

    wallet = session.query(Wallet).filter_by(buyer_id=buyer_id).one_or_none()
    if wallet is None:
        raise BuyerNotFound(f"No wallet for buyer_id={buyer_id}")

    wallet.balance_usdc = _round(wallet.balance_usdc + amount_usdc)
    session.add(
        Transaction(
            buyer_id=buyer_id,
            amount_usdc=_round(amount_usdc),
            kind="credit",
            reason=reason,
            idempotency_key=None,
        )
    )
    session.add(
        AuditLog(
            buyer_id=buyer_id,
            event_type="credit",
            detail=f"reason={reason}",
            amount_usdc=_round(amount_usdc),
        )
    )
    session.commit()
    return _round(wallet.balance_usdc)
