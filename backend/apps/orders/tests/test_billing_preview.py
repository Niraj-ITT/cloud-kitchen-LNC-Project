from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.delivery.tests.builders import create_address, create_zone
from apps.menu.tests.builders import create_menu_item
from apps.orders.domain.billing import NoDiscount, calculate_bill


def _auth_client(user):
    client = APIClient()
    res = client.post(
        "/api/auth/login",
        {"email": user.email, "password": DEFAULT_TEST_PASSWORD},
        format="json",
    )
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['token']}")
    return client


def test_sc_18_tax_is_charged_on_value_after_discount():
    bill = calculate_bill(
        subtotal=Decimal("500.00"),
        discount=Decimal("100.00"),
        gst_rate=Decimal("5.00"),
        delivery_charge=Decimal("0.00"),
    )

    assert bill.taxable_amount == Decimal("400.00")
    assert bill.tax == Decimal("20.00")
    assert bill.total == Decimal("420.00")


def test_sc_39_delivery_charge_is_added_after_tax():
    bill = calculate_bill(
        subtotal=Decimal("500.00"),
        discount=Decimal("100.00"),
        gst_rate=Decimal("5.00"),
        delivery_charge=Decimal("40.00"),
    )

    assert bill.tax == Decimal("20.00")
    assert bill.delivery_charge == Decimal("40.00")
    assert bill.total == Decimal("460.00")


def test_calculate_bill_rounds_tax_half_up():
    bill = calculate_bill(
        subtotal=Decimal("100.10"),
        discount=Decimal("0.00"),
        gst_rate=Decimal("5.00"),
        delivery_charge=Decimal("0.00"),
    )

    # 100.10 * 0.05 = 5.005 -> 5.01
    assert bill.tax == Decimal("5.01")
    assert bill.total == Decimal("105.11")


def test_calculate_bill_caps_discount_at_subtotal():
    bill = calculate_bill(
        subtotal=Decimal("200.00"),
        discount=Decimal("350.00"),
        gst_rate=Decimal("5.00"),
        delivery_charge=Decimal("30.00"),
    )

    assert bill.discount == Decimal("200.00")
    assert bill.taxable_amount == Decimal("0.00")
    assert bill.tax == Decimal("0.00")
    assert bill.total == Decimal("30.00")


def test_no_discount_returns_zero():
    assert NoDiscount().amount(Decimal("500.00")) == Decimal("0.00")


@pytest.mark.django_db
def test_preview_pickup_has_zero_delivery_charge():
    customer = create_user(email="prev_c@example.com", role=User.Role.CUSTOMER)
    item = create_menu_item(name="Biryani", price=Decimal("250.00"))

    response = _auth_client(customer).post(
        "/api/orders/preview",
        {"order_type": "PICKUP", "items": [{"menu_item_id": item.id, "quantity": 2}]},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["subtotal"] == "500.00"
    assert response.data["discount"] == "0.00"
    assert response.data["taxable_amount"] == "500.00"
    assert response.data["tax"] == "25.00"
    assert response.data["delivery_charge"] == "0.00"
    assert response.data["total"] == "525.00"


@pytest.mark.django_db
def test_preview_delivery_includes_zone_charge_after_tax():
    customer = create_user(email="prev_d@example.com", role=User.Role.CUSTOMER)
    zone = create_zone(name="Zone A", delivery_charge=Decimal("40.00"))
    address = create_address(customer, zone)
    item = create_menu_item(name="Paneer Bowl", price=Decimal("200.00"))

    response = _auth_client(customer).post(
        "/api/orders/preview",
        {
            "order_type": "DELIVERY",
            "address_id": address.id,
            "items": [{"menu_item_id": item.id, "quantity": 1}],
        },
        format="json",
    )

    assert response.status_code == 200
    assert response.data["tax"] == "10.00"
    assert response.data["delivery_charge"] == "40.00"
    assert response.data["total"] == "250.00"


@pytest.mark.django_db
def test_preview_rejects_empty_items():
    customer = create_user(email="prev_e@example.com", role=User.Role.CUSTOMER)

    response = _auth_client(customer).post(
        "/api/orders/preview",
        {"order_type": "PICKUP", "items": []},
        format="json",
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_preview_rejects_unknown_menu_item():
    customer = create_user(email="prev_u@example.com", role=User.Role.CUSTOMER)

    response = _auth_client(customer).post(
        "/api/orders/preview",
        {"order_type": "PICKUP", "items": [{"menu_item_id": 99999, "quantity": 1}]},
        format="json",
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_preview_rejects_unavailable_menu_item():
    customer = create_user(email="prev_na@example.com", role=User.Role.CUSTOMER)
    item = create_menu_item(name="Sold Out Curry", is_available=False)

    response = _auth_client(customer).post(
        "/api/orders/preview",
        {"order_type": "PICKUP", "items": [{"menu_item_id": item.id, "quantity": 1}]},
        format="json",
    )

    assert response.status_code == 400
    assert response.data["error"] == "ITEM_UNAVAILABLE"
