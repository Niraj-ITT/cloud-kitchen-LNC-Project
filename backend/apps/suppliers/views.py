from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerOrOwner
from apps.suppliers import services
from apps.suppliers.serializers import (
    CreatePurchaseOrderSerializer,
    PurchaseOrderSerializer,
    ReceivePurchaseOrderSerializer,
)


class PurchaseOrderListCreateView(APIView):
    permission_classes = [IsManagerOrOwner]

    def get(self, request):
        orders = services.list_purchase_orders()
        return Response(PurchaseOrderSerializer(orders, many=True).data)

    def post(self, request):
        serializer = CreatePurchaseOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        po = services.create_purchase_order(
            actor=request.user,
            supplier_id=serializer.validated_data["supplier"],
            items=serializer.validated_data["items"],
        )
        return Response(PurchaseOrderSerializer(po).data, status=status.HTTP_201_CREATED)


class PurchaseOrderReceiveView(APIView):
    permission_classes = [IsManagerOrOwner]

    def patch(self, request, po_id: int):
        serializer = ReceivePurchaseOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        po = services.receive_purchase_order(
            actor=request.user,
            po_id=po_id,
            received_items=serializer.validated_data["items"],
        )
        return Response(PurchaseOrderSerializer(po).data)
