from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.audit.models import AuditLog
from apps.common.clock import FixedClock
from apps.inventory.models import WastageLog
from apps.inventory.services import check_expiry_alerts
from apps.inventory.tests.builders import create_batch, create_ingredient
from apps.notifications.domain.events import EXPIRY_NEAR
from apps.notifications.models import Notification

IST = ZoneInfo("Asia/Kolkata")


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
def test_sc_38_wastage_reduces_batch_stock_and_records_cost():
    manager = create_user(email="w_mgr@example.com", role=User.Role.MANAGER)
    cheese = create_ingredient(name="CheeseWastage", unit="kg")
    batch = create_batch(
        cheese,
        quantity=Decimal("5.000"),
        expiry_date=date(2026, 12, 27),
        unit_cost=Decimal("200.00"),
    )

    res = _auth_client(manager).post(
        "/api/inventory/wastage",
        {"batch_id": batch.id, "quantity": "2.000", "reason": "EXPIRED"},
        format="json",
    )

    assert res.status_code == 201
    assert res.data["cost"] == "400.00"
    batch.refresh_from_db()
    assert batch.quantity_remaining == Decimal("3.000")
    assert WastageLog.objects.filter(batch=batch, reason="EXPIRED", cost=Decimal("400.00")).exists()
    assert AuditLog.objects.filter(action="WASTAGE_LOGGED").exists()


@pytest.mark.django_db
def test_wastage_larger_than_batch_is_rejected():
    manager = create_user(email="w_big@example.com", role=User.Role.MANAGER)
    cream = create_ingredient(name="CreamWastage", unit="litre")
    batch = create_batch(
        cream, quantity=Decimal("1.500"), expiry_date=date(2027, 1, 10), unit_cost=Decimal("100.00")
    )

    res = _auth_client(manager).post(
        "/api/inventory/wastage",
        {"batch_id": batch.id, "quantity": "3.000", "reason": "SPILLED"},
        format="json",
    )

    assert res.status_code == 400
    batch.refresh_from_db()
    assert batch.quantity_remaining == Decimal("1.500")


@pytest.mark.django_db
def test_sc_24_expiry_near_alert_raised_once_per_batch():
    cream = create_ingredient(name="MilkAlert", unit="litre")
    today = date(2026, 6, 1)
    clock = FixedClock(datetime(2026, 6, 1, 10, 0, tzinfo=IST))
    create_batch(cream, quantity=Decimal("2.000"), expiry_date=today + timedelta(days=1))
    create_batch(cream, quantity=Decimal("2.000"), expiry_date=today + timedelta(days=10))

    check_expiry_alerts(clock=clock)
    check_expiry_alerts(clock=clock)

    assert Notification.objects.filter(event_type=EXPIRY_NEAR, channel="CONSOLE").count() == 1
