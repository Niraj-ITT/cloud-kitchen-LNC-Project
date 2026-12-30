from apps.orders.models import Order

COUNTED_STATUSES = [
    Order.Status.CONFIRMED,
    Order.Status.PREPARING,
    Order.Status.READY,
    Order.Status.OUT_FOR_DELIVERY,
    Order.Status.DELIVERED,
    Order.Status.COMPLETED,
]


def list_counted_orders():
    return list(
        Order.objects.prefetch_related("items", "items__menu_item", "items__menu_item__category")
        .filter(status__in=COUNTED_STATUSES)
        .order_by("created_at", "id")
    )
