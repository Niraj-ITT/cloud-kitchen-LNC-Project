from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.accounts.permissions import (
    IsCustomer,
    IsDeliveryPartner,
    IsKitchenStaffOrManager,
    IsManagerOrOwner,
    IsOwner,
)
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user

User = get_user_model()


def _make_request(user=None, authenticated=True):
    if user is None:
        return SimpleNamespace(user=SimpleNamespace(is_authenticated=False, role=None))
    return SimpleNamespace(user=SimpleNamespace(is_authenticated=authenticated, role=user.role))


@pytest.mark.django_db
def test_register_creates_customer_with_hashed_password():
    client = APIClient()

    response = client.post(
        "/api/auth/register",
        {
            "email": "new@example.com",
            "password": DEFAULT_TEST_PASSWORD,
            "name": "Asha Rao",
            "phone": "9998887776",
        },
        format="json",
    )

    assert response.status_code == 201
    user = User.objects.get(email="new@example.com")
    assert user.role == User.Role.CUSTOMER
    assert user.password != DEFAULT_TEST_PASSWORD
    assert user.check_password(DEFAULT_TEST_PASSWORD)


@pytest.mark.django_db
def test_register_rejects_duplicate_email():
    create_user(email="dup@example.com")
    client = APIClient()

    response = client.post(
        "/api/auth/register",
        {
            "email": "dup@example.com",
            "password": DEFAULT_TEST_PASSWORD,
            "name": "Duplicate",
            "phone": "9998887776",
        },
        format="json",
    )

    assert response.status_code == 400
    assert response.data["error"] == "VALIDATION_ERROR"


@pytest.mark.django_db
def test_register_rejects_weak_password():
    client = APIClient()

    response = client.post(
        "/api/auth/register",
        {
            "email": "weak@example.com",
            "password": "123",
            "name": "Weak Pass",
            "phone": "9998887776",
        },
        format="json",
    )

    assert response.status_code == 400
    assert response.data["error"] == "VALIDATION_ERROR"


@pytest.mark.django_db
def test_login_returns_token_role_and_name():
    create_user(email="login@example.com", name="Rohan", role=User.Role.CUSTOMER)
    client = APIClient()

    response = client.post(
        "/api/auth/login",
        {"email": "login@example.com", "password": DEFAULT_TEST_PASSWORD},
        format="json",
    )

    assert response.status_code == 200
    assert "token" in response.data
    assert response.data["role"] == User.Role.CUSTOMER
    assert response.data["name"] == "Rohan"


@pytest.mark.django_db
def test_login_rejects_wrong_password():
    create_user(email="wrong@example.com")
    client = APIClient()

    response = client.post(
        "/api/auth/login",
        {"email": "wrong@example.com", "password": "WrongPassword!99"},
        format="json",
    )

    assert response.status_code == 401
    assert response.data["error"] == "INVALID_CREDENTIALS"


@pytest.mark.django_db
def test_me_returns_authenticated_user():
    user = create_user(email="me@example.com", name="Me User")
    client = APIClient()
    login_response = client.post(
        "/api/auth/login",
        {"email": "me@example.com", "password": DEFAULT_TEST_PASSWORD},
        format="json",
    )
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_response.data['token']}")

    response = client.get("/api/me")

    assert response.status_code == 200
    assert response.data["id"] == user.id
    assert response.data["email"] == "me@example.com"
    assert response.data["name"] == "Me User"
    assert response.data["role"] == User.Role.CUSTOMER


@pytest.mark.django_db
def test_me_requires_authentication():
    client = APIClient()

    response = client.get("/api/me")

    assert response.status_code == 401


@pytest.mark.django_db
def test_owner_can_create_staff_user():
    create_user(email="owner@example.com", role=User.Role.OWNER)
    client = APIClient()
    login_response = client.post(
        "/api/auth/login",
        {"email": "owner@example.com", "password": DEFAULT_TEST_PASSWORD},
        format="json",
    )
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_response.data['token']}")

    response = client.post(
        "/api/staff",
        {
            "email": "chef@example.com",
            "password": DEFAULT_TEST_PASSWORD,
            "name": "Chef Vikram",
            "phone": "9000011111",
            "role": User.Role.KITCHEN_STAFF,
        },
        format="json",
    )

    assert response.status_code == 201
    assert response.data["role"] == User.Role.KITCHEN_STAFF
    assert User.objects.filter(email="chef@example.com").exists()


@pytest.mark.django_db
def test_customer_cannot_create_staff_user():
    create_user(email="cust@example.com", role=User.Role.CUSTOMER)
    client = APIClient()
    login_response = client.post(
        "/api/auth/login",
        {"email": "cust@example.com", "password": DEFAULT_TEST_PASSWORD},
        format="json",
    )
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_response.data['token']}")

    response = client.post(
        "/api/staff",
        {
            "email": "manager@example.com",
            "password": DEFAULT_TEST_PASSWORD,
            "name": "Manager",
            "phone": "9000022222",
            "role": User.Role.MANAGER,
        },
        format="json",
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_manager_cannot_create_staff_user():
    create_user(email="mgr@example.com", role=User.Role.MANAGER)
    client = APIClient()
    login_response = client.post(
        "/api/auth/login",
        {"email": "mgr@example.com", "password": DEFAULT_TEST_PASSWORD},
        format="json",
    )
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_response.data['token']}")

    response = client.post(
        "/api/staff",
        {
            "email": "rider@example.com",
            "password": DEFAULT_TEST_PASSWORD,
            "name": "Rider",
            "phone": "9000033333",
            "role": User.Role.DELIVERY_PARTNER,
        },
        format="json",
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_permission_classes_allow_and_deny_expected_roles():
    owner = create_user(email="p_owner@example.com", role=User.Role.OWNER)
    manager = create_user(email="p_mgr@example.com", role=User.Role.MANAGER)
    kitchen = create_user(email="p_kit@example.com", role=User.Role.KITCHEN_STAFF)
    partner = create_user(email="p_del@example.com", role=User.Role.DELIVERY_PARTNER)
    customer = create_user(email="p_cus@example.com", role=User.Role.CUSTOMER)

    assert IsOwner().has_permission(_make_request(owner), None)
    assert not IsOwner().has_permission(_make_request(manager), None)

    assert IsManagerOrOwner().has_permission(_make_request(owner), None)
    assert IsManagerOrOwner().has_permission(_make_request(manager), None)
    assert not IsManagerOrOwner().has_permission(_make_request(kitchen), None)

    assert IsKitchenStaffOrManager().has_permission(_make_request(owner), None)
    assert IsKitchenStaffOrManager().has_permission(_make_request(manager), None)
    assert IsKitchenStaffOrManager().has_permission(_make_request(kitchen), None)
    assert not IsKitchenStaffOrManager().has_permission(_make_request(customer), None)

    assert IsDeliveryPartner().has_permission(_make_request(partner), None)
    assert not IsDeliveryPartner().has_permission(_make_request(customer), None)

    assert IsCustomer().has_permission(_make_request(customer), None)
    assert not IsCustomer().has_permission(_make_request(owner), None)
    assert not IsCustomer().has_permission(_make_request(None), None)
