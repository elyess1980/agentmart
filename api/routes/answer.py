"""Paid answer endpoint.

Safe order:
1. authenticate the buyer
2. check balance and daily cap without charging
3. build the cited answer
4. if no answer was found, charge nothing
5. verify the answer against its citations (LLM), charge nothing on FAIL
6. charge only after a verified answer
7. return the answer and payment receipt

Idempotency keys are scoped to the authenticated buyer and bound to the
question. A replay is never verified again: it costs no LLM quota.
Verification is fail-open: if the LLM is unavailable, the answer is billed.
"""

import hashlib

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from api.deps import get_answer_verifier, get_current_buyer, get_db
from api.schemas.answer import (
    AnswerRequest,
    AnswerResponse,
    CitationOut,
    PaymentReceipt,
)
from core.config import settings
from core.db.models import Buyer, Transaction
from governance.audit import record_refusal
from payments import wallet as w
from rag.answerer import build_answer

router = APIRouter()


def _question_fingerprint(question: str) -> str:
    normalized = " ".join(question.lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def _internal_idempotency_key(buyer_id: int, client_key: str | None) -> str | None:
    if not client_key:
        return None

    value = f"{buyer_id}:{client_key}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _find_existing(
    db: Session,
    internal_key: str | None,
) -> Transaction | None:
    if not internal_key:
        return None

    return (
        db.query(Transaction)
        .filter_by(idempotency_key=internal_key)
        .one_or_none()
    )


@router.post("/answer", response_model=AnswerResponse)
def post_answer(
    payload: AnswerRequest,
    request: Request,
    buyer: Buyer = Depends(get_current_buyer),
    db: Session = Depends(get_db),
    verifier=Depends(get_answer_verifier),
) -> AnswerResponse:
    retriever = getattr(request.app.state, "retriever", None)
    if retriever is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Corpus is not loaded.",
        )

    price = settings.answer_price_usdc
    internal_key = _internal_idempotency_key(
        buyer.id,
        payload.idempotency_key,
    )
    fingerprint = _question_fingerprint(payload.question)
    transaction_reason = f"answer:{fingerprint}"
    existing = _find_existing(db, internal_key)

    if existing is not None and existing.reason != transaction_reason:
        record_refusal(
            db,
            event_type="idempotency_conflict",
            detail=f"buyer_id={buyer.id} key_reused",
            buyer_id=buyer.id,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Idempotency key was already used for a different question.",
        )

    if existing is None:
        balance = w.get_balance(db, buyer.id)

        if balance < price:
            record_refusal(
                db,
                event_type="payment_insufficient_funds",
                detail=f"balance={balance} price={price}",
                buyer_id=buyer.id,
            )
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Insufficient funds: balance={balance}, price={price}.",
            )

        if w.spent_today(db, buyer.id) + price > settings.daily_spend_cap_usdc:
            record_refusal(
                db,
                event_type="payment_daily_cap",
                detail=f"spent_today={w.spent_today(db, buyer.id)} price={price}",
                buyer_id=buyer.id,
            )
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Daily spend cap reached for this buyer.",
            )

    result = build_answer(
        payload.question,
        retriever,
        price_usdc=price,
    )

    if not result.found:
        return AnswerResponse(
            found=False,
            mode=result.mode,
            answer=result.answer,
            citations=[],
            retrieved_chunk_ids=[],
            price_usdc=0.0,
            verified=None,
            payment=PaymentReceipt(
                charged=False,
                amount_usdc=0.0,
                balance_after=w.get_balance(db, buyer.id),
            ),
        )

    # A replay was already paid and already verified: do not spend quota again.
    verified: bool | None = None
    if verifier is not None and existing is None:
        verdict = verifier(
            payload.question,
            result.answer,
            [c.snippet for c in result.citations],
        )
        verified = verdict.passed

        if not verdict.passed:
            record_refusal(
                db,
                event_type="answer_failed_verification",
                detail=f"buyer_id={buyer.id} reason={verdict.reason}",
                buyer_id=buyer.id,
            )
            return AnswerResponse(
                found=False,
                mode=result.mode,
                answer=(
                    "The answer could not be verified against its sources, "
                    "so nothing was charged."
                ),
                citations=[],
                retrieved_chunk_ids=result.retrieved_chunk_ids,
                price_usdc=0.0,
                verified=False,
                payment=PaymentReceipt(
                    charged=False,
                    amount_usdc=0.0,
                    balance_after=w.get_balance(db, buyer.id),
                ),
            )

    try:
        charge = w.charge(
            db,
            buyer_id=buyer.id,
            amount_usdc=price,
            idempotency_key=internal_key,
            reason=transaction_reason,
        )
    except (w.InsufficientFunds, w.DailyCapExceeded) as exc:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=str(exc),
        ) from exc
    except w.BuyerInactive as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    citations = [
        CitationOut(
            source=c.source,
            chunk_id=c.chunk_id,
            snippet=c.snippet,
        )
        for c in result.citations
    ]

    return AnswerResponse(
        found=True,
        mode=result.mode,
        answer=result.answer,
        citations=citations,
        retrieved_chunk_ids=result.retrieved_chunk_ids,
        price_usdc=result.price_usdc,
        verified=verified,
        payment=PaymentReceipt(
            charged=not charge.replayed,
            amount_usdc=charge.amount_usdc,
            balance_after=charge.balance_after,
            transaction_id=charge.transaction_id,
            replayed=charge.replayed,
        ),
    )