from django.contrib import admin

from apps.orders.models import Coupon


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ("code", "type", "value", "min_order", "usage_limit", "expiry_date", "is_active")
    list_filter = ("type", "is_active")
    search_fields = ("code",)
