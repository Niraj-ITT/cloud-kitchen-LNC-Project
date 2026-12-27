from decimal import Decimal

from apps.common.errors import KitchenError, ValidationFailedError
from apps.delivery.services import get_customer_address
from apps.kitchen_settings.services import get_settings
from apps.menu.services import get_menu_item
from apps.orders.domain.billing import NoDiscount, calculate_bill

ORDER_TYPE_DELIVERY = "DELIVERY"
ORDER_TYPE_PICKUP = "PICKUP"


class ItemUnavailableError(KitchenError):
    code = "ITEM_UNAVAILABLE"
    http_status = 400


def preview_order(customer, order_type: str, items: list[dict], address_id=None, coupon_code=None):
    if not items:
        raise ValidationFailedError("Order must contain at least one item.")

    subtotal = _calculate_subtotal(items)
    delivery_charge = _resolve_delivery_charge(customer, order_type, address_id)
    settings = get_settings()
    discount_amount = NoDiscount().amount(subtotal)
    bill = calculate_bill(subtotal, discount_amount, settings.gst_rate, delivery_charge)
    return {
        "subtotal": str(bill.subtotal),
        "discount": str(bill.discount),
        "taxable_amount": str(bill.taxable_amount),
        "tax": str(bill.tax),
        "delivery_charge": str(bill.delivery_charge),
        "total": str(bill.total),
        "coupon_error": None,
    }


def _calculate_subtotal(items: list[dict]) -> Decimal:
    subtotal = Decimal("0.00")
    for entry in items:
        item = get_menu_item(entry["menu_item_id"])
        if not item.is_available:
            raise ItemUnavailableError(f"Menu item '{item.name}' is currently unavailable.")
        subtotal += item.price * entry["quantity"]
    return subtotal


def _resolve_delivery_charge(customer, order_type: str, address_id) -> Decimal:
    if order_type == ORDER_TYPE_PICKUP:
        return Decimal("0.00")
    if address_id is None:
        raise ValidationFailedError("A delivery address is required for DELIVERY orders.")
    address = get_customer_address(customer, address_id)
    return address.zone.delivery_charge
