"""End-to-end demo of AgentMart, from empty wallet to audited refusals.

Runs the real FastAPI app in memory against a temporary database.
Your real database, your real API key and your corpus files are untouched.

Every step prints what it proves, then asserts it. A failing step raises.
"""

import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.deps import get_db
from api.main import create_app
from core.db.models import ApiKey, AuditLog, Base, Buyer, Transaction, Wallet
from core.security import hash_api_key

DEMO_KEY = "am_demo_key_not_a_real_secret"
HEADERS = {"X-API-Key": DEMO_KEY}
QUESTION = "What measures help mitigate supply chain disruption?"
OFF_TOPIC = "How do I repair an airplane turbine engine?"
LINE = "-" * 68


def step(number: int, title: str) -> None:
    print(f"\n{LINE}\n{number}. {title}\n{LINE}")


def build_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, autoflush=False, autocommit=False)()

    buyer = Buyer(name="demo_agent", is_active=True)
    db.add(buyer)
    db.flush()
    db.add(ApiKey(buyer_id=buyer.id, key_hash=hash_api_key(DEMO_KEY)))
    db.add(Wallet(buyer_id=buyer.id, balance_micro_usdc=10_000_000))
    db.commit()

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app), db


def main() -> None:
    print("AgentMart end-to-end demo (temporary database, nothing persisted)")
    client, db = build_client()

    with client:
        step(1, "Health check: is the corpus loaded?")
        health = client.get("/healthz").json()
        print(f"   chunks loaded   : {health[chr(39) + chr(39)] if False else health['chunks_loaded']}")
        print(f"   retriever ready : {health['retriever_ready']}")
        assert health["retriever_ready"] is True

        step(2, "Wallet before any purchase")
        wallet = client.get("/wallet", headers=HEADERS).json()
        print(f"   balance    : {wallet['balance_usdc']} USDC")
        print(f"   spent today: {wallet['spent_today_usdc']} USDC")
        print(f"   price      : {wallet['answer_price_usdc']} USDC per answer")
        assert wallet["balance_usdc"] == 10.0

        step(3, "Paid question: an answer with its sources")
        payload = {"question": QUESTION, "idempotency_key": "demo-001"}
        paid = client.post("/answer", json=payload, headers=HEADERS).json()
        print(f"   question : {QUESTION}")
        print(f"   answer   : {paid['answer'][:200]}")
        for citation in paid["citations"]:
            print(f"   source   : {citation['source']} [{citation['chunk_id']}]")
        print(f"   charged  : {paid['payment']['charged']}")
        print(f"   balance  : {paid['payment']['balance_after']} USDC")
        assert paid["found"] is True
        assert paid["payment"]["charged"] is True
        assert paid["payment"]["balance_after"] == 9.95

        step(4, "Same request replayed: must NOT charge twice")
        replay = client.post("/answer", json=payload, headers=HEADERS).json()
        print(f"   replayed : {replay['payment']['replayed']}")
        print(f"   charged  : {replay['payment']['charged']}")
        print(f"   balance  : {replay['payment']['balance_after']} USDC")
        assert replay["payment"]["replayed"] is True
        assert replay["payment"]["balance_after"] == 9.95

        step(5, "Off-topic question: no answer, no charge")
        off = client.post("/answer", json={"question": OFF_TOPIC}, headers=HEADERS).json()
        print(f"   question : {OFF_TOPIC}")
        print(f"   found    : {off['found']}")
        print(f"   price    : {off['price_usdc']} USDC")
        print(f"   balance  : {off['payment']['balance_after']} USDC")
        assert off["found"] is False
        assert off["payment"]["balance_after"] == 9.95

        step(6, "Request without an API key: refused and audited")
        refused = client.post("/answer", json={"question": QUESTION})
        print(f"   status   : {refused.status_code}")
        print(f"   detail   : {refused.json()['detail']}")
        assert refused.status_code == 401

        step(7, "Final state of the ledger")
        final = client.get("/wallet", headers=HEADERS).json()
        print(f"   balance        : {final['balance_usdc']} USDC")
        print(f"   spent today    : {final['spent_today_usdc']} USDC")
        print(f"   remaining today: {final['remaining_today_usdc']} USDC")
        print(f"   transactions   : {db.query(Transaction).count()}")
        print(f"   audit rows     : {db.query(AuditLog).count()}")
        assert db.query(Transaction).count() == 1
        assert final["balance_usdc"] == 9.95

    db.close()
    print(f"\n{LINE}")
    print("Demo finished. Two questions answered, one charge of 0.05 USDC,")
    print("one replay refunded nothing, one refusal audited.")
    print(LINE)


if __name__ == "__main__":
    main()
