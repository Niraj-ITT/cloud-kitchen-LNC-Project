from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from apps.accounts.models import User
from apps.common.clock import FixedClock
from apps.delivery.tests.builders import create_address, create_zone
from apps.kitchen_settings.services import get_settings
from apps.menu.tests.builders import create_menu_item

IST = ZoneInfo("Asia/Kolkata")
OPEN_CLOCK = FixedClock(datetime(2026, 6, 1, 13, 0, tzinfo=IST))
CLOSED_CLOCK = FixedClock(datetime(2026, 6, 1, 2, 0, tzinfo=IST))


def make_open_settings():
    return get_settings()


def make_sample_item(name: str = "Paneer Masala", price: Decimal = Decimal("250.00")):
    return create_menu_item(name=name, price=price, is_available=True)


def make_delivery_address(
    customer: User, charge: Decimal = Decimal("40.00"), is_active: bool = True
):
    zone = create_zone(
        name=f"Zone-{customer.id}-{is_active}", delivery_charge=charge, is_active=is_active
    )
    return create_address(customer, zone, "42 Park Street")
