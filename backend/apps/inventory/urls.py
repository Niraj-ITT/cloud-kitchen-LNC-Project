from django.urls import path

from apps.inventory.views import (
    BatchListCreateView,
    IngredientListCreateView,
    RecipeListCreateView,
    WastageCreateView,
)

urlpatterns = [
    path("inventory/ingredients", IngredientListCreateView.as_view(), name="ingredients"),
    path("inventory/batches", BatchListCreateView.as_view(), name="batches"),
    path("inventory/wastage", WastageCreateView.as_view(), name="wastage"),
    path("menu-items/<int:item_id>/recipes", RecipeListCreateView.as_view(), name="recipes"),
]
