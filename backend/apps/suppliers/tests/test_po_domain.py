import pytest

from apps.suppliers.domain.state_machine import (
    InvalidPurchaseOrderTransitionError,
    check_po_transition,
)


def test_allowed_po_transitions():
    check_po_transition("DRAFT", "SENT")
    check_po_transition("DRAFT", "CANCELLED")
    check_po_transition("SENT", "RECEIVED")
    check_po_transition("SENT", "PARTIALLY_RECEIVED")
    check_po_transition("SENT", "CANCELLED")
    check_po_transition("PARTIALLY_RECEIVED", "RECEIVED")


def test_illegal_po_transitions_are_rejected():
    for from_status, to_status in (
        ("DRAFT", "RECEIVED"),
        ("RECEIVED", "SENT"),
        ("CANCELLED", "SENT"),
        ("RECEIVED", "CANCELLED"),
    ):
        with pytest.raises(InvalidPurchaseOrderTransitionError):
            check_po_transition(from_status, to_status)
