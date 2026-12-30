from datetime import time
from decimal import Decimal

from django.db import models


class KitchenSettings(models.Model):
    class StackingRule(models.TextChoices):
        BEST_ONLY = "BEST_ONLY", "Best Only"
        STACK = "STACK", "Stack"

    class QueueStrategy(models.TextChoices):
        WEIGHTED = "WEIGHTED", "Weighted"
        FIFO = "FIFO", "FIFO"

    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5.00"))
    opening_time = models.TimeField(default=time(9, 0))
    closing_time = models.TimeField(default=time(23, 0))
    min_delivery_order = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("150.00")
    )
    cod_limit = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("2000.00"))
    payment_timeout_minutes = models.PositiveIntegerField(default=15)
    stacking_rule = models.CharField(
        max_length=20, choices=StackingRule.choices, default=StackingRule.BEST_ONLY
    )
    max_active_deliveries = models.PositiveIntegerField(default=3)
    expiry_alert_days = models.PositiveIntegerField(default=2)
    busy_kitchen_threshold = models.PositiveIntegerField(default=10)
    unassigned_delivery_alert_minutes = models.PositiveIntegerField(default=10)
    queue_strategy = models.CharField(
        max_length=20, choices=QueueStrategy.choices, default=QueueStrategy.WEIGHTED
    )
    waiting_weight = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("2.00"))
    delayed_bonus = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("20.00"))
    delivery_bonus = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("5.00"))
    prep_time_weight = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.50"))
    happy_hour_start = models.TimeField(null=True, blank=True)
    happy_hour_end = models.TimeField(null=True, blank=True)
    happy_hour_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0.00")
    )
    first_order_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0.00")
    )

    class Meta:
        verbose_name = "Kitchen Settings"
        verbose_name_plural = "Kitchen Settings"

    def __str__(self):
        return "Kitchen Settings"
