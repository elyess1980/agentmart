"""Simulated wallet operations for AgentMart v1.

All amounts are stored and computed as INTEGER micro-USDC.
The API-facing USDC floats are converted only at the edges.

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
from core.money import to_micro, to_usdc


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


def _spent_today_micro(session: Session, buyer_id: int) -> int:
    total = (
        session.query(func.coalesce(func.sum(Transaction.amount_micro_usdc), 0))
        .filter(
            Transaction.buyer_id == buyer_id,
            Transaction.kind == "charge",
            Transaction.created_at >= _start_of_utc_day(),
        )
        .scalar()
    )
    return int(total or 0)


def get_balance(session: Session, buyer_id: int) -> float:
    wallet = session.query(Wallet).filter_by(buyer_id=buyer_id).one_or_none()
    if wallet is None:
        raise BuyerNotFound(f"No wallet for buyer_id={buyer_id}")
    return to_usdc(wallet.balance_micro_usdc)


def spent_today(session: Session, buyer_id: int) -> float:
    return to_usdc(_spent_today_micro(session, buyer_id))


def _replay(session: Session, existing: Transaction) -> ChargeResult:
    return ChargeResult(
        transaction_id=existing.id,
        amount_usdc=to_usdc(existing.amount_micro_usdc),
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
    amount_micro = to_micro(
        settings.answer_price_usdc if amount_usdc is None else amount_usdc
    )
    cap_micro = to_micro(
        settings.daily_spend_cap_usdc if daily_cap_usdc is None else daily_cap_usdc
    )

    if amount_micro <= 0:
        raise ValueError("amount_usdc must be greater than zero")

    if idempotency_key:
        seen = (
            session.query(Transaction)
            .filter_by(idempotency_key=idempotency_key)
            .one_or_none()
        )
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

    if wallet.balance_micro_usdc < amount_micro:
        raise InsufficientFunds(
            f"balance={to_usdc(wallet.balance_micro_usdc)} "
            f"< amount={to_usdc(amount_micro)}"
        )

    already_micro = _spent_today_micro(session, buyer_id)
    if already_micro + amount_micro > cap_micro:
        raise DailyCapExceeded(
            f"spent_today={to_usdc(already_micro)} "
            f"+ {to_usdc(amount_micro)} > cap={to_usdc(cap_micro)}"
        )

    transaction = Transaction(
        buyer_id=buyer_id,
        amount_micro_usdc=amount_micro,
        kind="charge",
        reason=reason,
        idempotency_key=idempotency_key,
    )
    session.add(transaction)
    wallet.balance_micro_usdc = wallet.balance_micro_usdc - amount_micro
    session.add(
        AuditLog(
            buyer_id=buyer_id,
            event_type="charge",
            detail=f"reason={reason} key={idempotency_key or 'none'}",
            amount_micro_usdc=amount_micro,
        )
    )

    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        seen = (
            session.query(Transaction)
            .filter_by(idempotency_key=idempotency_key)
            .one_or_none()
        )
        if seen is not None:
            return _replay(session, seen)
        raise

    return ChargeResult(
        transaction_id=transaction.id,
        amount_usdc=to_usdc(amount_micro),
        balance_after=to_usdc(wallet.balance_micro_usdc),
        replayed=False,
    )


def credit(
    session: Session,
    buyer_id: int,
    amount_usdc: float,
    reason: str = "topup",
) -> float:
    """Add funds to a wallet. Admin routes must check human approval first."""
    amount_micro = to_micro(amount_usdc)
    if amount_micro <= 0:
        raise ValueError("amount_usdc must be greater than zero")

    wallet = session.query(Wallet).filter_by(buyer_id=buyer_id).one_or_none()
    if wallet is None:
        raise BuyerNotFound(f"No wallet for buyer_id={buyer_id}")

    wallet.balance_micro_usdc = wallet.balance_micro_usdc + amount_micro
    session.add(
        Transaction(
            buyer_id=buyer_id,
            amount_micro_usdc=amount_micro,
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
            amount_micro_usdc=amount_micro,
        )
    )
    session.commit()
    return to_usdc(wallet.balance_micro_usdc)