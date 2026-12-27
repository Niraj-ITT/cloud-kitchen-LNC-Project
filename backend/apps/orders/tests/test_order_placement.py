from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.audit.models import AuditLog
from apps.menu.tests.builders import create_menu_item
from apps.orders.domain.rules import KitchenClosedError
from apps.orders.models import Order, OrderStatusHistory
from apps.orders.services import place_order
from apps.orders.tests.builders import (
    CLOSED_CLOCK,
    OPEN_CLOCK,
    make_delivery_address,
    make_sample_item,
)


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
def test_sc_01_upi_order_is_placed_with_pending_payment():
    customer = create_user(email="sc01@example.com", role=User.Role.CUSTOMER)
    item = make_sample_item()
    address = make_delivery_address(customer)

    order = place_order(
        customer=customer,
        order_type="DELIVERY",
        items=[{"menu_item_id": item.id, "quantity": 1}],
        payment_mode="UPI",
        address_id=address.id,
        clock=OPEN_CLOCK,
    )

    assert order.status == Order.Status.PLACED
    assert order.payment_status == Order.PaymentStatus.PENDING


@pytest.mark.django_db
def test_sc_06_cod_order_within_limit_is_confirmed_immediately():
    customer = create_user(email="sc06@example.com", role=User.Role.CUSTOMER)
    item = make_sample_item(price=Decimal("250.00"))
    address = make_delivery_address(customer)

    order = place_order(
        customer=customer,
        order_type="DELIVERY",
        items=[{"menu_item_id": item.id, "quantity": 1}],
        payment_mode="COD",
        address_id=address.id,
        clock=OPEN_CLOCK,
    )

    assert order.status == Order.Status.CONFIRMED
    assert order.payment_status == Order.PaymentStatus.PENDING
    assert order.confirmed_at is not None
    assert OrderStatusHistory.objects.filter(
        order=order, from_status="PLACED", to_status="CONFIRMED"
    ).exists()


@pytest.mark.django_db
def test_sc_07_cod_order_above_limit_is_rejected():
    customer = create_user(email="sc07@example.com", role=User.Role.CUSTOMER)
    item = make_sample_item(price=Decimal("2500.00"))

    with pytest.raises(Exception) as exc_info:
        place_order(
            customer=customer,
            order_type="PICKUP",
            items=[{"menu_item_id": item.id, "quantity": 1}],
            payment_mode="COD",
            clock=OPEN_CLOCK,
        )

    assert exc_info.value.code == "COD_LIMIT_EXCEEDED"
    assert Order.objects.count() == 0


@pytest.mark.django_db
def test_sc_11_order_outside_operating_hours_is_rejected():
    customer = create_user(email="sc11@example.com", role=User.Role.CUSTOMER)
    item = make_sample_item()

    with pytest.raises(KitchenClosedError):
        place_order(
            customer=customer,
            order_type="PICKUP",
            items=[{"menu_item_id": item.id, "quantity": 1}],
            payment_mode="UPI",
            clock=CLOSED_CLOCK,
        )


@pytest.mark.django_db
def test_sc_12_unavailable_item_is_rejected_on_place_order():
    customer = create_user(email="sc12@example.com", role=User.Role.CUSTOMER)
    item = create_menu_item(name="Out Item", is_available=False)

    with pytest.raises(Exception) as exc_info:
        place_order(
            customer=customer,
            order_type="PICKUP",
            items=[{"menu_item_id": item.id, "quantity": 1}],
            payment_mode="UPI",
            clock=OPEN_CLOCK,
        )

    assert exc_info.value.code == "ITEM_UNAVAILABLE"


@pytest.mark.django_db
def test_sc_34_inactive_zone_address_is_rejected():
    customer = create_user(email="sc34@example.com", role=User.Role.CUSTOMER)
    item = make_sample_item()
    address = make_delivery_address(customer, is_active=False)

    with pytest.raises(Exception) as exc_info:
        place_order(
            customer=customer,
            order_type="DELIVERY",
            items=[{"menu_item_id": item.id, "quantity": 1}],
            payment_mode="UPI",
            address_id=address.id,
            clock=OPEN_CLOCK,
        )

    assert exc_info.value.code == "ZONE_INACTIVE"


@pytest.mark.django_db
def test_sc_35_status_change_writes_audit_log_and_history():
    customer = create_user(email="sc35_c@example.com", role=User.Role.CUSTOMER)
    chef = create_user(email="sc35_k@example.com", role=User.Role.KITCHEN_STAFF)
    item = make_sample_item()
    order = place_order(
        customer=customer,
        order_type="PICKUP",
        items=[{"menu_item_id": item.id, "quantity": 1}],
        payment_mode="COD",
        clock=OPEN_CLOCK,
    )

    response = _auth_client(chef).patch(
        f"/api/orders/{order.id}/status", {"status": "PREPARING"}, format="json"
    )

    assert response.status_code == 200
    assert response.data["status"] == "PREPARING"
    assert AuditLog.objects.filter(
        action="ORDER_STATUS_CHANGED", entity=f"order:{order.id}"
    ).exists()
    assert OrderStatusHistory.objects.filter(
        order=order, from_status="CONFIRMED", to_status="PREPARING"
    ).exists()


@pytest.mark.django_db
def test_sc_36_cannot_modify_order_items_after_placing():
    customer = create_user(email="sc36@example.com", role=User.Role.CUSTOMER)
    item = make_sample_item()
    order = place_order(
        customer=customer,
        order_type="PICKUP",
        items=[{"menu_item_id": item.id, "quantity": 1}],
        payment_mode="UPI",
        clock=OPEN_CLOCK,
    )

    response = _auth_client(customer).patch(
        f"/api/orders/{order.id}",
        {"items": [{"menu_item_id": item.id, "quantity": 5}]},
        format="json",
    )

    assert response.status_code == 400
    assert "cancel" in response.data["message"].lower()


@pytest.mark.django_db
def test_sc_37_customer_cannot_view_another_customers_order():
    alice = create_user(email="sc37_a@example.com", role=User.Role.CUSTOMER)
    bob = create_user(email="sc37_b@example.com", role=User.Role.CUSTOMER)
    item = make_sample_item()
    order = place_order(
        customer=alice,
        order_type="PICKUP",
        items=[{"menu_item_id": item.id, "quantity": 1}],
        payment_mode="UPI",
        clock=OPEN_CLOCK,
    )

    response = _auth_client(bob).get(f"/api/orders/{order.id}")

    assert response.status_code == 403


@pytest.mark.django_db
def test_kitchen_staff_cannot_move_ready_order_back_to_preparing_via_api():
    customer = create_user(email="k_back_c@example.com", role=User.Role.CUSTOMER)
    chef = create_user(email="k_back_k@example.com", role=User.Role.KITCHEN_STAFF)
    item = make_sample_item()
    order = place_order(
        customer=customer,
        order_type="PICKUP",
        items=[{"menu_item_id": item.id, "quantity": 1}],
        payment_mode="COD",
        clock=OPEN_CLOCK,
    )
    client = _auth_client(chef)
    assert (
        client.patch(
            f"/api/orders/{order.id}/status", {"status": "PREPARING"}, format="json"
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/orders/{order.id}/status", {"status": "READY"}, format="json"
        ).status_code
        == 200
    )

    response = client.patch(
        f"/api/orders/{order.id}/status", {"status": "PREPARING"}, format="json"
    )

    assert response.status_code == 409
    assert response.data["error"] == "INVALID_STATE_TRANSITION"
