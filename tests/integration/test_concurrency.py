"""Concurrency test for wallet idempotency.

This test uses a temporary file-backed SQLite database. Each worker creates
its own SQLAlchemy session and database connection. Sharing one in-memory
SQLite connection between threads is unsafe and can crash on Windows.
"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from core.db.models import Base, Buyer, Transaction, Wallet
from payments import wallet as w


def test_same_idempotency_key_under_concurrency_charges_only_once(tmp_path):
    database_path = tmp_path / "concurrency.sqlite"

    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={
            "check_same_thread": False,
            "timeout": 10,
        },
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
    make_session = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    setup_session = make_session()
    try:
        buyer = Buyer(name="concurrency_agent", is_active=True)
        setup_session.add(buyer)
        setup_session.flush()
        buyer_id = buyer.id

        setup_session.add(
            Wallet(
                buyer_id=buyer_id,
                balance_micro_usdc=10_000_000,
            )
        )
        setup_session.commit()
    finally:
        setup_session.close()

    start_together = Barrier(2)

    def charge_once():
        session = make_session()
        try:
            start_together.wait(timeout=5)
            return w.charge(
                session,
                buyer_id=buyer_id,
                amount_usdc=0.05,
                idempotency_key="concurrent-001",
                daily_cap_usdc=1.0,
            )
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(charge_once) for _ in range(2)]
        results = [future.result(timeout=20) for future in futures]

    verification_session = make_session()
    try:
        transaction_count = verification_session.query(Transaction).count()
        final_wallet = verification_session.query(Wallet).one()

        assert transaction_count == 1
        assert final_wallet.balance_micro_usdc == 9_950_000
        assert sum(not result.replayed for result in results) == 1
        assert sum(result.replayed for result in results) == 1
        assert all(result.balance_after == 9.95 for result in results)
    finally:
        verification_session.close()
        engine.dispose()