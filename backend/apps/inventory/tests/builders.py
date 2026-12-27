from datetime import date, timedelta
from decimal import Decimal

from apps.inventory.models import Ingredient, IngredientBatch, Recipe


def create_ingredient(
    name: str = "Paneer",
    unit: str = "kg",
    reorder_level: Decimal = Decimal("1.000"),
) -> Ingredient:
    return Ingredient.objects.create(name=name, unit=unit, reorder_level=reorder_level)


def create_batch(
    ingredient: Ingredient,
    quantity: Decimal = Decimal("5.000"),
    expiry_date: date | None = None,
    unit_cost: Decimal = Decimal("200.00"),
) -> IngredientBatch:
    if expiry_date is None:
        expiry_date = date(2026, 6, 1) + timedelta(days=10)
    return IngredientBatch.objects.create(
        ingredient=ingredient,
        quantity_remaining=quantity,
        unit_cost=unit_cost,
        expiry_date=expiry_date,
    )


def create_recipe(menu_item, ingredient: Ingredient, quantity_required: Decimal) -> Recipe:
    return Recipe.objects.create(
        menu_item=menu_item,
        ingredient=ingredient,
        quantity_required=quantity_required,
    )
