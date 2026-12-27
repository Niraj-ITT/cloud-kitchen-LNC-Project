from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import IsCustomer, IsKitchenStaffOrManager, IsManagerOrOwner
from apps.orders import services
from apps.orders.serializers import (
    CouponSerializer,
    KitchenOrderSerializer,
    OrderPreviewSerializer,
    OrderSerializer,
    OrderStatusUpdateSerializer,
    PlaceOrderSerializer,
)


def _serialize_order_for_role(order, user):
    if user.role == User.Role.KITCHEN_STAFF:
        return KitchenOrderSerializer(order).data
    return OrderSerializer(order).data


class OrderPreviewView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        serializer = OrderPreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        bill = services.preview_order(customer=request.user, **serializer.validated_data)
        return Response(bill)


class OrderListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsCustomer()]
        return [IsAuthenticated()]

    def get(self, request):
        orders = services.list_orders_for_user(request.user)
        return Response(OrderSerializer(orders, many=True).data)

    def post(self, request):
        serializer = PlaceOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = services.place_order(customer=request.user, **serializer.validated_data)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, order_id: int):
        order = services.get_order_for_user(request.user, order_id)
        return Response(_serialize_order_for_role(order, request.user))

    def patch(self, request, order_id: int):
        services.refuse_order_modification(order_id)


class OrderStatusUpdateView(APIView):
    permission_classes = [IsKitchenStaffOrManager]

    def patch(self, request, order_id: int):
        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = services.transition_order_status(
            actor=request.user,
            order_id=order_id,
            to_status=serializer.validated_data["status"],
        )
        return Response(_serialize_order_for_role(order, request.user))


class OrderCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, order_id: int):
        order = services.cancel_order(actor=request.user, order_id=order_id)
        return Response(OrderSerializer(order).data)


class CouponListCreateView(APIView):
    permission_classes = [IsManagerOrOwner]

    def get(self, request):
        return Response(CouponSerializer(services.list_coupons(), many=True).data)

    def post(self, request):
        serializer = CouponSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        coupon = services.create_coupon(request.user, serializer.validated_data)
        return Response(CouponSerializer(coupon).data, status=status.HTTP_201_CREATED)


class CouponDetailView(APIView):
    permission_classes = [IsManagerOrOwner]

    def get(self, request, coupon_id: int):
        return Response(CouponSerializer(services.get_coupon(coupon_id)).data)

    def patch(self, request, coupon_id: int):
        serializer = CouponSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        coupon = services.update_coupon(request.user, coupon_id, serializer.validated_data)
        return Response(CouponSerializer(coupon).data)


class KitchenQueueView(APIView):
    permission_classes = [IsKitchenStaffOrManager]

    def get(self, request):
        return Response(services.get_kitchen_queue())
