"""Write refusals and admin events to the audit log.

Never stores a raw API key or secret: only short reason labels.
"""

from sqlalchemy.orm import Session

from core.db.models import AuditLog


def record_refusal(
    db: Session,
    event_type: str,
    detail: str,
    buyer_id: int | None = None,
    amount_usdc: float = 0.0,
) -> None:
    db.add(
        AuditLog(
            buyer_id=buyer_id,
            event_type=event_type,
            detail=detail[:500],
            amount_usdc=amount_usdc,
        )
    )
    db.commit()
