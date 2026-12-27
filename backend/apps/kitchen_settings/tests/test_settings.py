from datetime import time
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.audit.models import AuditLog
from apps.kitchen_settings.services import get_settings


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
def test_settings_defaults_match_decisions():
    settings = get_settings()

    assert settings.gst_rate == Decimal("5.00")
    assert settings.opening_time == time(9, 0)
    assert settings.closing_time == time(23, 0)
    assert settings.min_delivery_order == Decimal("150.00")
    assert settings.cod_limit == Decimal("2000.00")
    assert settings.payment_timeout_minutes == 15
    assert settings.stacking_rule == "BEST_ONLY"
    assert settings.max_active_deliveries == 3
    assert settings.expiry_alert_days == 2
    assert settings.busy_kitchen_threshold == 10
    assert settings.unassigned_delivery_alert_minutes == 10
    assert settings.queue_strategy == "WEIGHTED"
    assert settings.waiting_weight == Decimal("2.00")
    assert settings.delayed_bonus == Decimal("20.00")
    assert settings.delivery_bonus == Decimal("5.00")
    assert settings.prep_time_weight == Decimal("0.50")
    assert settings.happy_hour_percent == Decimal("0.00")
    assert settings.first_order_percent == Decimal("0.00")


@pytest.mark.django_db
def test_owner_can_update_settings_and_audit_is_recorded():
    owner = create_user(email="set_owner@example.com", role=User.Role.OWNER)
    client = _auth_client(owner)

    response = client.patch("/api/settings", {"gst_rate": "12.00"}, format="json")

    assert response.status_code == 200
    assert response.data["gst_rate"] == "12.00"
    assert AuditLog.objects.filter(action="SETTINGS_UPDATED").exists()


@pytest.mark.django_db
def test_manager_cannot_access_settings():
    manager = create_user(email="set_mgr@example.com", role=User.Role.MANAGER)
    client = _auth_client(manager)

    assert client.get("/api/settings").status_code == 403
    assert client.patch("/api/settings", {"gst_rate": "10.00"}, format="json").status_code == 403
