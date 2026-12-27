from apps.orders.models import Order, OrderItem, OrderStatusHistory


def create_order(fields: dict) -> Order:
    return Order.objects.create(**fields)


def create_order_items(order: Order, resolved_items: list[tuple]) -> None:
    OrderItem.objects.bulk_create(
        [
            OrderItem(order=order, menu_item=item, quantity=qty, unit_price=item.price)
            for item, qty in resolved_items
        ]
    )


def create_status_history(order: Order, from_status: str, to_status: str, changed_by):
    return OrderStatusHistory.objects.create(
        order=order,
        from_status=from_status,
        to_status=to_status,
        changed_by=changed_by,
    )


def find_order(order_id: int):
    return (
        Order.objects.select_related("customer", "address", "address__zone")
        .prefetch_related("items", "items__menu_item", "status_history")
        .filter(pk=order_id)
        .first()
    )


def list_all_orders():
    return (
        Order.objects.select_related("customer", "address", "address__zone")
        .prefetch_related("items", "items__menu_item")
        .all()
    )


def list_customer_orders(customer):
    return list_all_orders().filter(customer=customer)


def save_order(order: Order) -> Order:
    order.save()
    return order
