from apps.orders.models import Coupon, CouponUsage, Order, OrderItem, OrderStatusHistory


def find_coupon_by_code(code: str):
    return Coupon.objects.filter(code__iexact=code).first()


def find_coupon_by_code_for_update(code: str):
    return Coupon.objects.select_for_update().filter(code__iexact=code).first()


def find_coupon_by_id(coupon_id: int):
    return Coupon.objects.filter(pk=coupon_id).first()


def list_coupons():
    return Coupon.objects.all()


def create_coupon(fields: dict) -> Coupon:
    return Coupon.objects.create(**fields)


def update_coupon(coupon: Coupon, changes: dict) -> Coupon:
    for field, value in changes.items():
        setattr(coupon, field, value)
    coupon.save()
    return coupon


def count_coupon_usage(coupon: Coupon) -> int:
    return CouponUsage.objects.filter(coupon=coupon).count()


def record_coupon_usage(coupon: Coupon, customer, order: Order) -> CouponUsage:
    return CouponUsage.objects.create(coupon=coupon, customer=customer, order=order)


def customer_has_non_cancelled_order(customer) -> bool:
    return Order.objects.filter(customer=customer).exclude(status=Order.Status.CANCELLED).exists()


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


def find_order_for_update(order_id: int):
    return Order.objects.select_for_update().filter(pk=order_id).first()


def list_all_orders():
    return (
        Order.objects.select_related("customer", "address", "address__zone")
        .prefetch_related("items", "items__menu_item")
        .all()
    )


def list_customer_orders(customer):
    return list_all_orders().filter(customer=customer)


def list_active_kitchen_orders():
    return list(
        Order.objects.prefetch_related("items", "items__menu_item")
        .filter(status__in=[Order.Status.CONFIRMED, Order.Status.PREPARING])
        .order_by("confirmed_at", "id")
    )


def save_order(order: Order) -> Order:
    order.save()
    return order
