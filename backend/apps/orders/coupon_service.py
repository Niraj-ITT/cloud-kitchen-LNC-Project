from decimal import Decimal

from apps.audit.services import record_audit
from apps.common.errors import NotFoundError
from apps.orders import repositories
from apps.orders.domain.discounts import (
    BuyXGetYDiscount,
    CouponSnapshot,
    FlatDiscount,
    PercentageDiscount,
    calculate_discount_total,
    is_happy_hour,
    validate_coupon,
)
from apps.orders.models import Coupon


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


def compute_discount(
    customer, resolved_items, subtotal, coupon_code, settings, now_ist, lock_coupon: bool = False
):
    strategies = []
    coupon = None
    if coupon_code:
        finder = (
            repositories.find_coupon_by_code_for_update
            if lock_coupon
            else repositories.find_coupon_by_code
        )
        coupon = finder(coupon_code)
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
