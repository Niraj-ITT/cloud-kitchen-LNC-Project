from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import transaction

from apps.audit.services import record_audit
from apps.common.clock import SystemClock
from apps.common.errors import NotFoundError, ValidationFailedError
from apps.common.money import round_money
from apps.inventory import repositories
from apps.inventory.domain.fefo import BatchStock, allocate_fefo
from apps.kitchen_settings.services import get_settings
from apps.notifications.domain.events import EXPIRY_NEAR, LOW_STOCK, DomainEvent
from apps.notifications.services import event_publisher

IST = ZoneInfo("Asia/Kolkata")


def get_ingredient(ingredient_id: int):
    ingredient = repositories.find_ingredient(ingredient_id)
    if ingredient is None:
        raise NotFoundError(f"Ingredient {ingredient_id} not found.")
    return ingredient


def list_ingredients_with_totals(today: date | None = None):
    check_date = today or date.today()
    return [
        {
            "id": ing.id,
            "name": ing.name,
            "unit": ing.unit,
            "reorder_level": str(ing.reorder_level),
            "total_stock": str(repositories.get_valid_batch_total(ing, check_date)),
        }
        for ing in repositories.list_ingredients()
    ]


def get_ingredient_total_stock(ingredient, today: date | None = None) -> Decimal:
    return repositories.get_valid_batch_total(ingredient, today or date.today())


def collect_required_ingredients(order_items) -> dict:
    totals = defaultdict(Decimal)
    for order_item in order_items:
        _add_item_requirements(totals, order_item.menu_item, order_item.quantity)
    return dict(totals)


def is_menu_item_orderable(menu_item, today: date | None = None) -> bool:
    if not menu_item.is_available:
        return False
    check_date = today or date.today()
    requirements: dict = defaultdict(Decimal)
    _add_item_requirements(requirements, menu_item, 1)
    for ingredient, qty_needed in requirements.items():
        if repositories.get_valid_batch_total(ingredient, check_date) < qty_needed:
            return False
    return True


def deduct_stock_for_order(order, today: date | None = None) -> None:
    check_date = today or date.today()
    requirements = collect_required_ingredients(order.items.select_related("menu_item").all())
    with transaction.atomic():
        for ingredient, required_qty in requirements.items():
            _deduct_single_ingredient(order, ingredient, required_qty, check_date)


def restore_stock_for_order(order) -> None:
    with transaction.atomic():
        deductions = repositories.lock_order_deductions(order)
        for deduction in deductions:
            batch = deduction.batch
            batch.quantity_remaining += deduction.quantity
            batch.save(update_fields=["quantity_remaining"])
            deduction.delete()


def create_ingredient(fields: dict):
    return repositories.create_ingredient(fields)


def list_batches():
    return repositories.list_batches()


def create_batch(fields: dict):
    return repositories.create_batch(fields)


def list_recipes_for_item(menu_item):
    return repositories.get_recipes_for_item(menu_item)


def set_recipe(menu_item, ingredient_id: int, quantity_required: Decimal):
    return repositories.create_recipe(menu_item, get_ingredient(ingredient_id), quantity_required)


def log_wastage(actor, batch_id: int, quantity: Decimal, reason: str):
    if quantity <= Decimal("0.000"):
        raise ValidationFailedError("Wastage quantity must be positive.")
    with transaction.atomic():
        batch = repositories.find_batch_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"Batch {batch_id} not found.")
        if quantity > batch.quantity_remaining:
            raise ValidationFailedError(
                f"Cannot log wastage of {quantity}; batch #{batch.id} has only "
                f"{batch.quantity_remaining} remaining."
            )
        batch.quantity_remaining -= quantity
        batch.save(update_fields=["quantity_remaining"])
        cost = round_money(quantity * batch.unit_cost)
        log = repositories.create_wastage_log(batch, quantity, reason, cost)
        record_audit(
            actor,
            "WASTAGE_LOGGED",
            f"batch:{batch.id}",
            None,
            {"quantity": str(quantity), "reason": reason, "cost": str(cost)},
        )
    return log


def check_expiry_alerts(clock=None) -> None:
    today = (clock or SystemClock()).now().astimezone(IST).date()
    alert_days = get_settings().expiry_alert_days
    cutoff = today + timedelta(days=alert_days)
    for batch in repositories.list_batches_expiring_by(cutoff):
        event_publisher.publish(
            DomainEvent(
                event_type=EXPIRY_NEAR,
                recipient="role:MANAGER",
                message=(
                    f"Batch #{batch.id} of {batch.ingredient.name} expires on {batch.expiry_date}."
                ),
                dedupe_key=f"expiry_near:{batch.id}",
            )
        )


def _add_item_requirements(totals: dict, menu_item, multiplier: int, visited=None) -> None:
    path = set() if visited is None else visited
    if menu_item.id in path:
        return
    if menu_item.is_combo:
        next_path = path | {menu_item.id}
        for combo_item in repositories.get_combo_items(menu_item):
            _add_item_requirements(
                totals, combo_item.menu_item, combo_item.quantity * multiplier, next_path
            )
        return
    for recipe in repositories.get_recipes_for_item(menu_item):
        totals[recipe.ingredient] += recipe.quantity_required * multiplier


def _deduct_single_ingredient(order, ingredient, required_qty: Decimal, today: date) -> None:
    locked_batches = repositories.lock_ingredient_batches(ingredient)
    total_before = sum(
        (b.quantity_remaining for b in locked_batches if b.expiry_date >= today),
        Decimal("0.000"),
    )
    batch_stocks = [
        BatchStock(
            batch_id=b.id,
            quantity_remaining=b.quantity_remaining,
            expiry_date=b.expiry_date,
        )
        for b in locked_batches
    ]
    allocations = allocate_fefo(batch_stocks, required_qty, today)
    batch_map = {b.id: b for b in locked_batches}
    for alloc in allocations:
        batch = batch_map[alloc.batch_id]
        batch.quantity_remaining -= alloc.quantity
        batch.save(update_fields=["quantity_remaining"])
        repositories.record_deduction(order, batch, alloc.quantity)

    total_after = total_before - required_qty
    if total_before > ingredient.reorder_level and total_after <= ingredient.reorder_level:
        event_publisher.publish(
            DomainEvent(
                event_type=LOW_STOCK,
                recipient="role:MANAGER",
                message=f"Low stock for {ingredient.name}: {total_after} {ingredient.unit} left.",
            )
        )
