from django.contrib import admin

from apps.inventory.models import Ingredient, IngredientBatch, Recipe


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "unit", "reorder_level")


@admin.register(IngredientBatch)
class IngredientBatchAdmin(admin.ModelAdmin):
    list_display = ("id", "ingredient", "quantity_remaining", "unit_cost", "expiry_date")


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = ("id", "menu_item", "ingredient", "quantity_required")
