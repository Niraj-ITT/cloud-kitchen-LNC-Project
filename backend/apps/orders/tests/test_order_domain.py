from datetime import time
from decimal import Decimal

import pytest

from apps.orders.domain.rules import (
    CodLimitExceededError,
    KitchenClosedError,
    MinimumOrderNotMetError,
    check_cod_limit,
    check_delivery_minimum,
    check_operating_hours,
)
from apps.orders.domain.state_machine import InvalidStateTransitionError, check_transition


def test_allowed_pickup_order_lifecycle():
    check_transition("PLACED", "CONFIRMED", "PICKUP")
    check_transition("CONFIRMED", "PREPARING", "PICKUP")
    check_transition("PREPARING", "READY", "PICKUP")
    check_transition("READY", "COMPLETED", "PICKUP")


def test_allowed_delivery_order_lifecycle():
    check_transition("PLACED", "CONFIRMED", "DELIVERY")
    check_transition("CONFIRMED", "PREPARING", "DELIVERY")
    check_transition("PREPARING", "READY", "DELIVERY")
    check_transition("READY", "OUT_FOR_DELIVERY", "DELIVERY")
    check_transition("OUT_FOR_DELIVERY", "DELIVERED", "DELIVERY")


def test_sc_26_ready_to_preparing_is_rejected():
    with pytest.raises(InvalidStateTransitionError):
        check_transition("READY", "PREPARING", "DELIVERY")


def test_pickup_cannot_move_out_for_delivery():
    with pytest.raises(InvalidStateTransitionError):
        check_transition("READY", "OUT_FOR_DELIVERY", "PICKUP")


def test_delivery_cannot_move_to_completed():
    with pytest.raises(InvalidStateTransitionError):
        check_transition("READY", "COMPLETED", "DELIVERY")


def test_final_states_reject_any_transition():
    for final_status in ("DELIVERED", "COMPLETED", "CANCELLED", "DELIVERY_FAILED"):
        with pytest.raises(InvalidStateTransitionError):
            check_transition(final_status, "PREPARING", "DELIVERY")


def test_operating_hours_open_and_closed():
    check_operating_hours(time(12, 0), time(9, 0), time(23, 0))
    with pytest.raises(KitchenClosedError):
        check_operating_hours(time(23, 0), time(9, 0), time(23, 0))


def test_cod_limit_check():
    check_cod_limit("COD", Decimal("2000.00"), Decimal("2000.00"))
    with pytest.raises(CodLimitExceededError):
        check_cod_limit("COD", Decimal("2000.01"), Decimal("2000.00"))


def test_delivery_minimum_check():
    check_delivery_minimum("PICKUP", Decimal("50.00"), Decimal("150.00"))
    check_delivery_minimum("DELIVERY", Decimal("150.00"), Decimal("150.00"))
    with pytest.raises(MinimumOrderNotMetError):
        check_delivery_minimum("DELIVERY", Decimal("100.00"), Decimal("150.00"))
