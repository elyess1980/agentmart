"""Read-only wallet endpoint.

GET /wallet returns the balance and daily spending of the authenticated
buyer. The identity comes only from the API key, so a buyer can never
read another buyer's wallet. This endpoint never charges and never writes.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_buyer, get_db
from api.schemas.wallet import WalletResponse
from core.config import settings
from core.db.models import Buyer
from core.money import to_micro, to_usdc
from payments import wallet as w

router = APIRouter()


@router.get("/wallet", response_model=WalletResponse)
def get_wallet(
    buyer: Buyer = Depends(get_current_buyer),
    db: Session = Depends(get_db),
) -> WalletResponse:
    balance = w.get_balance(db, buyer.id)
    spent = w.spent_today(db, buyer.id)

    cap_micro = to_micro(settings.daily_spend_cap_usdc)
    remaining_micro = max(0, cap_micro - to_micro(spent))

    return WalletResponse(
        buyer_name=buyer.name,
        balance_usdc=balance,
        spent_today_usdc=spent,
        daily_cap_usdc=to_usdc(cap_micro),
        remaining_today_usdc=to_usdc(remaining_micro),
        answer_price_usdc=settings.answer_price_usdc,
        payment_mode=settings.payment_mode,
    )