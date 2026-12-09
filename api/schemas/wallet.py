"""Response schema for the read-only /wallet endpoint."""

from pydantic import BaseModel


class WalletResponse(BaseModel):
    buyer_name: str
    balance_usdc: float
    spent_today_usdc: float
    daily_cap_usdc: float
    remaining_today_usdc: float
    answer_price_usdc: float
    payment_mode: str
