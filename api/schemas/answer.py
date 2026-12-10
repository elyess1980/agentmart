"""Request and response schemas for the /answer endpoint."""

from pydantic import BaseModel, ConfigDict, Field


class AnswerRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=2000)
    idempotency_key: str | None = Field(default=None, max_length=128)


class CitationOut(BaseModel):
    source: str
    chunk_id: str
    snippet: str


class PaymentReceipt(BaseModel):
    charged: bool
    amount_usdc: float
    balance_after: float
    transaction_id: int | None = None
    replayed: bool = False


class AnswerResponse(BaseModel):
    found: bool
    mode: str
    answer: str
    citations: list[CitationOut]
    retrieved_chunk_ids: list[str]
    price_usdc: float
    verified: bool | None = None
    payment: PaymentReceipt

