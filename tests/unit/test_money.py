"""Tests for the money helpers."""

from core.money import MICRO_PER_USDC, to_micro, to_usdc


def test_one_usdc_is_one_million_micro():
    assert to_micro(1) == MICRO_PER_USDC


def test_small_price_is_stored_exactly():
    assert to_micro(0.05) == 50_000


def test_round_trip_preserves_value():
    for value in (0, 0.01, 0.05, 1.23, 9.95, 10.0, 999.999999):
        assert to_usdc(to_micro(value)) == value


def test_rounding_at_the_micro_boundary():
    assert to_micro(0.0000005) in (0, 1)
