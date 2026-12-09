"""Rotate the API key of the local test buyer.

Deactivates every existing key of the buyer, then creates one new key.
The raw key is printed once. Never share it in screenshots or messages.
"""

import secrets

from core.db.models import ApiKey, Buyer
from core.db.session import SessionLocal
from core.security import hash_api_key

TEST_BUYER_NAME = "test_agent"


def main() -> None:
    session = SessionLocal()
    try:
        buyer = session.query(Buyer).filter_by(name=TEST_BUYER_NAME).one_or_none()
        if buyer is None:
            raise SystemExit("Test buyer not found. Run: uv run python -m scripts.init_db")

        old_keys = session.query(ApiKey).filter_by(buyer_id=buyer.id, is_active=True).all()
        for key in old_keys:
            key.is_active = False

        raw_key = "am_" + secrets.token_urlsafe(24)
        session.add(ApiKey(buyer_id=buyer.id, key_hash=hash_api_key(raw_key)))
        session.commit()

        print(f"Deactivated {len(old_keys)} old key(s).")
        print("NEW TEST API KEY (shown once):")
        print(raw_key)
    finally:
        session.close()


if __name__ == "__main__":
    main()
