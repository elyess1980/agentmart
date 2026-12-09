"""Shared FastAPI dependencies: database session and buyer authentication.

Refusals (401, 403) are recorded in the audit log without storing the
raw API key: only a short label is kept.
"""

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from core.db.models import ApiKey, Buyer
from core.db.session import SessionLocal
from core.security import hash_api_key
from governance.audit import record_refusal


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "no-id")


def get_current_buyer(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> Buyer:
    if not x_api_key:
        record_refusal(db, event_type="auth_missing_key", detail=f"rid={_request_id(request)}")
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
        record_refusal(db, event_type="auth_invalid_key", detail=f"rid={_request_id(request)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key.",
        )

    buyer = db.get(Buyer, record.buyer_id)
    if buyer is None or not buyer.is_active:
        record_refusal(
            db,
            event_type="auth_inactive_buyer",
            detail=f"rid={_request_id(request)}",
            buyer_id=record.buyer_id,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Buyer account is not active.",
        )

    return buyer
