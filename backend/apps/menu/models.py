from django.db import models


class MenuCategory(models.Model):
    class CategoryName(models.TextChoices):
        STARTERS = "STARTERS", "Starters"
        MAINS = "MAINS", "Mains"
        BEVERAGES = "BEVERAGES", "Beverages"
        DESSERTS = "DESSERTS", "Desserts"
        COMBOS = "COMBOS", "Combos"

    name = models.CharField(max_length=30, choices=CategoryName.choices, unique=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    category = models.ForeignKey(MenuCategory, on_delete=models.PROTECT, related_name="items")
    name = models.CharField(max_length=120)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_veg = models.BooleanField(default=True)
    prep_time_min = models.PositiveIntegerField(default=15)
    is_available = models.BooleanField(default=True)
    is_combo = models.BooleanField(default=False)

    class Meta:
        ordering = ["category_id", "name"]

    def __str__(self):
        return self.name


class ComboItem(models.Model):
    combo = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name="combo_items")
    menu_item = models.ForeignKey(MenuItem, on_delete=models.PROTECT, related_name="used_in_combos")
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ("combo", "menu_item")

    def __str__(self):
        return f"{self.quantity}x {self.menu_item.name} in {self.combo.name}"
