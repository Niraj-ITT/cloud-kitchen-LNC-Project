from apps.menu.models import MenuCategory, MenuItem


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
