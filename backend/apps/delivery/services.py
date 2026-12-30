from datetime import timedelta

from django.db import transaction

from apps.audit.services import record_audit
from apps.common.clock import SystemClock
from apps.common.errors import NotFoundError, PermissionDeniedError, ValidationFailedError
from apps.delivery import repositories
from apps.delivery.domain.assignment import LeastLoadedInZone, PartnerCandidate
from apps.delivery.models import Delivery
from apps.kitchen_settings.services import get_settings
from apps.notifications.domain.events import DELIVERY_FAILED, DELIVERY_UNASSIGNED, DomainEvent
from apps.notifications.services import event_publisher


def list_zones(include_inactive: bool = False):
    if include_inactive:
        return repositories.list_all_zones()
    return repositories.list_active_zones()


def get_zone(zone_id: int):
    zone = repositories.find_zone(zone_id)
    if zone is None:
        raise NotFoundError(f"Delivery zone {zone_id} not found.")
    return zone


def create_zone(fields: dict):
    return repositories.create_zone(fields)


def update_zone(zone_id: int, changes: dict):
    return repositories.update_zone(get_zone(zone_id), changes)


def delete_zone(zone_id: int):
    repositories.delete_zone(get_zone(zone_id))


def list_customer_addresses(user):
    return repositories.list_customer_addresses(user)


def get_customer_address(user, address_id: int):
    address = repositories.find_address(address_id)
    if address is None:
        raise NotFoundError(f"Address {address_id} not found.")
    if address.user_id != user.id:
        raise PermissionDeniedError("You may only access your own addresses.")
    return address


def create_customer_address(user, fields: dict):
    return repositories.create_address(user, fields)


def update_customer_address(user, address_id: int, changes: dict):
    address = get_customer_address(user, address_id)
    return repositories.update_address(address, changes)


def delete_customer_address(user, address_id: int):
    address = get_customer_address(user, address_id)
    repositories.delete_address(address)


def assign_delivery(actor, order_id: int) -> Delivery:
    from apps.orders.models import Order
    from apps.orders.services import get_order_for_user

    order = get_order_for_user(actor, order_id)
    if order.order_type != Order.OrderType.DELIVERY:
        raise ValidationFailedError("Only DELIVERY orders can be assigned to a partner.")
    if order.status != Order.Status.READY:
        raise ValidationFailedError(f"Order #{order.id} must be READY before assignment.")
    if hasattr(order, "delivery"):
        raise ValidationFailedError(f"Order #{order.id} already has a delivery assigned.")

    settings = get_settings()
    partners = repositories.list_delivery_partners()
    candidates = [
        PartnerCandidate(
            partner_id=p.id,
            zone_id=p.zone_id,
            availability=p.availability,
            active_deliveries=repositories.count_active_deliveries(p),
        )
        for p in partners
    ]
    zone = order.address.zone
    chosen_id = LeastLoadedInZone().choose(
        candidates,
        zone_id=zone.id,
        neighbor_zone_id=zone.neighbor_zone_id,
        max_active=settings.max_active_deliveries,
    )
    partner = next(p for p in partners if p.id == chosen_id)
    delivery = repositories.create_delivery(order, partner)
    record_audit(
        actor,
        "DELIVERY_ASSIGNED",
        f"order:{order.id}",
        None,
        {"partner_id": partner.id, "delivery_id": delivery.id},
    )
    return delivery


def list_partner_deliveries(partner_user) -> list[dict]:
    partner = repositories.find_partner_for_user(partner_user)
    if partner is None:
        return []
    return [
        _serialize_partner_delivery(d) for d in repositories.list_deliveries_for_partner(partner)
    ]


def update_delivery_status(
    partner_user,
    delivery_id: int,
    new_status: str,
    failure_reason: str = "",
    cash_collected: bool = False,
    clock=None,
) -> Delivery:
    from apps.orders.models import Order
    from apps.orders.services import transition_order_status_system

    now = (clock or SystemClock()).now()
    with transaction.atomic():
        delivery = repositories.find_delivery_for_update(delivery_id)
        if delivery is None:
            raise NotFoundError(f"Delivery {delivery_id} not found.")
        if delivery.partner.user_id != partner_user.id:
            raise PermissionDeniedError("You may only update your own deliveries.")

        order = delivery.order
        if new_status == Delivery.Status.PICKED_UP:
            _ensure_delivery_status(delivery, Delivery.Status.ASSIGNED, new_status)
            delivery.status = Delivery.Status.PICKED_UP
            delivery.save(update_fields=["status"])
            transition_order_status_system(order, Order.Status.OUT_FOR_DELIVERY, partner_user)
        elif new_status == Delivery.Status.DELIVERED:
            _ensure_delivery_status(delivery, Delivery.Status.PICKED_UP, new_status)
            if order.payment_mode == Order.PaymentMode.COD and not cash_collected:
                raise ValidationFailedError("COD delivery requires cash_collected=true.")
            delivery.status = Delivery.Status.DELIVERED
            delivery.delivered_at = now
            delivery.save(update_fields=["status", "delivered_at"])
            if order.payment_mode == Order.PaymentMode.COD:
                order.payment_status = Order.PaymentStatus.PAID
                order.save(update_fields=["payment_status"])
            transition_order_status_system(order, Order.Status.DELIVERED, partner_user)
        elif new_status == Delivery.Status.FAILED:
            _ensure_delivery_status(delivery, Delivery.Status.PICKED_UP, new_status)
            delivery.status = Delivery.Status.FAILED
            delivery.failure_reason = failure_reason
            delivery.save(update_fields=["status", "failure_reason"])
            transition_order_status_system(order, Order.Status.DELIVERY_FAILED, partner_user)
            event_publisher.publish(
                DomainEvent(
                    event_type=DELIVERY_FAILED,
                    recipient="role:MANAGER",
                    message=f"Delivery failed for order #{order.id}: {failure_reason}",
                )
            )
        else:
            raise ValidationFailedError(f"Unsupported delivery status '{new_status}'.")
    return delivery


def check_unassigned_delivery_alerts(clock=None) -> None:
    from apps.orders.models import Order

    now = (clock or SystemClock()).now()
    threshold = get_settings().unassigned_delivery_alert_minutes
    cutoff = now - timedelta(minutes=threshold)
    unassigned = Order.objects.filter(
        order_type=Order.OrderType.DELIVERY,
        status=Order.Status.READY,
        delivery__isnull=True,
        confirmed_at__lt=cutoff,
    )
    for order in unassigned:
        event_publisher.publish(
            DomainEvent(
                event_type=DELIVERY_UNASSIGNED,
                recipient="role:MANAGER",
                message=(
                    f"Delivery order #{order.id} has been READY and unassigned for >{threshold}m."
                ),
                dedupe_key=f"delivery_unassigned:{order.id}",
            )
        )


def _ensure_delivery_status(delivery: Delivery, expected: str, target: str) -> None:
    if delivery.status != expected:
        raise ValidationFailedError(f"Cannot move delivery from {delivery.status} to {target}.")


def _serialize_partner_delivery(delivery: Delivery) -> dict:
    show_phone = delivery.status in (Delivery.Status.PICKED_UP, Delivery.Status.DELIVERED)
    customer = delivery.order.customer
    return {
        "id": delivery.id,
        "order_id": delivery.order_id,
        "status": delivery.status,
        "failure_reason": delivery.failure_reason,
        "address_text": delivery.order.address.address_text if delivery.order.address else "",
        "customer_first_name": customer.name.split(" ")[0],
        "customer_phone": customer.phone if show_phone else None,
        "payment_mode": delivery.order.payment_mode,
        "total": str(delivery.order.total),
        "items": [
            {"name": item.menu_item.name, "quantity": item.quantity}
            for item in delivery.order.items.all()
        ],
    }
