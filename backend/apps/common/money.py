from decimal import ROUND_HALF_UP, Decimal

TWO_DECIMAL_PLACES = Decimal("0.01")


def round_money(amount: Decimal) -> Decimal:
    return amount.quantize(TWO_DECIMAL_PLACES, rounding=ROUND_HALF_UP)
