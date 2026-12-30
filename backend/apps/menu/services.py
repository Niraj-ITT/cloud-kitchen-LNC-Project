from apps.accounts.models import User
from apps.audit.services import record_audit
from apps.common.errors import NotFoundError, PermissionDeniedError, ValidationFailedError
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


def list_combo_items(combo_id: int):
    combo = get_menu_item(combo_id)
    return repositories.list_combo_items(combo)


def set_combo_item(combo_id: int, component_id: int, quantity: int):
    combo = get_menu_item(combo_id)
    component = get_menu_item(component_id)
    if combo.id == component.id:
        raise ValidationFailedError("A combo cannot contain itself.")
    if _creates_combo_cycle(combo.id, component):
        raise ValidationFailedError(
            f"Adding '{component.name}' to '{combo.name}' would create a combo cycle."
        )
    return repositories.set_combo_item(combo, component, quantity)


def _creates_combo_cycle(target_combo_id: int, candidate_item) -> bool:
    stack = [candidate_item]
    visited: set[int] = set()
    while stack:
        current = stack.pop()
        if current.id == target_combo_id:
            return True
        if current.id in visited or not current.is_combo:
            continue
        visited.add(current.id)
        for combo_item in repositories.list_combo_items(current):
            stack.append(combo_item.menu_item)
    return False
