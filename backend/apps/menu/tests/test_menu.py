from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.audit.models import AuditLog
from apps.menu.models import MenuCategory
from apps.menu.tests.builders import create_category, create_menu_item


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
def test_menu_is_readable_without_authentication():
    create_menu_item(name="Masala Dosa", price=Decimal("120.00"))
    client = APIClient()

    response = client.get("/api/menu-items")

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["name"] == "Masala Dosa"
    assert response.data[0]["price"] == "120.00"


@pytest.mark.django_db
def test_sc_33_manager_cannot_change_menu_price_but_owner_can():
    item = create_menu_item(name="Butter Paneer", price=Decimal("280.00"))
    manager = create_user(email="m_mgr@example.com", role=User.Role.MANAGER)
    owner = create_user(email="m_owner@example.com", role=User.Role.OWNER)

    manager_response = _auth_client(manager).patch(
        f"/api/menu-items/{item.id}", {"price": "300.00"}, format="json"
    )
    assert manager_response.status_code == 403

    owner_response = _auth_client(owner).patch(
        f"/api/menu-items/{item.id}", {"price": "300.00"}, format="json"
    )
    assert owner_response.status_code == 200
    assert owner_response.data["price"] == "300.00"
    assert AuditLog.objects.filter(
        action="MENU_PRICE_CHANGED", entity=f"menu_item:{item.id}"
    ).exists()


@pytest.mark.django_db
def test_manager_can_toggle_menu_item_availability():
    item = create_menu_item(name="Chole", is_available=True)
    manager = create_user(email="m_avail@example.com", role=User.Role.MANAGER)

    response = _auth_client(manager).patch(
        f"/api/menu-items/{item.id}", {"is_available": False}, format="json"
    )

    assert response.status_code == 200
    assert response.data["is_available"] is False


@pytest.mark.django_db
def test_customer_cannot_create_or_edit_menu_items():
    cat = create_category(MenuCategory.CategoryName.STARTERS)
    item = create_menu_item(name="Soup", category=cat)
    customer = create_user(email="m_cust@example.com", role=User.Role.CUSTOMER)
    client = _auth_client(customer)

    create_res = client.post(
        "/api/menu-items",
        {"category": cat.id, "name": "New", "price": "100.00", "prep_time_min": 10},
        format="json",
    )
    patch_res = client.patch(f"/api/menu-items/{item.id}", {"is_available": False}, format="json")

    assert create_res.status_code == 403
    assert patch_res.status_code == 403


@pytest.mark.django_db
def test_combo_cannot_contain_itself_or_form_cycle():
    owner = create_user(email="combo_owner@example.com", role=User.Role.OWNER)
    client = _auth_client(owner)
    combo_a = create_menu_item(name="Combo A", is_combo=True)
    combo_b = create_menu_item(name="Combo B", is_combo=True)

    self_res = client.post(
        f"/api/menu-items/{combo_a.id}/combo-items",
        {"menu_item": combo_a.id, "quantity": 1},
        format="json",
    )
    assert self_res.status_code == 400

    ok_res = client.post(
        f"/api/menu-items/{combo_a.id}/combo-items",
        {"menu_item": combo_b.id, "quantity": 1},
        format="json",
    )
    assert ok_res.status_code == 201

    cycle_res = client.post(
        f"/api/menu-items/{combo_b.id}/combo-items",
        {"menu_item": combo_a.id, "quantity": 1},
        format="json",
    )
    assert cycle_res.status_code == 400


@pytest.mark.django_db
def test_combo_rejects_non_numeric_quantity():
    owner = create_user(email="combo_qty@example.com", role=User.Role.OWNER)
    combo = create_menu_item(name="Combo Q", is_combo=True)
    dish = create_menu_item(name="Side Dish")

    res = _auth_client(owner).post(
        f"/api/menu-items/{combo.id}/combo-items",
        {"menu_item": dish.id, "quantity": "abc"},
        format="json",
    )
    assert res.status_code == 400
    assert res.data["error"] == "VALIDATION_ERROR"
