from rest_framework import serializers

from apps.kitchen_settings.models import KitchenSettings


class KitchenSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = KitchenSettings
        exclude = ["id"]
