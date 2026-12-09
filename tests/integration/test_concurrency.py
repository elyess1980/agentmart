"""Concurrency tests for wallet charges.

Each test uses a temporary file-backed SQLite database. Each worker opens
its own session and connection: sharing one in-memory SQLite connection
between threads is unsafe and can crash on Windows.
"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from core.db.models import Base, Buyer, Transaction, Wallet
from payments import wallet as w


def _make_database(tmp_path, name: str):
    """Create a temporary SQLite database with one buyer holding 10 USDC."""
    database_path = tmp_path / name

    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 10},
        poolclass=NullPool,
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_timeout(dbapi_connection, _):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA busy_timeout=10000")
        cursor.close()

    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")

    Base.metadata.create_all(engine)
    make_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    setup_session = make_session()
    try:
        buyer = Buyer(name="concurrency_agent", is_active=True)
        setup_session.add(buyer)
        setup_session.flush()
        buyer_id = buyer.id
        setup_session.add(Wallet(buyer_id=buyer_id, balance_micro_usdc=10_000_000))
        setup_session.commit()
    finally:
        setup_session.close()

    return engine, make_session, buyer_id


def _run_two_charges_together(make_session, buyer_id: int, keys: list[str]):
    """Start two charges at the same instant and return both results."""
    start_together = Barrier(2)

    def charge_with(key: str):
        session = make_session()
        try:
            start_together.wait(timeout=5)
            return w.charge(
                session,
                buyer_id=buyer_id,
                amount_usdc=0.05,
                idempotency_key=key,
                daily_cap_usdc=1.0,
            )
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(charge_with, key) for key in keys]
        return [future.result(timeout=20) for future in futures]


def test_same_idempotency_key_under_concurrency_charges_only_once(tmp_path):
    """Two concurrent retries with the SAME key must debit only once."""
    engine, make_session, buyer_id = _make_database(tmp_path, "same_key.sqlite")

    results = _run_two_charges_together(
        make_session, buyer_id, ["concurrent-001", "concurrent-001"]
    )

    verification_session = make_session()
    try:
        assert verification_session.query(Transaction).count() == 1
        assert verification_session.query(Wallet).one().balance_micro_usdc == 9_950_000
        assert sum(not result.replayed for result in results) == 1
        assert sum(result.replayed for result in results) == 1
        assert all(result.balance_after == 9.95 for result in results)
    finally:
        verification_session.close()
        engine.dispose()


def test_two_different_keys_debit_the_wallet_twice(tmp_path):
    """Two concurrent charges with DIFFERENT keys must both be applied.

    Before the conditional UPDATE, both workers could read the same balance
    and write the same result, so one debit was lost.
    """
    engine, make_session, buyer_id = _make_database(tmp_path, "two_keys.sqlite")

    results = _run_two_charges_together(make_session, buyer_id, ["key-a", "key-b"])

    verification_session = make_session()
    try:
        assert verification_session.query(Transaction).count() == 2
        assert verification_session.query(Wallet).one().balance_micro_usdc == 9_900_000
        assert all(not result.replayed for result in results)
    finally:
        verification_session.close()
        engine.dispose()