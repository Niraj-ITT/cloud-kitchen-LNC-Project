from rest_framework import serializers

from apps.orders.models import Coupon, Order, OrderItem, OrderStatusHistory


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = [
            "id",
            "code",
            "type",
            "value",
            "min_order",
            "usage_limit",
            "expiry_date",
            "is_active",
            "menu_item",
            "buy_quantity",
            "free_quantity",
        ]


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


class PlaceOrderSerializer(OrderPreviewSerializer):
    payment_mode = serializers.ChoiceField(choices=["COD", "UPI", "CARD"])


class OrderStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.values)


class OrderItemSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="menu_item.name", read_only=True)

    class Meta:
        model = OrderItem
        fields = ["id", "menu_item", "name", "quantity", "unit_price"]


class KitchenOrderItemSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="menu_item.name", read_only=True)

    class Meta:
        model = OrderItem
        fields = ["menu_item", "name", "quantity"]


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ["from_status", "to_status", "changed_by", "changed_at"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    status_history = OrderStatusHistorySerializer(many=True, read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "customer",
            "customer_name",
            "order_type",
            "status",
            "address",
            "coupon_code",
            "subtotal",
            "discount",
            "taxable_amount",
            "tax",
            "delivery_charge",
            "total",
            "payment_mode",
            "payment_status",
            "created_at",
            "confirmed_at",
            "items",
            "status_history",
        ]


class KitchenOrderSerializer(serializers.ModelSerializer):
    items = KitchenOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = ["id", "order_type", "status", "confirmed_at", "items"]
