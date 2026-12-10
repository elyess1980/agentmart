"""Persistent daily quota for external LLM network attempts.

The counter is stored in SQLite and grouped by UTC date. Reservation uses
an atomic conditional UPDATE, so concurrent requests cannot exceed the
configured limit.

One reservation represents one HTTP attempt:
- primary model attempt: one reservation;
- fallback attempt: one additional reservation.
"""

from datetime import date, datetime, timezone

from sqlalchemy import update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from core.config import settings
from core.db.models import LlmDailyUsage, utcnow
from core.db.session import SessionLocal


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def reserve_call(
    session: Session,
    limit: int,
    day: date | None = None,
) -> int | None:
    """Atomically reserve one call and return today's new count.

    Returns None when the daily limit has already been reached.
    A limit of zero blocks every external LLM call.
    """
    if limit < 0:
        raise ValueError("Daily LLM call limit cannot be negative")
    if limit == 0:
        return None

    day_key = (day or utc_today()).isoformat()

    create_row = (
        insert(LlmDailyUsage)
        .values(day_utc=day_key, call_count=0, updated_at=utcnow())
        .on_conflict_do_nothing(index_elements=["day_utc"])
    )
    session.execute(create_row)

    reserve = (
        update(LlmDailyUsage)
        .where(
            LlmDailyUsage.day_utc == day_key,
            LlmDailyUsage.call_count < limit,
        )
        .values(
            call_count=LlmDailyUsage.call_count + 1,
            updated_at=utcnow(),
        )
    )
    result = session.execute(reserve)

    if result.rowcount != 1:
        session.rollback()
        return None

    session.commit()

    count = session.get(LlmDailyUsage, day_key)
    return count.call_count if count is not None else None


def reserve_configured_call() -> bool:
    """Reserve one call using LLM_DAILY_CALL_LIMIT from local settings."""
    session = SessionLocal()
    try:
        return (
            reserve_call(
                session,
                limit=settings.llm_daily_call_limit,
            )
            is not None
        )
    finally:
        session.close()


def calls_used(
    session: Session,
    day: date | None = None,
) -> int:
    """Return the number of reserved calls for one UTC day."""
    row = session.get(LlmDailyUsage, (day or utc_today()).isoformat())
    return 0 if row is None else row.call_count