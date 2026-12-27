from dataclasses import dataclass
from decimal import Decimal

from apps.common.money import round_money

ZERO = Decimal("0.00")
HUNDRED = Decimal("100")


class NoDiscount:
    def amount(self, subtotal: Decimal) -> Decimal:
        return ZERO


@dataclass(frozen=True)
class Bill:
    subtotal: Decimal
    discount: Decimal
    taxable_amount: Decimal
    tax: Decimal
    delivery_charge: Decimal
    total: Decimal


def calculate_bill(
    subtotal: Decimal,
    discount: Decimal,
    gst_rate: Decimal,
    delivery_charge: Decimal,
) -> Bill:
    applied_discount = min(max(discount, ZERO), subtotal)
    taxable_amount = round_money(subtotal - applied_discount)
    tax = round_money(taxable_amount * gst_rate / HUNDRED)
    normalized_delivery = round_money(delivery_charge)
    total = round_money(taxable_amount + tax + normalized_delivery)
    return Bill(
        subtotal=round_money(subtotal),
        discount=round_money(applied_discount),
        taxable_amount=taxable_amount,
        tax=tax,
        delivery_charge=normalized_delivery,
        total=total,
    )
