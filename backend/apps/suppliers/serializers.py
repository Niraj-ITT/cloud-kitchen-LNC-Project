from rest_framework import serializers

from apps.suppliers.models import PurchaseOrder, PurchaseOrderItem, Supplier


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ["id", "name", "contact"]


class PurchaseOrderItemInputSerializer(serializers.Serializer):
    ingredient_id = serializers.IntegerField()
    quantity_ordered = serializers.DecimalField(max_digits=10, decimal_places=3)


class CreatePurchaseOrderSerializer(serializers.Serializer):
    supplier = serializers.IntegerField()
    items = PurchaseOrderItemInputSerializer(many=True)


class ReceiveItemSerializer(serializers.Serializer):
    item_id = serializers.IntegerField()
    quantity_received = serializers.DecimalField(max_digits=10, decimal_places=3)
    unit_cost = serializers.DecimalField(max_digits=10, decimal_places=2)
    expiry_date = serializers.DateField()


class ReceivePurchaseOrderSerializer(serializers.Serializer):
    items = ReceiveItemSerializer(many=True)


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)

    class Meta:
        model = PurchaseOrderItem
        fields = [
            "id",
            "ingredient",
            "ingredient_name",
            "quantity_ordered",
            "quantity_received",
            "unit_cost",
        ]


class PurchaseOrderSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    items = PurchaseOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = ["id", "supplier", "supplier_name", "status", "created_at", "received_at", "items"]
