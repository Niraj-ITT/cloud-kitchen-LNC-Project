import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.audit.models import AuditLog
from apps.audit.services import (
    AuditImmutableError,
    delete_audit_log,
    record_audit,
    update_audit_log,
)


def _auth_client(user):
    client = APIClient()
    response = client.post(
        "/api/auth/login",
        {"email": user.email, "password": DEFAULT_TEST_PASSWORD},
        format="json",
    )
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['token']}")
    return client


@pytest.mark.django_db
def test_record_audit_persists_entry():
    owner = create_user(email="aud_owner@example.com", role=User.Role.OWNER)

    entry = record_audit(
        user=owner,
        action="PRICE_CHANGED",
        entity="menu_item:1",
        old_value={"price": "200.00"},
        new_value={"price": "220.00"},
    )

    assert entry.pk is not None
    assert entry.action == "PRICE_CHANGED"
    assert entry.entity == "menu_item:1"
    assert entry.old_value == {"price": "200.00"}
    assert entry.new_value == {"price": "220.00"}


@pytest.mark.django_db
def test_audit_log_cannot_be_updated_through_service():
    owner = create_user(email="aud_u@example.com", role=User.Role.OWNER)
    entry = record_audit(owner, "CREATED", "item:1", None, {"name": "Dal"})

    with pytest.raises(AuditImmutableError):
        update_audit_log(entry.id, action="TAMPERED")


@pytest.mark.django_db
def test_audit_log_cannot_be_deleted_through_service():
    owner = create_user(email="aud_d@example.com", role=User.Role.OWNER)
    entry = record_audit(owner, "CREATED", "item:2", None, {"name": "Roti"})

    with pytest.raises(AuditImmutableError):
        delete_audit_log(entry.id)


@pytest.mark.django_db
def test_sc_35_owner_can_list_audit_logs():
    owner = create_user(email="aud_list@example.com", role=User.Role.OWNER)
    record_audit(
        owner, "ORDER_STATUS_CHANGED", "order:1", {"status": "PLACED"}, {"status": "CONFIRMED"}
    )
    client = _auth_client(owner)

    response = client.get("/api/audit-logs")

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["action"] == "ORDER_STATUS_CHANGED"


@pytest.mark.django_db
def test_manager_cannot_list_audit_logs():
    manager = create_user(email="aud_mgr@example.com", role=User.Role.MANAGER)
    client = _auth_client(manager)

    response = client.get("/api/audit-logs")

    assert response.status_code == 403


@pytest.mark.django_db
def test_staff_creation_writes_audit_entry():
    owner = create_user(email="aud_staff_owner@example.com", role=User.Role.OWNER)
    client = _auth_client(owner)

    response = client.post(
        "/api/staff",
        {
            "email": "new_chef@example.com",
            "password": DEFAULT_TEST_PASSWORD,
            "name": "Chef",
            "role": User.Role.KITCHEN_STAFF,
        },
        format="json",
    )

    assert response.status_code == 201
    assert AuditLog.objects.filter(action="STAFF_CREATED").exists()
