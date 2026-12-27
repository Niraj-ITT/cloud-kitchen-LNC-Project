from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import transaction

from apps.accounts.models import User
from apps.audit.services import record_audit
from apps.common.clock import SystemClock
from apps.common.errors import (
    KitchenError,
    NotFoundError,
    PermissionDeniedError,
    ValidationFailedError,
)
from apps.delivery.services import get_customer_address
from apps.kitchen_settings.services import get_settings
from apps.menu.services import get_menu_item
from apps.notifications.domain.events import ORDER_STATUS_CHANGED, DomainEvent
from apps.notifications.services import event_publisher
from apps.orders import repositories
from apps.orders.domain.billing import NoDiscount, calculate_bill
from apps.orders.domain.rules import (
    ZoneInactiveError,
    check_cod_limit,
    check_delivery_minimum,
    check_operating_hours,
)
from apps.orders.domain.state_machine import check_transition
from apps.orders.models import Order

IST = ZoneInfo("Asia/Kolkata")
ORDER_TYPE_DELIVERY = "DELIVERY"
ORDER_TYPE_PICKUP = "PICKUP"


class ItemUnavailableError(KitchenError):
    code = "ITEM_UNAVAILABLE"
    http_status = 400


def preview_order(customer, order_type: str, items: list[dict], address_id=None, coupon_code=None):
    if not items:
        raise ValidationFailedError("Order must contain at least one item.")
    resolved_items = _resolve_available_items(items)
    subtotal = sum((item.price * qty for item, qty in resolved_items), Decimal("0.00"))
    address = _resolve_delivery_address(customer, order_type, address_id)
    delivery_charge = address.zone.delivery_charge if address else Decimal("0.00")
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


def place_order(
    customer,
    order_type: str,
    items: list[dict],
    payment_mode: str,
    address_id=None,
    coupon_code=None,
    clock=None,
) -> Order:
    if not items:
        raise ValidationFailedError("Order must contain at least one item.")

    active_clock = clock or SystemClock()
    now = active_clock.now()
    settings = get_settings()
    check_operating_hours(now.astimezone(IST).time(), settings.opening_time, settings.closing_time)

    resolved_items = _resolve_available_items(items)
    subtotal = sum((item.price * qty for item, qty in resolved_items), Decimal("0.00"))
    address = _resolve_delivery_address(customer, order_type, address_id, require_active_zone=True)
    delivery_charge = address.zone.delivery_charge if address else Decimal("0.00")

    check_delivery_minimum(order_type, subtotal, settings.min_delivery_order)
    discount_amount = NoDiscount().amount(subtotal)
    bill = calculate_bill(subtotal, discount_amount, settings.gst_rate, delivery_charge)
    check_cod_limit(payment_mode, bill.total, settings.cod_limit)

    with transaction.atomic():
        order = repositories.create_order(
            {
                "customer": customer,
                "order_type": order_type,
                "status": Order.Status.PLACED,
                "address": address,
                "coupon_code": coupon_code or "",
                "subtotal": bill.subtotal,
                "discount": bill.discount,
                "taxable_amount": bill.taxable_amount,
                "tax": bill.tax,
                "delivery_charge": bill.delivery_charge,
                "total": bill.total,
                "payment_mode": payment_mode,
                "payment_status": Order.PaymentStatus.PENDING,
            }
        )
        repositories.create_order_items(order, resolved_items)
        if payment_mode == Order.PaymentMode.COD:
            confirm_order(order, actor=customer, clock=active_clock)
    return repositories.find_order(order.id)


def confirm_order(order: Order, actor=None, clock=None) -> Order:
    from apps.inventory.services import deduct_stock_for_order

    active_clock = clock or SystemClock()
    now = active_clock.now()
    from_status = order.status
    check_transition(from_status, Order.Status.CONFIRMED, order.order_type)
    with transaction.atomic():
        deduct_stock_for_order(order, today=now.astimezone(IST).date())
        order.status = Order.Status.CONFIRMED
        order.confirmed_at = now
        repositories.save_order(order)
    _record_transition(order, from_status, Order.Status.CONFIRMED, actor)
    return order


def cancel_order(actor, order_id: int, clock=None) -> Order:
    from apps.inventory.services import restore_stock_for_order

    order = _get_order_or_raise(order_id)
    if actor.role == User.Role.CUSTOMER and order.customer_id != actor.id:
        raise PermissionDeniedError("You may only cancel your own orders.")
    if actor.role not in (User.Role.CUSTOMER, User.Role.OWNER, User.Role.MANAGER):
        raise PermissionDeniedError("You are not allowed to cancel orders.")

    from_status = order.status
    check_transition(from_status, Order.Status.CANCELLED, order.order_type)
    with transaction.atomic():
        if from_status == Order.Status.CONFIRMED:
            restore_stock_for_order(order)
        order.status = Order.Status.CANCELLED
        repositories.save_order(order)
        from apps.payments.services import refund_paid_payment_if_present

        refund_paid_payment_if_present(order, actor=actor, reason="Order cancelled")
    _record_transition(order, from_status, Order.Status.CANCELLED, actor)
    return repositories.find_order(order.id)


def transition_order_status(actor, order_id: int, to_status: str, clock=None) -> Order:
    order = _get_order_or_raise(order_id)
    _ensure_role_can_transition(actor, to_status)
    from_status = order.status
    check_transition(from_status, to_status, order.order_type)
    order.status = to_status
    repositories.save_order(order)
    _record_transition(order, from_status, to_status, actor)
    return repositories.find_order(order.id)


def list_orders_for_user(user):
    if user.role == User.Role.CUSTOMER:
        return repositories.list_customer_orders(user)
    if user.role in (User.Role.OWNER, User.Role.MANAGER):
        return repositories.list_all_orders()
    raise PermissionDeniedError("You are not allowed to list orders.")


def get_order_for_user(user, order_id: int) -> Order:
    order = _get_order_or_raise(order_id)
    if user.role == User.Role.CUSTOMER and order.customer_id != user.id:
        raise PermissionDeniedError("You may only view your own orders.")
    if user.role not in (
        User.Role.CUSTOMER,
        User.Role.OWNER,
        User.Role.MANAGER,
        User.Role.KITCHEN_STAFF,
    ):
        raise PermissionDeniedError("You are not allowed to view this order.")
    return order


def refuse_order_modification(order_id: int):
    raise ValidationFailedError(
        f"Order {order_id} cannot be modified after placing. Please cancel and reorder."
    )


def _get_order_or_raise(order_id: int) -> Order:
    order = repositories.find_order(order_id)
    if order is None:
        raise NotFoundError(f"Order {order_id} not found.")
    return order


def _resolve_available_items(items: list[dict]) -> list[tuple]:
    resolved = []
    for entry in items:
        item = get_menu_item(entry["menu_item_id"])
        if not item.is_available:
            raise ItemUnavailableError(f"Menu item '{item.name}' is currently unavailable.")
        resolved.append((item, entry["quantity"]))
    return resolved


def _resolve_delivery_address(
    customer, order_type: str, address_id, require_active_zone: bool = False
):
    if order_type == ORDER_TYPE_PICKUP:
        return None
    if address_id is None:
        raise ValidationFailedError("A delivery address is required for DELIVERY orders.")
    address = get_customer_address(customer, address_id)
    if require_active_zone and not address.zone.is_active:
        raise ZoneInactiveError(f"Delivery zone '{address.zone.name}' is not currently served.")
    return address


def _ensure_role_can_transition(actor, to_status: str) -> None:
    kitchen_allowed = {Order.Status.PREPARING, Order.Status.READY}
    manager_allowed = kitchen_allowed | {Order.Status.COMPLETED}
    if actor.role == User.Role.KITCHEN_STAFF and to_status in kitchen_allowed:
        return
    if actor.role in (User.Role.OWNER, User.Role.MANAGER) and to_status in manager_allowed:
        return
    raise PermissionDeniedError(
        f"Role '{actor.role}' is not allowed to set order status to '{to_status}'."
    )


def _record_transition(order: Order, from_status: str, to_status: str, actor) -> None:
    repositories.create_status_history(order, from_status, to_status, actor)
    record_audit(
        user=actor,
        action="ORDER_STATUS_CHANGED",
        entity=f"order:{order.id}",
        old_value={"status": from_status},
        new_value={"status": to_status},
    )
    event_publisher.publish(
        DomainEvent(
            event_type=ORDER_STATUS_CHANGED,
            recipient=f"customer:{order.customer_id}",
            message=f"Order #{order.id} moved from {from_status} to {to_status}.",
        )
    )
