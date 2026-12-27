from datetime import date, time
from decimal import Decimal

import pytest

from apps.orders.domain.discounts import (
    BuyXGetYDiscount,
    CouponSnapshot,
    FlatDiscount,
    InvalidCouponError,
    PercentageDiscount,
    calculate_discount_total,
    is_happy_hour,
    validate_coupon,
)


def _snapshot(**overrides):
    defaults = {
        "code": "SAVE20",
        "coupon_type": "PERCENTAGE",
        "value": Decimal("20.00"),
        "min_order": Decimal("200.00"),
        "usage_limit": 10,
        "usage_count": 0,
        "expiry_date": date(2026, 12, 31),
        "is_active": True,
    }
    defaults.update(overrides)
    return CouponSnapshot(**defaults)


def test_sc_15_expired_coupon_is_rejected():
    coupon = _snapshot(expiry_date=date(2026, 5, 31))

    with pytest.raises(InvalidCouponError, match="expired"):
        validate_coupon(coupon, Decimal("500.00"), date(2026, 6, 1))


def test_sc_16_coupon_at_usage_limit_is_rejected():
    coupon = _snapshot(usage_limit=5, usage_count=5)

    with pytest.raises(InvalidCouponError, match="usage limit"):
        validate_coupon(coupon, Decimal("500.00"), date(2026, 6, 1))


def test_coupon_below_min_order_is_rejected():
    coupon = _snapshot(min_order=Decimal("300.00"))

    with pytest.raises(InvalidCouponError, match="minimum"):
        validate_coupon(coupon, Decimal("200.00"), date(2026, 6, 1))


def test_inactive_coupon_is_rejected():
    coupon = _snapshot(is_active=False)

    with pytest.raises(InvalidCouponError, match="inactive"):
        validate_coupon(coupon, Decimal("500.00"), date(2026, 6, 1))


def test_sc_17_best_only_keeps_largest_single_discount():
    strategies = [FlatDiscount(Decimal("50.00")), PercentageDiscount(Decimal("20.00"))]

    total = calculate_discount_total(strategies, Decimal("500.00"), "BEST_ONLY")

    assert total == Decimal("100.00")


def test_stack_adds_discounts_and_caps_at_subtotal():
    strategies = [FlatDiscount(Decimal("120.00")), FlatDiscount(Decimal("100.00"))]

    assert calculate_discount_total(strategies, Decimal("500.00"), "STACK") == Decimal("220.00")
    assert calculate_discount_total(strategies, Decimal("150.00"), "STACK") == Decimal("150.00")


def test_buy_x_get_y_discount_calculates_free_units():
    # Buy 2 get 1 free on item priced 100, cart has 3 -> 1 free unit = 100
    strategy = BuyXGetYDiscount(item_price=Decimal("100.00"), item_qty=3, buy_qty=2, free_qty=1)

    assert strategy.amount(Decimal("300.00")) == Decimal("100.00")


def test_is_happy_hour_window():
    assert is_happy_hour(time(15, 0), time(14, 0), time(17, 0)) is True
    assert is_happy_hour(time(17, 0), time(14, 0), time(17, 0)) is False
