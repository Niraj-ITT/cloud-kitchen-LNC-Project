from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal

from apps.common.errors import KitchenError
from apps.common.money import round_money

ZERO = Decimal("0.00")
HUNDRED = Decimal("100")


class InvalidCouponError(KitchenError):
    code = "INVALID_COUPON"
    http_status = 400


class DiscountStrategy(ABC):
    @abstractmethod
    def amount(self, subtotal: Decimal) -> Decimal:
        """Return the discount amount for the given subtotal."""


class NoDiscount(DiscountStrategy):
    def amount(self, subtotal: Decimal) -> Decimal:
        return ZERO


class PercentageDiscount(DiscountStrategy):
    def __init__(self, percent: Decimal):
        self._percent = percent

    def amount(self, subtotal: Decimal) -> Decimal:
        return round_money(subtotal * self._percent / HUNDRED)


class FlatDiscount(DiscountStrategy):
    def __init__(self, value: Decimal):
        self._value = value

    def amount(self, subtotal: Decimal) -> Decimal:
        return round_money(self._value)


class BuyXGetYDiscount(DiscountStrategy):
    def __init__(self, item_price: Decimal, item_qty: int, buy_qty: int, free_qty: int):
        self._item_price = item_price
        self._item_qty = item_qty
        self._buy_qty = buy_qty
        self._free_qty = free_qty

    def amount(self, subtotal: Decimal) -> Decimal:
        group_size = self._buy_qty + self._free_qty
        if group_size <= 0:
            return ZERO
        free_units = (self._item_qty // group_size) * self._free_qty
        return round_money(self._item_price * free_units)


@dataclass(frozen=True)
class CouponSnapshot:
    code: str
    coupon_type: str
    value: Decimal
    min_order: Decimal
    usage_limit: int
    usage_count: int
    expiry_date: date
    is_active: bool
    menu_item_id: int | None = None
    buy_quantity: int | None = None
    free_quantity: int | None = None


def validate_coupon(coupon: CouponSnapshot | None, subtotal: Decimal, today: date) -> None:
    if coupon is None or not coupon.is_active:
        raise InvalidCouponError("Coupon is missing or inactive.")
    if coupon.expiry_date < today:
        raise InvalidCouponError(f"Coupon '{coupon.code}' has expired.")
    if coupon.usage_count >= coupon.usage_limit:
        raise InvalidCouponError(f"Coupon '{coupon.code}' has reached its usage limit.")
    if subtotal < coupon.min_order:
        raise InvalidCouponError(
            f"Coupon '{coupon.code}' requires minimum order of {coupon.min_order}."
        )


def is_happy_hour(current_time: time, start: time | None, end: time | None) -> bool:
    if start is None or end is None:
        return False
    return start <= current_time < end


def calculate_discount_total(
    strategies: list[DiscountStrategy], subtotal: Decimal, stacking_rule: str
) -> Decimal:
    if not strategies:
        return ZERO
    amounts = [strategy.amount(subtotal) for strategy in strategies]
    if stacking_rule == "STACK":
        total = sum(amounts, ZERO)
    else:
        total = max(amounts, default=ZERO)
    return min(round_money(total), subtotal)
