from datetime import timedelta
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.common.clock import FixedClock
from apps.delivery.domain.assignment import NoDeliveryPartnerAvailableError
from apps.delivery.models import Delivery, DeliveryPartner
from apps.delivery.services import (
    assign_delivery,
    check_unassigned_delivery_alerts,
    update_delivery_status,
)
from apps.delivery.tests.builders import create_address, create_zone
from apps.menu.tests.builders import create_menu_item
from apps.notifications.domain.events import DELIVERY_FAILED, DELIVERY_UNASSIGNED
from apps.notifications.models import Notification
from apps.orders.models import Order
from apps.orders.services import place_order, transition_order_status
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


def _make_ready_delivery_order(customer, zone, payment_mode="COD"):
    address = create_address(customer, zone)
    dish = create_menu_item(name=f"Dish-{zone.name}-{customer.id}", price=Decimal("250.00"))
    order = place_order(
        customer,
        "DELIVERY",
        [{"menu_item_id": dish.id, "quantity": 1}],
        payment_mode,
        address_id=address.id,
        clock=OPEN_CLOCK,
    )
    manager = User.objects.filter(role=User.Role.MANAGER).first() or create_user(
        email=f"mgr-{order.id}@example.com", role=User.Role.MANAGER
    )
    if payment_mode == "UPI":
        from apps.payments.services import pay_for_order

        pay_for_order(customer, order.id, "UPI", "ok", clock=OPEN_CLOCK)
    transition_order_status(manager, order.id, Order.Status.PREPARING, clock=OPEN_CLOCK)
    return transition_order_status(manager, order.id, Order.Status.READY, clock=OPEN_CLOCK), manager


@pytest.mark.django_db
def test_sc_28_no_free_partner_leaves_order_ready_and_raises_alert():
    zone = create_zone(name="Z28")
    customer = create_user(email="sc28_c@example.com", role=User.Role.CUSTOMER)
    order, manager = _make_ready_delivery_order(customer, zone)

    with pytest.raises(NoDeliveryPartnerAvailableError):
        assign_delivery(manager, order.id)

    order.refresh_from_db()
    assert order.status == Order.Status.READY
    Order.objects.filter(pk=order.id).update(confirmed_at=OPEN_CLOCK.now())
    check_unassigned_delivery_alerts(clock=FixedClock(OPEN_CLOCK.now() + timedelta(minutes=15)))
    assert (
        Notification.objects.filter(event_type=DELIVERY_UNASSIGNED, channel="CONSOLE").count() == 1
    )


@pytest.mark.django_db
def test_sc_30_failed_delivery_moves_order_to_delivery_failed_and_notifies_manager():
    zone = create_zone(name="Z30")
    customer = create_user(email="sc30_c@example.com", role=User.Role.CUSTOMER)
    partner_user = create_user(email="sc30_p@example.com", role=User.Role.DELIVERY_PARTNER)
    DeliveryPartner.objects.create(user=partner_user, zone=zone)
    order, manager = _make_ready_delivery_order(customer, zone)
    delivery = assign_delivery(manager, order.id)

    update_delivery_status(partner_user, delivery.id, Delivery.Status.PICKED_UP)
    update_delivery_status(
        partner_user, delivery.id, Delivery.Status.FAILED, failure_reason="Customer unreachable"
    )

    order.refresh_from_db()
    assert order.status == Order.Status.DELIVERY_FAILED
    assert Notification.objects.filter(event_type=DELIVERY_FAILED, channel="CONSOLE").exists()


@pytest.mark.django_db
def test_sc_31_partner_cannot_see_customer_phone_before_pickup():
    zone = create_zone(name="Z31")
    customer = create_user(
        email="sc31_c@example.com", name="Asha", phone="9998887771", role=User.Role.CUSTOMER
    )
    partner_user = create_user(email="sc31_p@example.com", role=User.Role.DELIVERY_PARTNER)
    DeliveryPartner.objects.create(user=partner_user, zone=zone)
    order, manager = _make_ready_delivery_order(customer, zone)
    delivery = assign_delivery(manager, order.id)
    client = _auth_client(partner_user)

    before_pickup = client.get("/api/deliveries/mine")
    assert before_pickup.data[0]["customer_phone"] is None

    client.patch(f"/api/deliveries/{delivery.id}/status", {"status": "PICKED_UP"}, format="json")
    after_pickup = client.get("/api/deliveries/mine")
    assert after_pickup.data[0]["customer_phone"] == "9998887771"


@pytest.mark.django_db
def test_cod_delivery_marks_payment_paid_only_with_cash_collected():
    zone = create_zone(name="ZCOD")
    customer = create_user(email="cod_c@example.com", role=User.Role.CUSTOMER)
    partner_user = create_user(email="cod_p@example.com", role=User.Role.DELIVERY_PARTNER)
    DeliveryPartner.objects.create(user=partner_user, zone=zone)
    order, manager = _make_ready_delivery_order(customer, zone, payment_mode="COD")
    delivery = assign_delivery(manager, order.id)
    client = _auth_client(partner_user)
    client.patch(f"/api/deliveries/{delivery.id}/status", {"status": "PICKED_UP"}, format="json")

    without_cash = client.patch(
        f"/api/deliveries/{delivery.id}/status", {"status": "DELIVERED"}, format="json"
    )
    assert without_cash.status_code == 400

    with_cash = client.patch(
        f"/api/deliveries/{delivery.id}/status",
        {"status": "DELIVERED", "cash_collected": True},
        format="json",
    )
    assert with_cash.status_code == 200
    order.refresh_from_db()
    assert order.status == Order.Status.DELIVERED
    assert order.payment_status == Order.PaymentStatus.PAID


@pytest.mark.django_db
def test_partner_cannot_update_another_partners_delivery():
    zone = create_zone(name="ZOWN")
    customer = create_user(email="own_c@example.com", role=User.Role.CUSTOMER)
    p1 = create_user(email="own_p1@example.com", role=User.Role.DELIVERY_PARTNER)
    p2 = create_user(email="own_p2@example.com", role=User.Role.DELIVERY_PARTNER)
    DeliveryPartner.objects.create(user=p1, zone=zone)
    DeliveryPartner.objects.create(user=p2, zone=zone)
    order, manager = _make_ready_delivery_order(customer, zone)
    delivery = assign_delivery(manager, order.id)

    res = _auth_client(p2).patch(
        f"/api/deliveries/{delivery.id}/status", {"status": "PICKED_UP"}, format="json"
    )
    assert res.status_code == 403
