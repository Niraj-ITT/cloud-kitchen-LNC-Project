from rest_framework import serializers

from apps.payments.models import Payment, Refund


class PayOrderSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=["UPI", "CARD"])
    gateway_token = serializers.CharField(max_length=120)


class PaymentCallbackSerializer(serializers.Serializer):
    idempotency_key = serializers.CharField(max_length=120)
    success = serializers.BooleanField()
    gateway_ref = serializers.CharField(max_length=120)


class RefundInputSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ["id", "order", "mode", "amount", "status", "gateway_ref", "idempotency_key"]


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = ["id", "payment", "amount", "reason", "status", "created_at"]
