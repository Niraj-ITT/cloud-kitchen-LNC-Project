from django.contrib import admin

from apps.menu.models import MenuCategory, MenuItem


@admin.register(MenuCategory)
class MenuCategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name")


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "category", "price", "is_veg", "is_available", "is_combo")
    list_filter = ("category", "is_veg", "is_available", "is_combo")
    search_fields = ("name",)
