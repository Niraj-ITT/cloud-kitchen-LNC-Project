from datetime import date
from decimal import Decimal

from django.db.models import Sum

from apps.inventory.models import Ingredient, IngredientBatch, Recipe, StockDeduction, WastageLog
from apps.menu.models import ComboItem


def list_ingredients():
    return Ingredient.objects.all()


def find_ingredient(ingredient_id: int):
    return Ingredient.objects.filter(pk=ingredient_id).first()


def create_ingredient(fields: dict) -> Ingredient:
    return Ingredient.objects.create(**fields)


def list_batches():
    return IngredientBatch.objects.select_related("ingredient").all()


def create_batch(fields: dict) -> IngredientBatch:
    return IngredientBatch.objects.create(**fields)


def get_valid_batch_total(ingredient: Ingredient, today: date) -> Decimal:
    total = IngredientBatch.objects.filter(
        ingredient=ingredient,
        expiry_date__gte=today,
        quantity_remaining__gt=0,
    ).aggregate(total=Sum("quantity_remaining"))["total"]
    return total if total is not None else Decimal("0.000")


def lock_ingredient_batches(ingredient: Ingredient):
    return list(
        IngredientBatch.objects.select_for_update()
        .filter(ingredient=ingredient)
        .order_by("expiry_date", "id")
    )


def get_recipes_for_item(menu_item):
    return list(Recipe.objects.select_related("ingredient").filter(menu_item=menu_item))


def create_recipe(menu_item, ingredient: Ingredient, quantity_required: Decimal) -> Recipe:
    recipe, _ = Recipe.objects.update_or_create(
        menu_item=menu_item,
        ingredient=ingredient,
        defaults={"quantity_required": quantity_required},
    )
    return recipe


def get_combo_items(combo):
    return list(ComboItem.objects.select_related("menu_item").filter(combo=combo))


def record_deduction(order, batch: IngredientBatch, quantity: Decimal) -> StockDeduction:
    return StockDeduction.objects.create(order=order, batch=batch, quantity=quantity)


def lock_order_deductions(order):
    return list(
        StockDeduction.objects.select_for_update().select_related("batch").filter(order=order)
    )


def find_batch_for_update(batch_id: int):
    return (
        IngredientBatch.objects.select_for_update()
        .select_related("ingredient")
        .filter(pk=batch_id)
        .first()
    )


def create_wastage_log(batch: IngredientBatch, quantity: Decimal, reason: str, cost: Decimal):
    return WastageLog.objects.create(batch=batch, quantity=quantity, reason=reason, cost=cost)


def list_batches_expiring_by(cutoff_date: date):
    return list(
        IngredientBatch.objects.select_related("ingredient").filter(
            quantity_remaining__gt=0,
            expiry_date__lte=cutoff_date,
        )
    )
