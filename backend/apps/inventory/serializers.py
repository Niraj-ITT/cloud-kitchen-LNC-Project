from rest_framework import serializers

from apps.inventory.models import Ingredient, IngredientBatch, Recipe, WastageLog


class IngredientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ["id", "name", "unit", "reorder_level"]


class IngredientBatchSerializer(serializers.ModelSerializer):
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)

    class Meta:
        model = IngredientBatch
        fields = [
            "id",
            "ingredient",
            "ingredient_name",
            "quantity_remaining",
            "unit_cost",
            "expiry_date",
            "created_at",
        ]


class RecipeInputSerializer(serializers.Serializer):
    ingredient_id = serializers.IntegerField()
    quantity_required = serializers.DecimalField(max_digits=10, decimal_places=3)


class RecipeSerializer(serializers.ModelSerializer):
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)
    unit = serializers.CharField(source="ingredient.unit", read_only=True)

    class Meta:
        model = Recipe
        fields = ["id", "menu_item", "ingredient", "ingredient_name", "unit", "quantity_required"]


class WastageInputSerializer(serializers.Serializer):
    batch_id = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=10, decimal_places=3)
    reason = serializers.ChoiceField(choices=WastageLog.Reason.values)


class WastageLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = WastageLog
        fields = ["id", "batch", "quantity", "reason", "cost", "logged_at"]
