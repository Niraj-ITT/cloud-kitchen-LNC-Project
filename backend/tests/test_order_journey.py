from datetime import date
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.delivery.models import DeliveryPartner
from apps.delivery.tests.builders import create_address, create_zone
from apps.inventory.services import get_ingredient_total_stock
from apps.inventory.tests.builders import create_batch, create_ingredient, create_recipe
from apps.menu.tests.builders import create_menu_item
from apps.orders.models import Order
from apps.orders.services import place_order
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
def test_full_delivery_order_journey():
    customer = create_user(email="e2e_c@example.com", role=User.Role.CUSTOMER)
    manager = create_user(email="e2e_m@example.com", role=User.Role.MANAGER)
    chef = create_user(email="e2e_k@example.com", role=User.Role.KITCHEN_STAFF)
    partner_user = create_user(email="e2e_p@example.com", role=User.Role.DELIVERY_PARTNER)
    zone = create_zone(name="E2E Zone", delivery_charge=Decimal("40.00"))
    DeliveryPartner.objects.create(user=partner_user, zone=zone)
    address = create_address(customer, zone)

    paneer = create_ingredient(name="E2E Paneer", reorder_level=Decimal("1.000"))
    create_batch(paneer, quantity=Decimal("5.000"), expiry_date=date(2027, 1, 10))
    dish = create_menu_item(name="E2E Paneer Tikka", price=Decimal("250.00"))
    create_recipe(dish, paneer, Decimal("0.500"))

    order = place_order(
        customer,
        "DELIVERY",
        [{"menu_item_id": dish.id, "quantity": 2}],
        "UPI",
        address_id=address.id,
        clock=OPEN_CLOCK,
    )
    assert order.status == Order.Status.PLACED

    pay_res = _auth_client(customer).post(
        f"/api/orders/{order.id}/payments",
        {"mode": "UPI", "gateway_token": "ok-token"},
        format="json",
    )
    assert pay_res.status_code == 201
    order.refresh_from_db()
    assert order.status == Order.Status.CONFIRMED
    assert get_ingredient_total_stock(paneer, today=date(2026, 6, 1)) == Decimal("4.000")

    chef_client = _auth_client(chef)
    assert (
        chef_client.patch(
            f"/api/orders/{order.id}/status", {"status": "PREPARING"}, format="json"
        ).status_code
        == 200
    )
    assert (
        chef_client.patch(
            f"/api/orders/{order.id}/status", {"status": "READY"}, format="json"
        ).status_code
        == 200
    )

    assign_res = _auth_client(manager).post(f"/api/orders/{order.id}/assign-delivery")
    assert assign_res.status_code == 201
    delivery_id = assign_res.data["id"]

    partner_client = _auth_client(partner_user)
    assert (
        partner_client.patch(
            f"/api/deliveries/{delivery_id}/status", {"status": "PICKED_UP"}, format="json"
        ).status_code
        == 200
    )
    assert (
        partner_client.patch(
            f"/api/deliveries/{delivery_id}/status", {"status": "DELIVERED"}, format="json"
        ).status_code
        == 200
    )

    order.refresh_from_db()
    assert order.status == Order.Status.DELIVERED
    assert order.payment_status == Order.PaymentStatus.PAID
