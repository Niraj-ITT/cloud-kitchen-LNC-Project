from datetime import timedelta
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.common.clock import FixedClock
from apps.kitchen_settings.services import get_settings
from apps.menu.tests.builders import create_menu_item
from apps.notifications.domain.events import BUSY_KITCHEN, ORDER_DELAYED
from apps.notifications.models import Notification
from apps.orders.services import check_kitchen_alerts, place_order
from apps.orders.tests.builders import OPEN_CLOCK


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
def test_sc_25_delayed_order_is_flagged_and_moves_up_queue():
    customer = create_user(email="sc25_c@example.com", role=User.Role.CUSTOMER)
    chef = create_user(email="sc25_k@example.com", role=User.Role.KITCHEN_STAFF)
    quick = create_menu_item(name="Quick", prep_time_min=5)
    slow = create_menu_item(name="Slow", prep_time_min=30)

    o_delayed = place_order(
        customer, "PICKUP", [{"menu_item_id": quick.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )
    o_fresh = place_order(
        customer,
        "PICKUP",
        [{"menu_item_id": slow.id, "quantity": 1}],
        "COD",
        clock=FixedClock(OPEN_CLOCK.now() + timedelta(minutes=8)),
    )

    # At +10 min: o_delayed waited 10 min (> 5 prep_time), o_fresh waited 2 min (< 30)
    later_clock = FixedClock(OPEN_CLOCK.now() + timedelta(minutes=10))
    from apps.orders.services import get_kitchen_queue

    queue = get_kitchen_queue(clock=later_clock)
    assert queue[0]["id"] == o_delayed.id
    assert queue[0]["is_delayed"] is True
    assert queue[1]["id"] == o_fresh.id
    assert queue[1]["is_delayed"] is False
    assert _auth_client(chef).get("/api/kitchen/queue").status_code == 200


@pytest.mark.django_db
def test_sc_27_kitchen_queue_hides_totals_and_customer_contact():
    customer = create_user(
        email="sc27_c@example.com",
        name="Secret Customer",
        phone="9991112223",
        role=User.Role.CUSTOMER,
    )
    chef = create_user(email="sc27_k@example.com", role=User.Role.KITCHEN_STAFF)
    dish = create_menu_item(name="Burger", price=Decimal("250.00"))
    place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )

    response = _auth_client(chef).get("/api/kitchen/queue")

    assert response.status_code == 200
    entry = response.data[0]
    for forbidden in ("total", "subtotal", "tax", "payment_status", "customer_name", "phone"):
        assert forbidden not in entry


@pytest.mark.django_db
def test_kitchen_alerts_are_raised_once_per_order_and_for_busy_kitchen():
    settings = get_settings()
    settings.busy_kitchen_threshold = 1
    settings.save()

    customer = create_user(email="alert_c@example.com", role=User.Role.CUSTOMER)
    quick = create_menu_item(name="Toast", prep_time_min=5)
    place_order(
        customer, "PICKUP", [{"menu_item_id": quick.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )
    place_order(
        customer, "PICKUP", [{"menu_item_id": quick.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )
    later_clock = FixedClock(OPEN_CLOCK.now() + timedelta(minutes=10))

    check_kitchen_alerts(clock=later_clock)
    check_kitchen_alerts(clock=later_clock)

    assert Notification.objects.filter(event_type=ORDER_DELAYED, channel="CONSOLE").count() == 2
    assert Notification.objects.filter(event_type=BUSY_KITCHEN, channel="CONSOLE").count() == 1
