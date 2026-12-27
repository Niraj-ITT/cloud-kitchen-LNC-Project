from decimal import Decimal

from django.db import models

from apps.menu.models import MenuItem
from apps.orders.models import Order


class Ingredient(models.Model):
    name = models.CharField(max_length=120, unique=True)
    unit = models.CharField(max_length=30)
    reorder_level = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal("0.000"))

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.unit})"


class IngredientBatch(models.Model):
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE, related_name="batches")
    quantity_remaining = models.DecimalField(max_digits=10, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2)
    expiry_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["expiry_date", "id"]

    def __str__(self):
        return f"{self.ingredient.name} batch #{self.id} ({self.quantity_remaining})"


class Recipe(models.Model):
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name="recipes")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT, related_name="recipes")
    quantity_required = models.DecimalField(max_digits=10, decimal_places=3)

    class Meta:
        unique_together = ("menu_item", "ingredient")

    def __str__(self):
        return (
            f"{self.menu_item.name}: {self.quantity_required} "
            f"{self.ingredient.unit} {self.ingredient.name}"
        )


class StockDeduction(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="stock_deductions")
    batch = models.ForeignKey(IngredientBatch, on_delete=models.PROTECT, related_name="deductions")
    quantity = models.DecimalField(max_digits=10, decimal_places=3)


class WastageLog(models.Model):
    class Reason(models.TextChoices):
        EXPIRED = "EXPIRED", "Expired"
        SPILLED = "SPILLED", "Spilled"
        MISTAKE = "MISTAKE", "Mistake"

    batch = models.ForeignKey(
        IngredientBatch, on_delete=models.PROTECT, related_name="wastage_logs"
    )
    quantity = models.DecimalField(max_digits=10, decimal_places=3)
    reason = models.CharField(max_length=20, choices=Reason.choices)
    cost = models.DecimalField(max_digits=10, decimal_places=2)
    logged_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-logged_at", "-id"]
