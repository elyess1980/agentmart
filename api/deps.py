"""Shared FastAPI dependencies.

Provides:
- one database session per request;
- buyer authentication from X-API-Key;
- the optional LLM answer verifier.

Authentication refusals are audited without storing the raw API key.
"""

from collections.abc import Generator

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from core.db.models import ApiKey, Buyer
from core.db.session import SessionLocal
from core.security import hash_api_key
from governance.audit import record_refusal


def get_db() -> Generator[Session, None, None]:
    """Open one database session per request and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _request_id(request: Request) -> str:
    """Return the request identifier created by the middleware."""
    return getattr(request.state, "request_id", "no-id")


def get_current_buyer(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> Buyer:
    """Authenticate and return the buyer identified by X-API-Key.

    Identity comes only from the API key, never from request-body data.
    The raw key is hashed for lookup and is never stored in the audit log.
    """
    if not x_api_key:
        record_refusal(
            db,
            event_type="auth_missing_key",
            detail=f"rid={_request_id(request)}",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header.",
        )

    record = (
        db.query(ApiKey)
        .filter_by(
            key_hash=hash_api_key(x_api_key),
            is_active=True,
        )
        .one_or_none()
    )

    if record is None:
        record_refusal(
            db,
            event_type="auth_invalid_key",
            detail=f"rid={_request_id(request)}",
        )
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


def get_answer_verifier():
    """Return the verifier function when LLM verification is enabled.

    Importing the LLM package is delayed until verification is enabled.
    Tests can replace this dependency with a fake verifier.
    """
    from core.config import settings

    if not settings.llm_verify_answers:
        return None

    from llm.verifier import verify_answer

    return verify_answer