"""Shared FastAPI dependencies: database session and buyer authentication."""

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from core.db.models import ApiKey, Buyer
from core.db.session import SessionLocal
from core.security import hash_api_key


def get_db():
    """Open one database session per request and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_buyer(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> Buyer:
    """Identify the buyer from the API key header.

    Identity comes from the key only, never from the request body,
    so a buyer can never claim to be another buyer.
    """
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header.",
        )

    record = (
        db.query(ApiKey)
        .filter_by(key_hash=hash_api_key(x_api_key), is_active=True)
        .one_or_none()
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key.",
        )

    buyer = db.get(Buyer, record.buyer_id)
    if buyer is None or not buyer.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Buyer account is not active.",
        )

    return buyer
