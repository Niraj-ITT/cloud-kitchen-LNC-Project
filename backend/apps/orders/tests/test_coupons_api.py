from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.audit.models import AuditLog
from apps.common.clock import FixedClock
from apps.kitchen_settings.services import get_settings
from apps.menu.tests.builders import create_menu_item
from apps.orders.domain.discounts import InvalidCouponError
from apps.orders.models import Coupon, CouponUsage, Order
from apps.orders.services import place_order, preview_order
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


def _make_coupon(**overrides):
    defaults = {
        "code": "FIRST50",
        "type": Coupon.Type.FLAT,
        "value": Decimal("50.00"),
        "min_order": Decimal("200.00"),
        "usage_limit": 100,
        "expiry_date": date(2026, 12, 31),
        "is_active": True,
    }
    defaults.update(overrides)
    return Coupon.objects.create(**defaults)


@pytest.mark.django_db
def test_sc_13_first50_coupon_discounts_and_records_usage():
    customer = create_user(email="sc13@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Thali", price=Decimal("400.00"))
    coupon = _make_coupon(code="FIRST50", type=Coupon.Type.FLAT, value=Decimal("50.00"))

    order = place_order(
        customer,
        "PICKUP",
        [{"menu_item_id": dish.id, "quantity": 1}],
        "COD",
        coupon_code="FIRST50",
        clock=OPEN_CLOCK,
    )

    assert order.discount == Decimal("50.00")
    assert order.taxable_amount == Decimal("350.00")
    assert CouponUsage.objects.filter(coupon=coupon, customer=customer, order=order).exists()


@pytest.mark.django_db
def test_sc_14_preview_with_coupon_below_min_returns_200_with_error():
    customer = create_user(email="sc14@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Tea", price=Decimal("100.00"))
    _make_coupon(code="BIG50", min_order=Decimal("300.00"))

    preview = preview_order(
        customer,
        "PICKUP",
        [{"menu_item_id": dish.id, "quantity": 1}],
        coupon_code="BIG50",
        clock=OPEN_CLOCK,
    )

    assert preview["discount"] == "0.00"
    assert preview["coupon_error"] is not None
    assert "minimum" in preview["coupon_error"].lower()


@pytest.mark.django_db
def test_bad_coupon_on_place_order_raises_and_creates_no_order():
    customer = create_user(email="badc@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Snack", price=Decimal("250.00"))

    with pytest.raises(InvalidCouponError):
        place_order(
            customer,
            "PICKUP",
            [{"menu_item_id": dish.id, "quantity": 1}],
            "COD",
            coupon_code="NOPE",
            clock=OPEN_CLOCK,
        )

    assert Order.objects.count() == 0


@pytest.mark.django_db
def test_sc_19_happy_hour_automatic_discount_applies_without_coupon():
    settings = get_settings()
    settings.happy_hour_start = time(14, 0)
    settings.happy_hour_end = time(17, 0)
    settings.happy_hour_percent = Decimal("10.00")
    settings.save()

    customer = create_user(email="sc19@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Pasta", price=Decimal("300.00"))
    happy_clock = FixedClock(datetime(2026, 6, 1, 15, 0, tzinfo=IST))

    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=happy_clock
    )

    assert order.discount == Decimal("30.00")


@pytest.mark.django_db
def test_sc_20_first_order_offer_does_not_apply_after_completed_order():
    settings = get_settings()
    settings.first_order_percent = Decimal("10.00")
    settings.save()

    customer = create_user(email="sc20@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Noodles", price=Decimal("200.00"))

    first = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )
    second = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )

    assert first.discount == Decimal("20.00")
    assert second.discount == Decimal("0.00")


@pytest.mark.django_db
def test_manager_can_create_and_edit_coupon_with_audit():
    manager = create_user(email="cpn_mgr@example.com", role=User.Role.MANAGER)
    client = _auth_client(manager)

    create_res = client.post(
        "/api/coupons",
        {
            "code": "WELCOME20",
            "type": "PERCENTAGE",
            "value": "20.00",
            "min_order": "200.00",
            "usage_limit": 50,
            "expiry_date": "2026-12-31",
            "is_active": True,
        },
        format="json",
    )
    assert create_res.status_code == 201
    coupon_id = create_res.data["id"]

    patch_res = client.patch(f"/api/coupons/{coupon_id}", {"is_active": False}, format="json")
    assert patch_res.status_code == 200
    assert AuditLog.objects.filter(action="COUPON_CREATED", entity=f"coupon:{coupon_id}").exists()
    assert AuditLog.objects.filter(action="COUPON_UPDATED", entity=f"coupon:{coupon_id}").exists()


@pytest.mark.django_db
def test_cancelled_order_retains_coupon_usage():
    from apps.orders.services import cancel_order

    customer = create_user(email="cpn_keep@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Keep Dish", price=Decimal("300.00"))
    coupon = _make_coupon(code="ONCE1", usage_limit=1)
    order = place_order(
        customer,
        "PICKUP",
        [{"menu_item_id": dish.id, "quantity": 1}],
        "COD",
        coupon_code="ONCE1",
        clock=OPEN_CLOCK,
    )
    cancel_order(customer, order.id, clock=OPEN_CLOCK)

    assert CouponUsage.objects.filter(coupon=coupon, order=order).count() == 1
    with pytest.raises(InvalidCouponError, match="usage limit"):
        place_order(
            customer,
            "PICKUP",
            [{"menu_item_id": dish.id, "quantity": 1}],
            "COD",
            coupon_code="ONCE1",
            clock=OPEN_CLOCK,
        )
