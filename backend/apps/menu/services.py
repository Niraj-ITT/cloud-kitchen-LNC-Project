from apps.accounts.models import User
from apps.audit.services import record_audit
from apps.common.errors import NotFoundError, PermissionDeniedError
from apps.menu import repositories


def list_categories():
    return repositories.list_categories()


def list_menu_items():
    return repositories.list_menu_items()


def get_menu_item(item_id: int):
    item = repositories.find_menu_item(item_id)
    if item is None:
        raise NotFoundError(f"Menu item {item_id} not found.")
    return item


def create_menu_item(fields: dict):
    return repositories.create_menu_item(fields)


def update_menu_item(actor, item_id: int, changes: dict):
    item = get_menu_item(item_id)
    if actor.role == User.Role.MANAGER:
        if set(changes.keys()) != {"is_available"}:
            raise PermissionDeniedError("Managers may only toggle menu item availability.")
    elif actor.role != User.Role.OWNER:
        raise PermissionDeniedError("Only owners or managers may edit menu items.")

    old_price = item.price
    updated = repositories.update_menu_item(item, changes)
    if "price" in changes and changes["price"] != old_price:
        record_audit(
            user=actor,
            action="MENU_PRICE_CHANGED",
            entity=f"menu_item:{updated.id}",
            old_value={"price": str(old_price)},
            new_value={"price": str(updated.price)},
        )
    return updated
