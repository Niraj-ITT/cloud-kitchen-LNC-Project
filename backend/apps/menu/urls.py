from django.urls import path

from apps.menu.views import (
    ComboItemListCreateView,
    MenuCategoryListView,
    MenuItemDetailView,
    MenuItemListCreateView,
)

urlpatterns = [
    path("menu-categories", MenuCategoryListView.as_view(), name="menu-categories"),
    path("menu-items", MenuItemListCreateView.as_view(), name="menu-items"),
    path("menu-items/<int:item_id>", MenuItemDetailView.as_view(), name="menu-item-detail"),
    path(
        "menu-items/<int:combo_id>/combo-items",
        ComboItemListCreateView.as_view(),
        name="combo-items",
    ),
]
