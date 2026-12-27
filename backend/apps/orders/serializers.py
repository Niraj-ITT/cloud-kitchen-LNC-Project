from rest_framework import serializers


class OrderItemInputSerializer(serializers.Serializer):
    menu_item_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class OrderPreviewSerializer(serializers.Serializer):
    order_type = serializers.ChoiceField(choices=["DELIVERY", "PICKUP"])
    items = OrderItemInputSerializer(many=True)
    address_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    coupon_code = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=None
    )
