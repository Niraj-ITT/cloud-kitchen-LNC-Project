from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCustomer, IsOwner
from apps.delivery import services
from apps.delivery.serializers import CustomerAddressSerializer, DeliveryZoneSerializer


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
