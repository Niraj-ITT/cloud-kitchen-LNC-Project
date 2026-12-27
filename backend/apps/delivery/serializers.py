from rest_framework import serializers

from apps.delivery.models import CustomerAddress, DeliveryZone


class DeliveryZoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryZone
        fields = ["id", "name", "delivery_charge", "is_active", "neighbor_zone"]


class CustomerAddressSerializer(serializers.ModelSerializer):
    zone_name = serializers.CharField(source="zone.name", read_only=True)
    delivery_charge = serializers.DecimalField(
        source="zone.delivery_charge", max_digits=10, decimal_places=2, read_only=True
    )

    class Meta:
        model = CustomerAddress
        fields = ["id", "address_text", "zone", "zone_name", "delivery_charge"]


class DeliveryStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["PICKED_UP", "DELIVERED", "FAILED"])
    failure_reason = serializers.CharField(required=False, allow_blank=True, default="")
    cash_collected = serializers.BooleanField(required=False, default=False)
