from decimal import Decimal

from apps.delivery.models import CustomerAddress, DeliveryZone


def create_zone(
    name: str = "Central",
    delivery_charge: Decimal = Decimal("40.00"),
    is_active: bool = True,
    neighbor_zone: DeliveryZone | None = None,
) -> DeliveryZone:
    return DeliveryZone.objects.create(
        name=name,
        delivery_charge=delivery_charge,
        is_active=is_active,
        neighbor_zone=neighbor_zone,
    )


def create_address(user, zone: DeliveryZone, address_text: str = "12 MG Road") -> CustomerAddress:
    return CustomerAddress.objects.create(user=user, zone=zone, address_text=address_text)
