from django.urls import path

from apps.menu.views import MenuCategoryListView, MenuItemDetailView, MenuItemListCreateView

urlpatterns = [
    path("menu-categories", MenuCategoryListView.as_view(), name="menu-categories"),
    path("menu-items", MenuItemListCreateView.as_view(), name="menu-items"),
    path("menu-items/<int:item_id>", MenuItemDetailView.as_view(), name="menu-item-detail"),
]
