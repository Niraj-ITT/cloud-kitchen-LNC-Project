from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCustomer, IsManagerOrOwner
from apps.common.errors import PermissionDeniedError
from apps.payments import services
from apps.payments.serializers import (
    PaymentCallbackSerializer,
    PaymentSerializer,
    PayOrderSerializer,
    RefundInputSerializer,
    RefundSerializer,
)


class PayOrderView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, order_id: int):
        serializer = PayOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = services.pay_for_order(
            customer=request.user,
            order_id=order_id,
            mode=serializer.validated_data["mode"],
            gateway_token=serializer.validated_data["gateway_token"],
        )
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)


class PaymentCallbackView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        signature = request.headers.get("X-Payment-Signature", "")
        if not services.verify_callback_signature(request.body, signature):
            raise PermissionDeniedError("Invalid payment callback signature.")
        serializer = PaymentCallbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = services.handle_callback(**serializer.validated_data)
        return Response(PaymentSerializer(payment).data)


class RefundOrderView(APIView):
    permission_classes = [IsManagerOrOwner]

    def post(self, request, order_id: int):
        serializer = RefundInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refund = services.refund_order(
            actor=request.user,
            order_id=order_id,
            amount=serializer.validated_data.get("amount"),
            reason=serializer.validated_data["reason"],
        )
        return Response(RefundSerializer(refund).data, status=status.HTTP_201_CREATED)
