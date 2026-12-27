import os
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from apps.delivery.models import CustomerAddress, DeliveryPartner, DeliveryZone
from apps.inventory.models import Ingredient, IngredientBatch, Recipe
from apps.kitchen_settings.services import get_settings
from apps.menu.models import ComboItem, MenuCategory, MenuItem
from apps.orders.models import Coupon
from apps.suppliers.models import Supplier


class Command(BaseCommand):
    help = "Seed idempotent demo data for the Cloud Kitchen application."

    def handle(self, *args, **options):
        password = os.environ.get("DEMO_PASSWORD")
        if not password:
            raise CommandError("DEMO_PASSWORD environment variable is required.")

        get_settings()
        users = self._seed_users(password)
        zones = self._seed_zones(users)
        self._seed_menu_and_inventory()
        self._seed_coupons()
        self._seed_suppliers()
        CustomerAddress.objects.get_or_create(
            user=users["customer"],
            address_text="42 MG Road, Central",
            defaults={"zone": zones[0]},
        )
        self.stdout.write("Demo data seeded successfully.")

    def _seed_users(self, password: str) -> dict[str, User]:
        specs = [
            ("owner", "owner@kitchen.test", "Kitchen Owner", "9000000001", User.Role.OWNER),
            ("manager", "manager@kitchen.test", "Shift Manager", "9000000002", User.Role.MANAGER),
            ("kitchen", "kitchen@kitchen.test", "Head Chef", "9000000003", User.Role.KITCHEN_STAFF),
            (
                "partner",
                "partner@kitchen.test",
                "Rider One",
                "9000000004",
                User.Role.DELIVERY_PARTNER,
            ),
            (
                "customer",
                "customer@kitchen.test",
                "Demo Customer",
                "9000000005",
                User.Role.CUSTOMER,
            ),
        ]
        result = {}
        for key, email, name, phone, role in specs:
            user, created = User.objects.get_or_create(
                email=email,
                defaults={"name": name, "phone": phone, "role": role},
            )
            if created:
                user.set_password(password)
                user.save()
            result[key] = user
        return result

    def _seed_zones(self, users: dict[str, User]) -> tuple[DeliveryZone, DeliveryZone]:
        south, _ = DeliveryZone.objects.get_or_create(
            name="South Zone",
            defaults={"delivery_charge": Decimal("50.00"), "is_active": True},
        )
        central, _ = DeliveryZone.objects.get_or_create(
            name="Central Zone",
            defaults={
                "delivery_charge": Decimal("40.00"),
                "is_active": True,
                "neighbor_zone": south,
            },
        )
        DeliveryPartner.objects.get_or_create(
            user=users["partner"],
            defaults={"zone": central, "availability": DeliveryPartner.Availability.AVAILABLE},
        )
        return central, south

    def _seed_menu_and_inventory(self) -> None:
        categories = {}
        for cat_name in MenuCategory.CategoryName.values:
            categories[cat_name], _ = MenuCategory.objects.get_or_create(name=cat_name)

        paneer, _ = Ingredient.objects.get_or_create(
            name="Paneer", defaults={"unit": "kg", "reorder_level": Decimal("2.000")}
        )
        rice, _ = Ingredient.objects.get_or_create(
            name="Basmati Rice", defaults={"unit": "kg", "reorder_level": Decimal("3.000")}
        )
        dal, _ = Ingredient.objects.get_or_create(
            name="Toor Dal", defaults={"unit": "kg", "reorder_level": Decimal("2.000")}
        )

        today = date.today()
        if not IngredientBatch.objects.filter(ingredient=paneer).exists():
            IngredientBatch.objects.create(
                ingredient=paneer,
                quantity_remaining=Decimal("5.000"),
                unit_cost=Decimal("260.00"),
                expiry_date=today + timedelta(days=1),
            )
            IngredientBatch.objects.create(
                ingredient=paneer,
                quantity_remaining=Decimal("10.000"),
                unit_cost=Decimal("250.00"),
                expiry_date=today + timedelta(days=10),
            )
        if not IngredientBatch.objects.filter(ingredient=rice).exists():
            IngredientBatch.objects.create(
                ingredient=rice,
                quantity_remaining=Decimal("20.000"),
                unit_cost=Decimal("90.00"),
                expiry_date=today + timedelta(days=60),
            )
        if not IngredientBatch.objects.filter(ingredient=dal).exists():
            IngredientBatch.objects.create(
                ingredient=dal,
                quantity_remaining=Decimal("15.000"),
                unit_cost=Decimal("110.00"),
                expiry_date=today + timedelta(days=60),
            )

        items_spec = [
            ("STARTERS", "Paneer Tikka", "220.00", True, 15, False),
            ("STARTERS", "Crispy Corn", "160.00", True, 12, False),
            ("MAINS", "Butter Paneer", "280.00", True, 20, False),
            ("MAINS", "Dal Tadka", "190.00", True, 15, False),
            ("MAINS", "Jeera Rice", "150.00", True, 12, False),
            ("BEVERAGES", "Sweet Lassi", "90.00", True, 5, False),
            ("DESSERTS", "Gulab Jamun", "110.00", True, 8, False),
            ("COMBOS", "Paneer Meal Combo", "390.00", True, 22, True),
        ]
        created_items = {}
        for cat, name, price, is_veg, prep, is_combo in items_spec:
            item, _ = MenuItem.objects.get_or_create(
                name=name,
                defaults={
                    "category": categories[cat],
                    "price": Decimal(price),
                    "is_veg": is_veg,
                    "prep_time_min": prep,
                    "is_available": True,
                    "is_combo": is_combo,
                },
            )
            created_items[name] = item

        Recipe.objects.get_or_create(
            menu_item=created_items["Paneer Tikka"],
            ingredient=paneer,
            defaults={"quantity_required": Decimal("0.200")},
        )
        Recipe.objects.get_or_create(
            menu_item=created_items["Butter Paneer"],
            ingredient=paneer,
            defaults={"quantity_required": Decimal("0.250")},
        )
        Recipe.objects.get_or_create(
            menu_item=created_items["Dal Tadka"],
            ingredient=dal,
            defaults={"quantity_required": Decimal("0.200")},
        )
        Recipe.objects.get_or_create(
            menu_item=created_items["Jeera Rice"],
            ingredient=rice,
            defaults={"quantity_required": Decimal("0.250")},
        )
        ComboItem.objects.get_or_create(
            combo=created_items["Paneer Meal Combo"],
            menu_item=created_items["Butter Paneer"],
            defaults={"quantity": 1},
        )
        ComboItem.objects.get_or_create(
            combo=created_items["Paneer Meal Combo"],
            menu_item=created_items["Jeera Rice"],
            defaults={"quantity": 1},
        )

    def _seed_coupons(self) -> None:
        expiry = date.today() + timedelta(days=90)
        Coupon.objects.get_or_create(
            code="WELCOME20",
            defaults={
                "type": Coupon.Type.PERCENTAGE,
                "value": Decimal("20.00"),
                "min_order": Decimal("200.00"),
                "usage_limit": 500,
                "expiry_date": expiry,
                "is_active": True,
            },
        )
        Coupon.objects.get_or_create(
            code="FIRST50",
            defaults={
                "type": Coupon.Type.FLAT,
                "value": Decimal("50.00"),
                "min_order": Decimal("200.00"),
                "usage_limit": 500,
                "expiry_date": expiry,
                "is_active": True,
            },
        )

    def _seed_suppliers(self) -> None:
        Supplier.objects.get_or_create(name="Fresh Dairy Farms", defaults={"contact": "9800000001"})
        Supplier.objects.get_or_create(
            name="Golden Grains Supply", defaults={"contact": "9800000002"}
        )
