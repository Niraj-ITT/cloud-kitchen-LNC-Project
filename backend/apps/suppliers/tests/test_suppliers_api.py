from datetime import date
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.audit.models import AuditLog
from apps.inventory.services import get_ingredient_total_stock
from apps.inventory.tests.builders import create_ingredient
from apps.suppliers.models import PurchaseOrder, Supplier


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
def test_sc_32_receiving_partial_po_increases_stock_and_sets_partially_received():
    manager = create_user(email="po_mgr@example.com", role=User.Role.MANAGER)
    supplier = Supplier.objects.create(name="Fresh Dairy", contact="9000012345")
    paneer = create_ingredient(name="PaneerPO", unit="kg", reorder_level=Decimal("1.000"))
    client = _auth_client(manager)

    create_res = client.post(
        "/api/purchase-orders",
        {
            "supplier": supplier.id,
            "items": [{"ingredient_id": paneer.id, "quantity_ordered": "50.000"}],
        },
        format="json",
    )
    assert create_res.status_code == 201
    po_id = create_res.data["id"]
    po_item_id = create_res.data["items"][0]["id"]

    receive_res = client.patch(
        f"/api/purchase-orders/{po_id}/receive",
        {
            "items": [
                {
                    "item_id": po_item_id,
                    "quantity_received": "40.000",
                    "unit_cost": "220.00",
                    "expiry_date": "2027-01-15",
                }
            ]
        },
        format="json",
    )

    assert receive_res.status_code == 200
    assert receive_res.data["status"] == PurchaseOrder.Status.PARTIALLY_RECEIVED
    assert get_ingredient_total_stock(paneer, today=date(2026, 12, 28)) == Decimal("40.000")
    assert AuditLog.objects.filter(
        action="PO_STATUS_CHANGED", entity=f"purchase_order:{po_id}"
    ).exists()


@pytest.mark.django_db
def test_receiving_full_po_sets_received_status():
    manager = create_user(email="po_full@example.com", role=User.Role.MANAGER)
    supplier = Supplier.objects.create(name="Grain Co", contact="9000012346")
    rice = create_ingredient(name="RicePO", unit="kg", reorder_level=Decimal("2.000"))
    client = _auth_client(manager)

    create_res = client.post(
        "/api/purchase-orders",
        {
            "supplier": supplier.id,
            "items": [{"ingredient_id": rice.id, "quantity_ordered": "20.000"}],
        },
        format="json",
    )
    po_id = create_res.data["id"]
    po_item_id = create_res.data["items"][0]["id"]

    receive_res = client.patch(
        f"/api/purchase-orders/{po_id}/receive",
        {
            "items": [
                {
                    "item_id": po_item_id,
                    "quantity_received": "20.000",
                    "unit_cost": "80.00",
                    "expiry_date": "2027-06-01",
                }
            ]
        },
        format="json",
    )

    assert receive_res.status_code == 200
    assert receive_res.data["status"] == PurchaseOrder.Status.RECEIVED
    assert get_ingredient_total_stock(rice, today=date(2026, 12, 28)) == Decimal("20.000")


@pytest.mark.django_db
def test_customer_cannot_create_purchase_order():
    customer = create_user(email="po_cust@example.com", role=User.Role.CUSTOMER)
    supplier = Supplier.objects.create(name="Milk Co", contact="9000012347")
    milk = create_ingredient(name="MilkPO", unit="litre")

    res = _auth_client(customer).post(
        "/api/purchase-orders",
        {
            "supplier": supplier.id,
            "items": [{"ingredient_id": milk.id, "quantity_ordered": "10.000"}],
        },
        format="json",
    )

    assert res.status_code == 403


@pytest.mark.django_db
def test_receive_po_in_three_parts():
    manager = create_user(email="po_3part@example.com", role=User.Role.MANAGER)
    supplier = Supplier.objects.create(name="Three Part Co", contact="9000012350")
    flour = create_ingredient(name="FlourPO", unit="kg", reorder_level=Decimal("1.000"))
    client = _auth_client(manager)

    create_res = client.post(
        "/api/purchase-orders",
        {
            "supplier": supplier.id,
            "items": [{"ingredient_id": flour.id, "quantity_ordered": "50.000"}],
        },
        format="json",
    )
    po_id = create_res.data["id"]
    item_id = create_res.data["items"][0]["id"]

    r1 = client.patch(
        f"/api/purchase-orders/{po_id}/receive",
        {
            "items": [
                {
                    "item_id": item_id,
                    "quantity_received": "20.000",
                    "unit_cost": "40.00",
                    "expiry_date": "2027-06-01",
                }
            ]
        },
        format="json",
    )
    assert r1.status_code == 200
    assert r1.data["status"] == PurchaseOrder.Status.PARTIALLY_RECEIVED

    r2 = client.patch(
        f"/api/purchase-orders/{po_id}/receive",
        {
            "items": [
                {
                    "item_id": item_id,
                    "quantity_received": "20.000",
                    "unit_cost": "40.00",
                    "expiry_date": "2027-06-02",
                }
            ]
        },
        format="json",
    )
    assert r2.status_code == 200
    assert r2.data["status"] == PurchaseOrder.Status.PARTIALLY_RECEIVED

    r3 = client.patch(
        f"/api/purchase-orders/{po_id}/receive",
        {
            "items": [
                {
                    "item_id": item_id,
                    "quantity_received": "10.000",
                    "unit_cost": "40.00",
                    "expiry_date": "2027-06-03",
                }
            ]
        },
        format="json",
    )
    assert r3.status_code == 200
    assert r3.data["status"] == PurchaseOrder.Status.RECEIVED
    assert get_ingredient_total_stock(flour, today=date(2026, 12, 28)) == Decimal("50.000")


@pytest.mark.django_db
def test_receiving_more_than_ordered_is_rejected():
    manager = create_user(email="po_over@example.com", role=User.Role.MANAGER)
    supplier = Supplier.objects.create(name="Over Co", contact="9000012351")
    sugar = create_ingredient(name="SugarPO", unit="kg", reorder_level=Decimal("1.000"))
    client = _auth_client(manager)

    create_res = client.post(
        "/api/purchase-orders",
        {
            "supplier": supplier.id,
            "items": [{"ingredient_id": sugar.id, "quantity_ordered": "10.000"}],
        },
        format="json",
    )
    po_id = create_res.data["id"]
    item_id = create_res.data["items"][0]["id"]

    res = client.patch(
        f"/api/purchase-orders/{po_id}/receive",
        {
            "items": [
                {
                    "item_id": item_id,
                    "quantity_received": "15.000",
                    "unit_cost": "50.00",
                    "expiry_date": "2027-06-01",
                }
            ]
        },
        format="json",
    )
    assert res.status_code == 400
