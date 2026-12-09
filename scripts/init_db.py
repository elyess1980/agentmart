"""Create the database tables and seed one test buyer.

Safe to run several times: it does not duplicate the test buyer.
The raw test API key is printed once here for local testing only.
"""

import hashlib
import secrets

from core.config import settings
from core.db.models import ApiKey, Base, Buyer, Wallet
from core.db.session import SessionLocal, engine

TEST_BUYER_NAME = "test_agent"


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def main() -> None:
    Base.metadata.create_all(bind=engine)
    print("Tables created or already present.")

    session = SessionLocal()
    try:
        existing = session.query(Buyer).filter_by(name=TEST_BUYER_NAME).first()
        if existing:
            print(f"Test buyer '{TEST_BUYER_NAME}' already exists (id={existing.id}).")
            print("No new key generated. Database is ready.")
            return

        buyer = Buyer(name=TEST_BUYER_NAME, is_active=True)
        session.add(buyer)
        session.flush()

        raw_key = "am_" + secrets.token_urlsafe(24)
        session.add(ApiKey(buyer_id=buyer.id, key_hash=hash_key(raw_key)))
        session.add(
            Wallet(buyer_id=buyer.id, balance_usdc=settings.default_buyer_balance_usdc)
        )
        session.commit()

        print(f"Created test buyer '{TEST_BUYER_NAME}' (id={buyer.id}).")
        print(f"Starting balance: {settings.default_buyer_balance_usdc} simulated USDC.")
        print("-" * 48)
        print("TEST API KEY (shown once, for local testing only):")
        print(raw_key)
        print("-" * 48)
    finally:
        session.close()


if __name__ == "__main__":
    main()
