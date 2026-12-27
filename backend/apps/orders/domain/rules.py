from datetime import time
from decimal import Decimal

from apps.common.errors import KitchenError


class KitchenClosedError(KitchenError):
    code = "KITCHEN_CLOSED"
    http_status = 400


class MinimumOrderNotMetError(KitchenError):
    code = "MINIMUM_ORDER_NOT_MET"
    http_status = 400


class CodLimitExceededError(KitchenError):
    code = "COD_LIMIT_EXCEEDED"
    http_status = 400


class ZoneInactiveError(KitchenError):
    code = "ZONE_INACTIVE"
    http_status = 400


def check_operating_hours(current_time: time, opening_time: time, closing_time: time) -> None:
    if not (opening_time <= current_time < closing_time):
        raise KitchenClosedError(
            f"Kitchen is closed. Operating hours are {opening_time} to {closing_time}."
        )


def check_delivery_minimum(order_type: str, subtotal: Decimal, min_delivery_order: Decimal) -> None:
    if order_type == "DELIVERY" and subtotal < min_delivery_order:
        raise MinimumOrderNotMetError(
            f"Minimum order for delivery is {min_delivery_order}. Current subtotal is {subtotal}."
        )


def check_cod_limit(payment_mode: str, total: Decimal, cod_limit: Decimal) -> None:
    if payment_mode == "COD" and total > cod_limit:
        raise CodLimitExceededError(
            f"Order total {total} exceeds COD limit {cod_limit}. Please use online payment."
        )
