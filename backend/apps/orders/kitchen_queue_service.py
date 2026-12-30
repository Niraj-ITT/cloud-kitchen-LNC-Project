from decimal import Decimal
from zoneinfo import ZoneInfo

from apps.common.clock import SystemClock
from apps.kitchen_settings.services import get_settings
from apps.notifications.domain.events import BUSY_KITCHEN, ORDER_DELAYED, DomainEvent
from apps.notifications.services import event_publisher
from apps.orders import repositories
from apps.orders.domain.priority import QueueCandidate, QueueWeights, build_priority_strategy
from apps.orders.models import Order

IST = ZoneInfo("Asia/Kolkata")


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
