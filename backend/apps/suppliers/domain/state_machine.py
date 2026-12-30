from apps.common.errors import KitchenError

ALLOWED_PO_TRANSITIONS: dict[str, set[str]] = {
    "DRAFT": {"SENT", "CANCELLED"},
    "SENT": {"RECEIVED", "PARTIALLY_RECEIVED", "CANCELLED"},
    "PARTIALLY_RECEIVED": {"PARTIALLY_RECEIVED", "RECEIVED"},
    "RECEIVED": set(),
    "CANCELLED": set(),
}


class InvalidPurchaseOrderTransitionError(KitchenError):
    code = "INVALID_PO_TRANSITION"
    http_status = 409


def check_po_transition(from_status: str, to_status: str) -> None:
    allowed = ALLOWED_PO_TRANSITIONS.get(from_status, set())
    if to_status not in allowed:
        raise InvalidPurchaseOrderTransitionError(
            f"Cannot transition purchase order from {from_status} to {to_status}."
        )
