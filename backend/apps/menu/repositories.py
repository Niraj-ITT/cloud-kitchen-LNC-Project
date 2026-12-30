from apps.menu.models import ComboItem, MenuCategory, MenuItem


def list_categories():
    return MenuCategory.objects.all()


def list_menu_items():
    return MenuItem.objects.select_related("category").all()


def find_menu_item(item_id: int):
    return MenuItem.objects.select_related("category").filter(pk=item_id).first()


def create_menu_item(fields: dict) -> MenuItem:
    return MenuItem.objects.create(**fields)


def update_menu_item(item: MenuItem, changes: dict) -> MenuItem:
    for field, value in changes.items():
        setattr(item, field, value)
    item.save()
    return item


def list_combo_items(combo: MenuItem):
    return list(ComboItem.objects.select_related("menu_item").filter(combo=combo))


def set_combo_item(combo: MenuItem, component: MenuItem, quantity: int) -> ComboItem:
    entry, _ = ComboItem.objects.update_or_create(
        combo=combo, menu_item=component, defaults={"quantity": quantity}
    )
    return entry
