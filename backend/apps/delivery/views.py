from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCustomer, IsDeliveryPartner, IsManagerOrOwner, IsOwner
from apps.delivery import services
from apps.delivery.serializers import (
    CustomerAddressSerializer,
    DeliveryStatusUpdateSerializer,
    DeliveryZoneSerializer,
)


class DeliveryZoneListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsOwner()]
        return [AllowAny()]

    def get(self, request):
        zones = services.list_zones()
        return Response(DeliveryZoneSerializer(zones, many=True).data)

    def post(self, request):
        serializer = DeliveryZoneSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        zone = services.create_zone(serializer.validated_data)
        return Response(DeliveryZoneSerializer(zone).data, status=status.HTTP_201_CREATED)


class DeliveryZoneDetailView(APIView):
    permission_classes = [IsOwner]

    def get(self, request, zone_id: int):
        return Response(DeliveryZoneSerializer(services.get_zone(zone_id)).data)

    def patch(self, request, zone_id: int):
        serializer = DeliveryZoneSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        zone = services.update_zone(zone_id, serializer.validated_data)
        return Response(DeliveryZoneSerializer(zone).data)

    def delete(self, request, zone_id: int):
        services.delete_zone(zone_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CustomerAddressListCreateView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        addresses = services.list_customer_addresses(request.user)
        return Response(CustomerAddressSerializer(addresses, many=True).data)

    def post(self, request):
        serializer = CustomerAddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        address = services.create_customer_address(request.user, serializer.validated_data)
        return Response(CustomerAddressSerializer(address).data, status=status.HTTP_201_CREATED)


class CustomerAddressDetailView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request, address_id: int):
        address = services.get_customer_address(request.user, address_id)
        return Response(CustomerAddressSerializer(address).data)

    def patch(self, request, address_id: int):
        serializer = CustomerAddressSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        address = services.update_customer_address(
            request.user, address_id, serializer.validated_data
        )
        return Response(CustomerAddressSerializer(address).data)

    def delete(self, request, address_id: int):
        services.delete_customer_address(request.user, address_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AssignDeliveryView(APIView):
    permission_classes = [IsManagerOrOwner]

    def post(self, request, order_id: int):
        delivery = services.assign_delivery(request.user, order_id)
        return Response(
            {
                "id": delivery.id,
                "order_id": delivery.order_id,
                "partner_id": delivery.partner_id,
                "status": delivery.status,
            },
            status=status.HTTP_201_CREATED,
        )


class PartnerDeliveriesView(APIView):
    permission_classes = [IsDeliveryPartner]

    def get(self, request):
        return Response(services.list_partner_deliveries(request.user))


class DeliveryStatusUpdateView(APIView):
    permission_classes = [IsDeliveryPartner]

    def patch(self, request, delivery_id: int):
        serializer = DeliveryStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        delivery = services.update_delivery_status(
            partner_user=request.user,
            delivery_id=delivery_id,
            new_status=serializer.validated_data["status"],
            failure_reason=serializer.validated_data["failure_reason"],
            cash_collected=serializer.validated_data["cash_collected"],
        )
        return Response(
            {"id": delivery.id, "order_id": delivery.order_id, "status": delivery.status}
        )
