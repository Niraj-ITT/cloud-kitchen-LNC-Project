from django.conf import settings
from django.db import models


class DeliveryZone(models.Model):
    name = models.CharField(max_length=100, unique=True)
    delivery_charge = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)
    neighbor_zone = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="neighbors",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class CustomerAddress(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="addresses",
    )
    address_text = models.TextField()
    zone = models.ForeignKey(DeliveryZone, on_delete=models.PROTECT, related_name="addresses")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.address_text} ({self.zone.name})"
