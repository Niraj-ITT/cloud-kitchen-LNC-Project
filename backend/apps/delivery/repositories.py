from apps.delivery.models import CustomerAddress, DeliveryZone


def list_active_zones():
    return DeliveryZone.objects.filter(is_active=True)


def list_all_zones():
    return DeliveryZone.objects.all()


def find_zone(zone_id: int):
    return DeliveryZone.objects.filter(pk=zone_id).first()


def create_zone(fields: dict) -> DeliveryZone:
    return DeliveryZone.objects.create(**fields)


def update_zone(zone: DeliveryZone, changes: dict) -> DeliveryZone:
    for field, value in changes.items():
        setattr(zone, field, value)
    zone.save()
    return zone


def delete_zone(zone: DeliveryZone) -> None:
    zone.delete()


def list_customer_addresses(user):
    return CustomerAddress.objects.select_related("zone").filter(user=user)


def find_address(address_id: int):
    return CustomerAddress.objects.select_related("zone").filter(pk=address_id).first()


def create_address(user, fields: dict) -> CustomerAddress:
    return CustomerAddress.objects.create(user=user, **fields)


def update_address(address: CustomerAddress, changes: dict) -> CustomerAddress:
    for field, value in changes.items():
        setattr(address, field, value)
    address.save()
    return address


def delete_address(address: CustomerAddress) -> None:
    address.delete()
