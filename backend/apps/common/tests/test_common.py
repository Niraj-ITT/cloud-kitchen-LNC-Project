from datetime import datetime, timezone
from decimal import Decimal

import pytest
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.common.clock import FixedClock
from apps.common.errors import KitchenError, NotFoundError, PermissionDeniedError
from apps.common.exception_handler import kitchen_exception_handler
from apps.common.money import round_money


def test_fixed_clock_returns_configured_time():
    expected = datetime(2026, 1, 15, 12, 30, 0, tzinfo=timezone.utc)
    clock = FixedClock(expected)

    assert clock.now() == expected


def test_round_money_uses_half_up():
    assert round_money(Decimal("10.005")) == Decimal("10.01")


def test_round_money_keeps_two_decimal_places():
    assert round_money(Decimal("42")) == Decimal("42.00")


def test_exception_handler_maps_kitchen_error():
    error = NotFoundError("Order 99 not found")

    response = kitchen_exception_handler(error, context={})

    assert response.status_code == 404
    assert response.data == {"error": "NOT_FOUND", "message": "Order 99 not found"}


def test_exception_handler_maps_permission_denied():
    error = PermissionDeniedError("Only owners can edit prices")

    response = kitchen_exception_handler(error, context={})

    assert response.status_code == 403
    assert response.data == {
        "error": "PERMISSION_DENIED",
        "message": "Only owners can edit prices",
    }


def test_exception_handler_maps_validation_error_with_details():
    error = ValidationError({"email": ["This field is required."]})

    response = kitchen_exception_handler(error, context={})

    assert response.status_code == 400
    assert response.data["error"] == "VALIDATION_ERROR"
    assert "details" in response.data
    assert response.data["details"] == {"email": ["This field is required."]}


def test_kitchen_error_has_default_code_and_status():
    error = KitchenError("Something failed")

    assert error.code == "KITCHEN_ERROR"
    assert error.http_status == 400
    assert str(error) == "Something failed"


@pytest.mark.django_db
def test_health_endpoint_returns_ok():
    client = APIClient()

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
