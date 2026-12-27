from apps.common.errors import NotFoundError, PermissionDeniedError
from apps.delivery import repositories


def list_zones(include_inactive: bool = False):
    if include_inactive:
        return repositories.list_all_zones()
    return repositories.list_active_zones()


def get_zone(zone_id: int):
    zone = repositories.find_zone(zone_id)
    if zone is None:
        raise NotFoundError(f"Delivery zone {zone_id} not found.")
    return zone


def create_zone(fields: dict):
    return repositories.create_zone(fields)


def update_zone(zone_id: int, changes: dict):
    return repositories.update_zone(get_zone(zone_id), changes)


def delete_zone(zone_id: int):
    repositories.delete_zone(get_zone(zone_id))


def list_customer_addresses(user):
    return repositories.list_customer_addresses(user)


def get_customer_address(user, address_id: int):
    address = repositories.find_address(address_id)
    if address is None:
        raise NotFoundError(f"Address {address_id} not found.")
    if address.user_id != user.id:
        raise PermissionDeniedError("You may only access your own addresses.")
    return address


def create_customer_address(user, fields: dict):
    return repositories.create_address(user, fields)


def update_customer_address(user, address_id: int, changes: dict):
    address = get_customer_address(user, address_id)
    return repositories.update_address(address, changes)


def delete_customer_address(user, address_id: int):
    address = get_customer_address(user, address_id)
    repositories.delete_address(address)
