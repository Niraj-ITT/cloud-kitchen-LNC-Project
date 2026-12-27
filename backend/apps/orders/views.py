from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCustomer
from apps.orders import services
from apps.orders.serializers import OrderPreviewSerializer


class OrderPreviewView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        serializer = OrderPreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        bill = services.preview_order(
            customer=request.user,
            order_type=serializer.validated_data["order_type"],
            items=serializer.validated_data["items"],
            address_id=serializer.validated_data["address_id"],
            coupon_code=serializer.validated_data["coupon_code"],
        )
        return Response(bill)
