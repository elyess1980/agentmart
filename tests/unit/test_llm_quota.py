"""Tests for the persistent daily LLM quota."""

from datetime import date

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.db.models import Base
from llm.quota import calls_used, reserve_call


def _session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )()


def test_first_call_is_reserved():
    session = _session()
    day = date(2026, 12, 10)

    assert reserve_call(session, limit=100, day=day) == 1
    assert calls_used(session, day) == 1

    session.close()


def test_limit_blocks_the_next_call():
    session = _session()
    day = date(2026, 12, 10)

    assert reserve_call(session, limit=2, day=day) == 1
    assert reserve_call(session, limit=2, day=day) == 2
    assert reserve_call(session, limit=2, day=day) is None
    assert calls_used(session, day) == 2

    session.close()


def test_new_utc_day_has_a_new_counter():
    session = _session()
    first_day = date(2026, 12, 10)
    next_day = date(2026, 12, 11)

    assert reserve_call(session, limit=1, day=first_day) == 1
    assert reserve_call(session, limit=1, day=first_day) is None
    assert reserve_call(session, limit=1, day=next_day) == 1
    assert calls_used(session, first_day) == 1
    assert calls_used(session, next_day) == 1

    session.close()


def test_zero_limit_blocks_every_call():
    session = _session()
    day = date(2026, 12, 10)

    assert reserve_call(session, limit=0, day=day) is None
    assert calls_used(session, day) == 0

    session.close()