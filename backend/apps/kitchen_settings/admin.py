from django.contrib import admin

from apps.kitchen_settings.models import KitchenSettings


@admin.register(KitchenSettings)
class KitchenSettingsAdmin(admin.ModelAdmin):
    list_display = ("gst_rate", "opening_time", "closing_time", "stacking_rule", "queue_strategy")
