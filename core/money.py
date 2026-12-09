"""Money helpers: convert between USDC (display) and micro-USDC (storage).

Rule: all arithmetic happens in integer micro-USDC. USDC floats appear only
at the edges, to receive values from configuration and to return values to
the API client.
"""

from __future__ import annotations

MICRO_PER_USDC = 1_000_000


def to_micro(amount_usdc: float | int | str) -> int:
    """Convert a USDC value to integer micro-USDC, rounded to the nearest unit.

    Accepts strings to avoid float literals when callers can use them.
    Negative amounts are allowed (the caller decides if they make sense).
    """
    if isinstance(amount_usdc, str):
        amount_usdc = float(amount_usdc)
    return int(round(float(amount_usdc) * MICRO_PER_USDC))


def to_usdc(amount_micro: int) -> float:
    """Convert micro-USDC back to USDC for display with 6 decimal places."""
    return round(int(amount_micro) / MICRO_PER_USDC, 6)
