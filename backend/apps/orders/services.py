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
from apps.notifications.domain.events import (
    BUSY_KITCHEN,
    ORDER_DELAYED,
    ORDER_STATUS_CHANGED,
    DomainEvent,
)
from apps.notifications.services import event_publisher
from apps.orders import repositories
from apps.orders.domain.billing import calculate_bill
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
from apps.orders.domain.priority import (
    QueueCandidate,
    QueueWeights,
    build_priority_strategy,
)
from apps.orders.domain.rules import (
    ZoneInactiveError,
    check_cod_limit,
    check_delivery_minimum,
    check_operating_hours,
)
from apps.orders.domain.state_machine import check_transition
from apps.orders.models import Coupon, Order

IST = ZoneInfo("Asia/Kolkata")
ORDER_TYPE_DELIVERY = "DELIVERY"
ORDER_TYPE_PICKUP = "PICKUP"


class ItemUnavailableError(KitchenError):
    code = "ITEM_UNAVAILABLE"
    http_status = 400


def preview_order(
    customer,
    order_type: str,
    items: list[dict],
    address_id=None,
    coupon_code=None,
    clock=None,
):
    if not items:
        raise ValidationFailedError("Order must contain at least one item.")
    active_clock = clock or SystemClock()
    now_ist = active_clock.now().astimezone(IST)
    resolved_items = _resolve_available_items(items)
    subtotal = sum((item.price * qty for item, qty in resolved_items), Decimal("0.00"))
    address = _resolve_delivery_address(customer, order_type, address_id)
    delivery_charge = address.zone.delivery_charge if address else Decimal("0.00")
    settings = get_settings()

    coupon_error = None
    coupon = None
    try:
        discount_amount, coupon = _compute_discount(
            customer, resolved_items, subtotal, coupon_code, settings, now_ist
        )
    except InvalidCouponError as exc:
        coupon_error = exc.message
        discount_amount, _ = _compute_discount(
            customer, resolved_items, subtotal, None, settings, now_ist
        )

    bill = calculate_bill(subtotal, discount_amount, settings.gst_rate, delivery_charge)
    return {
        "subtotal": str(bill.subtotal),
        "discount": str(bill.discount),
        "taxable_amount": str(bill.taxable_amount),
        "tax": str(bill.tax),
        "delivery_charge": str(bill.delivery_charge),
        "total": str(bill.total),
        "coupon_error": coupon_error,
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
    now_ist = active_clock.now().astimezone(IST)
    settings = get_settings()
    check_operating_hours(now_ist.time(), settings.opening_time, settings.closing_time)

    resolved_items = _resolve_available_items(items)
    subtotal = sum((item.price * qty for item, qty in resolved_items), Decimal("0.00"))
    address = _resolve_delivery_address(customer, order_type, address_id, require_active_zone=True)
    delivery_charge = address.zone.delivery_charge if address else Decimal("0.00")

    check_delivery_minimum(order_type, subtotal, settings.min_delivery_order)
    discount_amount, coupon = _compute_discount(
        customer, resolved_items, subtotal, coupon_code, settings, now_ist
    )
    bill = calculate_bill(subtotal, discount_amount, settings.gst_rate, delivery_charge)
    check_cod_limit(payment_mode, bill.total, settings.cod_limit)

    with transaction.atomic():
        order = repositories.create_order(
            {
                "customer": customer,
                "order_type": order_type,
                "status": Order.Status.PLACED,
                "address": address,
                "coupon_code": coupon.code if coupon else "",
                "coupon": coupon,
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
        if coupon is not None:
            repositories.record_coupon_usage(coupon, customer, order)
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


def transition_order_status_system(order: Order, to_status: str, actor=None) -> Order:
    from_status = order.status
    check_transition(from_status, to_status, order.order_type)
    order.status = to_status
    repositories.save_order(order)
    _record_transition(order, from_status, to_status, actor)
    return order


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


def get_kitchen_queue(clock=None) -> list[dict]:
    now = (clock or SystemClock()).now()
    settings = get_settings()
    weights = QueueWeights(
        waiting_weight=settings.waiting_weight,
        delayed_bonus=settings.delayed_bonus,
        delivery_bonus=settings.delivery_bonus,
        prep_time_weight=settings.prep_time_weight,
    )
    strategy = build_priority_strategy(settings.queue_strategy, weights)
    orders = repositories.list_active_kitchen_orders()
    order_map = {order.id: order for order in orders}
    candidates = [_build_queue_candidate(order, now) for order in orders]
    sorted_candidates = strategy.sort(candidates)
    return [_serialize_queue_entry(order_map[c.order_id], c) for c in sorted_candidates]


def check_kitchen_alerts(clock=None) -> None:
    now = (clock or SystemClock()).now()
    settings = get_settings()
    orders = repositories.list_active_kitchen_orders()
    for order in orders:
        candidate = _build_queue_candidate(order, now)
        if candidate.is_delayed:
            event_publisher.publish(
                DomainEvent(
                    event_type=ORDER_DELAYED,
                    recipient="role:MANAGER",
                    message=f"Order #{order.id} is delayed ({candidate.waiting_minutes} min).",
                    dedupe_key=f"order_delayed:{order.id}",
                )
            )
    if len(orders) > settings.busy_kitchen_threshold:
        now_ist = now.astimezone(IST)
        event_publisher.publish(
            DomainEvent(
                event_type=BUSY_KITCHEN,
                recipient="role:MANAGER",
                message=f"Kitchen busy: {len(orders)} active orders.",
                dedupe_key=f"busy_kitchen:{now_ist.date().isoformat()}:{now_ist.hour}",
            )
        )


def _build_queue_candidate(order: Order, now) -> QueueCandidate:
    confirmed = order.confirmed_at or order.created_at
    waiting_seconds = max((now - confirmed).total_seconds(), 0)
    waiting_minutes = Decimal(str(round(waiting_seconds / 60, 2)))
    prep_times = [item.menu_item.prep_time_min for item in order.items.all()]
    max_prep = max(prep_times, default=0)
    is_delayed = waiting_minutes > Decimal(max_prep)
    return QueueCandidate(
        order_id=order.id,
        order_type=order.order_type,
        confirmed_at=confirmed,
        waiting_minutes=waiting_minutes,
        max_prep_time_min=max_prep,
        is_delayed=is_delayed,
    )


def _serialize_queue_entry(order: Order, candidate: QueueCandidate) -> dict:
    return {
        "id": order.id,
        "order_type": order.order_type,
        "status": order.status,
        "waiting_minutes": str(candidate.waiting_minutes),
        "max_prep_time_min": candidate.max_prep_time_min,
        "is_delayed": candidate.is_delayed,
        "items": [
            {"menu_item": item.menu_item_id, "name": item.menu_item.name, "quantity": item.quantity}
            for item in order.items.all()
        ],
    }


def list_coupons():
    return repositories.list_coupons()


def get_coupon(coupon_id: int) -> Coupon:
    coupon = repositories.find_coupon_by_id(coupon_id)
    if coupon is None:
        raise NotFoundError(f"Coupon {coupon_id} not found.")
    return coupon


def create_coupon(actor, fields: dict) -> Coupon:
    coupon = repositories.create_coupon(fields)
    record_audit(
        actor,
        "COUPON_CREATED",
        f"coupon:{coupon.id}",
        None,
        {"code": coupon.code, "type": coupon.type, "value": str(coupon.value)},
    )
    return coupon


def update_coupon(actor, coupon_id: int, changes: dict) -> Coupon:
    coupon = get_coupon(coupon_id)
    old_values = {field: str(getattr(coupon, field)) for field in changes}
    updated = repositories.update_coupon(coupon, changes)
    new_values = {field: str(getattr(updated, field)) for field in changes}
    record_audit(actor, "COUPON_UPDATED", f"coupon:{updated.id}", old_values, new_values)
    return updated


def _compute_discount(customer, resolved_items, subtotal, coupon_code, settings, now_ist):
    strategies = []
    coupon = None
    if coupon_code:
        coupon = repositories.find_coupon_by_code(coupon_code)
        snapshot = _to_coupon_snapshot(coupon)
        validate_coupon(snapshot, subtotal, now_ist.date())
        strategies.append(_build_coupon_strategy(coupon, resolved_items))

    if settings.happy_hour_percent > Decimal("0.00") and is_happy_hour(
        now_ist.time(), settings.happy_hour_start, settings.happy_hour_end
    ):
        strategies.append(PercentageDiscount(settings.happy_hour_percent))

    if settings.first_order_percent > Decimal("0.00") and not (
        repositories.customer_has_non_cancelled_order(customer)
    ):
        strategies.append(PercentageDiscount(settings.first_order_percent))

    discount = calculate_discount_total(strategies, subtotal, settings.stacking_rule)
    return discount, coupon


def _to_coupon_snapshot(coupon: Coupon | None) -> CouponSnapshot | None:
    if coupon is None:
        return None
    return CouponSnapshot(
        code=coupon.code,
        coupon_type=coupon.type,
        value=coupon.value,
        min_order=coupon.min_order,
        usage_limit=coupon.usage_limit,
        usage_count=repositories.count_coupon_usage(coupon),
        expiry_date=coupon.expiry_date,
        is_active=coupon.is_active,
        menu_item_id=coupon.menu_item_id,
        buy_quantity=coupon.buy_quantity,
        free_quantity=coupon.free_quantity,
    )


def _build_coupon_strategy(coupon: Coupon, resolved_items):
    if coupon.type == Coupon.Type.PERCENTAGE:
        return PercentageDiscount(coupon.value)
    if coupon.type == Coupon.Type.FLAT:
        return FlatDiscount(coupon.value)
    item_price = Decimal("0.00")
    item_qty = 0
    for item, qty in resolved_items:
        if item.id == coupon.menu_item_id:
            item_price = item.price
            item_qty += qty
    return BuyXGetYDiscount(
        item_price=item_price,
        item_qty=item_qty,
        buy_qty=coupon.buy_quantity or 0,
        free_qty=coupon.free_quantity or 0,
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
