from collections import defaultdict
from decimal import Decimal
from zoneinfo import ZoneInfo

from apps.common.money import round_money
from apps.reports import repositories

IST = ZoneInfo("Asia/Kolkata")
ZERO = Decimal("0.00")


def get_sales_report() -> dict:
    orders = repositories.list_counted_orders()
    total_revenue = sum((o.total for o in orders), ZERO)
    by_payment_mode = _sum_by_payment_mode(orders)
    by_category, item_counts = _summarize_items(orders)
    ranked_items = sorted(item_counts.items(), key=lambda pair: (-pair[1], pair[0]))

    return {
        "total_orders": len(orders),
        "total_revenue": str(round_money(total_revenue)),
        "by_payment_mode": {k: str(round_money(v)) for k, v in by_payment_mode.items()},
        "by_category": {k: str(round_money(v)) for k, v in by_category.items()},
        "top_items": [{"name": name, "quantity": qty} for name, qty in ranked_items[:5]],
        "least_items": [
            {"name": name, "quantity": qty} for name, qty in list(reversed(ranked_items))[:5]
        ],
    }


def get_peak_hours_report() -> list[dict]:
    counts: dict[int, int] = defaultdict(int)
    for order in repositories.list_counted_orders():
        hour = order.created_at.astimezone(IST).hour
        counts[hour] += 1
    ranked = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return [{"hour": hour, "order_count": count} for hour, count in ranked]


def _sum_by_payment_mode(orders) -> dict[str, Decimal]:
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for order in orders:
        totals[order.payment_mode] += order.total
    return dict(totals)


def _summarize_items(orders) -> tuple[dict[str, Decimal], dict[str, int]]:
    by_category: dict[str, Decimal] = defaultdict(lambda: ZERO)
    item_counts: dict[str, int] = defaultdict(int)
    for order in orders:
        for item in order.items.all():
            category_name = item.menu_item.category.name
            by_category[category_name] += item.unit_price * item.quantity
            item_counts[item.menu_item.name] += item.quantity
    return dict(by_category), dict(item_counts)
