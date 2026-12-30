from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.delivery.tests.builders import create_address, create_zone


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
def test_public_can_list_only_active_zones():
    create_zone(name="North", delivery_charge=Decimal("30.00"), is_active=True)
    create_zone(name="Closed", delivery_charge=Decimal("50.00"), is_active=False)

    response = APIClient().get("/api/zones")

    assert response.status_code == 200
    assert [zone["name"] for zone in response.data] == ["North"]


@pytest.mark.django_db
def test_owner_can_create_zone_and_manager_cannot():
    owner = create_user(email="z_owner@example.com", role=User.Role.OWNER)
    manager = create_user(email="z_mgr@example.com", role=User.Role.MANAGER)

    assert (
        _auth_client(manager)
        .post("/api/zones", {"name": "East", "delivery_charge": "45.00"}, format="json")
        .status_code
        == 403
    )
    res = _auth_client(owner).post(
        "/api/zones", {"name": "East", "delivery_charge": "45.00"}, format="json"
    )
    assert res.status_code == 201
    assert res.data["name"] == "East"


@pytest.mark.django_db
def test_customer_cannot_see_or_edit_another_customers_address():
    zone = create_zone(name="West")
    alice = create_user(email="alice@example.com", role=User.Role.CUSTOMER)
    bob = create_user(email="bob@example.com", role=User.Role.CUSTOMER)
    alice_address = create_address(alice, zone, "Alice Home")

    bob_client = _auth_client(bob)
    list_res = bob_client.get("/api/addresses")
    detail_res = bob_client.get(f"/api/addresses/{alice_address.id}")
    patch_res = bob_client.patch(
        f"/api/addresses/{alice_address.id}", {"address_text": "Hacked"}, format="json"
    )

    assert list_res.status_code == 200
    assert list_res.data == []
    assert detail_res.status_code == 403
    assert patch_res.status_code == 403
