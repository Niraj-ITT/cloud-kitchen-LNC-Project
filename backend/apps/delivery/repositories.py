from apps.delivery.models import CustomerAddress, Delivery, DeliveryPartner, DeliveryZone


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


def list_delivery_partners():
    return list(DeliveryPartner.objects.select_related("user", "zone").all())


def find_partner_for_user(user):
    return DeliveryPartner.objects.filter(user=user).first()


def count_active_deliveries(partner: DeliveryPartner) -> int:
    return Delivery.objects.filter(
        partner=partner,
        status__in=[Delivery.Status.ASSIGNED, Delivery.Status.PICKED_UP],
    ).count()


def create_delivery(order, partner: DeliveryPartner) -> Delivery:
    return Delivery.objects.create(order=order, partner=partner, status=Delivery.Status.ASSIGNED)


def find_delivery(delivery_id: int):
    return (
        Delivery.objects.select_related(
            "order", "order__customer", "order__address", "partner", "partner__user"
        )
        .prefetch_related("order__items", "order__items__menu_item")
        .filter(pk=delivery_id)
        .first()
    )


def find_delivery_for_update(delivery_id: int):
    return (
        Delivery.objects.select_for_update()
        .select_related("order", "partner")
        .filter(pk=delivery_id)
        .first()
    )


def list_deliveries_for_partner(partner: DeliveryPartner):
    return list(
        Delivery.objects.select_related("order", "order__customer", "order__address")
        .prefetch_related("order__items", "order__items__menu_item")
        .filter(partner=partner)
    )
