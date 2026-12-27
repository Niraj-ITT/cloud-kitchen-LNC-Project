from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.common.clock import FixedClock
from apps.menu.models import MenuCategory
from apps.menu.tests.builders import create_category, create_menu_item
from apps.orders.models import Order
from apps.orders.services import cancel_order, place_order
from apps.orders.tests.builders import OPEN_CLOCK

IST = ZoneInfo("Asia/Kolkata")


def _auth_client(user):
    client = APIClient()
    res = client.post(
        "/api/auth/login",
        {"email": user.email, "password": DEFAULT_TEST_PASSWORD},
        format="json",
    )
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['token']}")
    return client


@pytest.mark.django_db
def test_sales_report_calculates_totals_and_excludes_cancelled():
    owner = create_user(email="rep_owner@example.com", role=User.Role.OWNER)
    customer = create_user(email="rep_cust@example.com", role=User.Role.CUSTOMER)
    mains = create_category(MenuCategory.CategoryName.MAINS)
    drinks = create_category(MenuCategory.CategoryName.BEVERAGES)
    curry = create_menu_item(name="Curry", price=Decimal("200.00"), category=mains)
    lassi = create_menu_item(name="Lassi", price=Decimal("100.00"), category=drinks)

    o1 = place_order(
        customer,
        "PICKUP",
        [{"menu_item_id": curry.id, "quantity": 2}],
        "COD",
        clock=OPEN_CLOCK,
    )
    o2 = place_order(
        customer,
        "PICKUP",
        [{"menu_item_id": lassi.id, "quantity": 1}],
        "COD",
        clock=OPEN_CLOCK,
    )
    o_cancel = place_order(
        customer,
        "PICKUP",
        [{"menu_item_id": curry.id, "quantity": 1}],
        "COD",
        clock=OPEN_CLOCK,
    )
    cancel_order(customer, o_cancel.id, clock=OPEN_CLOCK)

    res = _auth_client(owner).get("/api/reports/sales")

    assert res.status_code == 200
    expected_total = o1.total + o2.total
    assert res.data["total_orders"] == 2
    assert Decimal(res.data["total_revenue"]) == expected_total
    assert res.data["by_payment_mode"]["COD"] == str(expected_total)
    assert res.data["by_category"]["MAINS"] == "400.00"
    assert res.data["by_category"]["BEVERAGES"] == "100.00"
    assert res.data["top_items"][0]["name"] == "Curry"
    assert res.data["least_items"][0]["name"] == "Lassi"


@pytest.mark.django_db
def test_sc_40_peak_hours_counts_per_hour_busiest_first():
    manager = create_user(email="rep_mgr@example.com", role=User.Role.MANAGER)
    customer = create_user(email="rep_c2@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Roll", price=Decimal("150.00"))

    c_13 = FixedClock(datetime(2026, 6, 1, 13, 15, tzinfo=IST))
    c_19 = FixedClock(datetime(2026, 6, 1, 19, 10, tzinfo=IST))

    o1 = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=c_13
    )
    o2 = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=c_19
    )
    o3 = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=c_19
    )
    Order.objects.filter(pk=o1.id).update(created_at=c_13.now())
    Order.objects.filter(pk__in=[o2.id, o3.id]).update(created_at=c_19.now())

    res = _auth_client(manager).get("/api/reports/peak-hours")

    assert res.status_code == 200
    assert res.data[0] == {"hour": 19, "order_count": 2}
    assert res.data[1] == {"hour": 13, "order_count": 1}


@pytest.mark.django_db
def test_reports_restricted_to_owner_and_manager():
    customer = create_user(email="rep_forb_c@example.com", role=User.Role.CUSTOMER)
    chef = create_user(email="rep_forb_k@example.com", role=User.Role.KITCHEN_STAFF)

    assert _auth_client(customer).get("/api/reports/sales").status_code == 403
    assert _auth_client(chef).get("/api/reports/peak-hours").status_code == 403


@pytest.mark.django_db
def test_seed_demo_data_requires_demo_password(monkeypatch):
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)

    with pytest.raises(CommandError, match="DEMO_PASSWORD"):
        call_command("seed_demo_data")


@pytest.mark.django_db
def test_seed_demo_data_is_idempotent(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", DEFAULT_TEST_PASSWORD)

    call_command("seed_demo_data")
    user_count = User.objects.count()
    call_command("seed_demo_data")

    assert User.objects.count() == user_count
    assert User.objects.filter(email="owner@kitchen.test", role=User.Role.OWNER).exists()
    assert User.objects.filter(email="customer@kitchen.test", role=User.Role.CUSTOMER).exists()
