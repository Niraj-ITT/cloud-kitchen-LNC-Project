from rest_framework import serializers

from apps.menu.models import ComboItem, MenuCategory, MenuItem


class MenuCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuCategory
        fields = ["id", "name"]


class MenuItemSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    is_orderable = serializers.SerializerMethodField()

    class Meta:
        model = MenuItem
        fields = [
            "id",
            "category",
            "category_name",
            "name",
            "price",
            "is_veg",
            "prep_time_min",
            "is_available",
            "is_combo",
            "is_orderable",
        ]

    def get_is_orderable(self, obj) -> bool:
        from apps.inventory.services import is_menu_item_orderable

        return is_menu_item_orderable(obj)


class ComboItemSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="menu_item.name", read_only=True)

    class Meta:
        model = ComboItem
        fields = ["id", "combo", "menu_item", "item_name", "quantity"]


class ComboItemInputSerializer(serializers.Serializer):
    menu_item = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, default=1)
