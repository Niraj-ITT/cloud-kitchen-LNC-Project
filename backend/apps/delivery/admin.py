from django.contrib import admin

from apps.delivery.models import CustomerAddress, DeliveryZone


@admin.register(DeliveryZone)
class DeliveryZoneAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "delivery_charge", "is_active", "neighbor_zone")
    list_filter = ("is_active",)


@admin.register(CustomerAddress)
class CustomerAddressAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "zone", "address_text")
