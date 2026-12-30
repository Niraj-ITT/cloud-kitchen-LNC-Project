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


class DeliveryPartner(models.Model):
    class Availability(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        OFFLINE = "OFFLINE", "Offline"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="delivery_profile"
    )
    zone = models.ForeignKey(DeliveryZone, on_delete=models.PROTECT, related_name="partners")
    availability = models.CharField(
        max_length=20, choices=Availability.choices, default=Availability.AVAILABLE
    )

    def __str__(self):
        return f"{self.user.name} ({self.zone.name})"


class Delivery(models.Model):
    class Status(models.TextChoices):
        ASSIGNED = "ASSIGNED", "Assigned"
        PICKED_UP = "PICKED_UP", "Picked Up"
        DELIVERED = "DELIVERED", "Delivered"
        FAILED = "FAILED", "Failed"

    order = models.OneToOneField("orders.Order", on_delete=models.CASCADE, related_name="delivery")
    partner = models.ForeignKey(
        DeliveryPartner, on_delete=models.PROTECT, related_name="deliveries"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ASSIGNED)
    failure_reason = models.TextField(blank=True, default="")
    assigned_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-assigned_at", "-id"]
