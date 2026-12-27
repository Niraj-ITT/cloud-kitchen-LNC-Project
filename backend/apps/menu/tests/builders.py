from decimal import Decimal

from apps.menu.models import MenuCategory, MenuItem


def create_category(name: str = MenuCategory.CategoryName.MAINS) -> MenuCategory:
    category, _ = MenuCategory.objects.get_or_create(name=name)
    return category


def create_menu_item(
    name: str = "Paneer Tikka",
    price: Decimal = Decimal("250.00"),
    category: MenuCategory | None = None,
    is_veg: bool = True,
    prep_time_min: int = 15,
    is_available: bool = True,
    is_combo: bool = False,
) -> MenuItem:
    if category is None:
        category = create_category()
    return MenuItem.objects.create(
        category=category,
        name=name,
        price=price,
        is_veg=is_veg,
        prep_time_min=prep_time_min,
        is_available=is_available,
        is_combo=is_combo,
    )
