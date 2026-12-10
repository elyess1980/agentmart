"""Deactivate every API key of the test buyer and print a new one.

The previous key starts returning 401 immediately. There is no way to
recover a lost raw key; the hash is one-way.

Usage:
    uv run python -m scripts.rotate_test_key
"""

import secrets

from core.db.models import ApiKey, Buyer
from core.db.session import SessionLocal
from core.security import hash_api_key

BUYER_NAME = "test_agent"


def main() -> None:
    session = SessionLocal()
    try:
        buyer = session.query(Buyer).filter_by(name=BUYER_NAME).one_or_none()
        if buyer is None:
            print(f"No buyer named '{BUYER_NAME}'.")
            print("Run: uv run python -m scripts.init_db")
            raise SystemExit(1)

        deactivated = (
            session.query(ApiKey)
            .filter_by(buyer_id=buyer.id, is_active=True)
            .update({"is_active": False})
        )

        new_key = "am_" + secrets.token_urlsafe(24)
        session.add(ApiKey(buyer_id=buyer.id, key_hash=hash_api_key(new_key)))
        session.commit()

        print(f"Deactivated {deactivated} previous key(s).")
        print(f"New API key: {new_key}")
        print("Copy it now. It will not be shown again.")
    finally:
        session.close()


if __name__ == "__main__":
    main()