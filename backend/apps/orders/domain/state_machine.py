from apps.common.errors import KitchenError

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "PLACED": {"CONFIRMED", "CANCELLED"},
    "CONFIRMED": {"PREPARING", "CANCELLED"},
    "PREPARING": {"READY"},
    "READY": {"COMPLETED", "OUT_FOR_DELIVERY"},
    "OUT_FOR_DELIVERY": {"DELIVERED", "DELIVERY_FAILED"},
    "DELIVERED": set(),
    "COMPLETED": set(),
    "DELIVERY_FAILED": set(),
    "CANCELLED": set(),
}


class InvalidStateTransitionError(KitchenError):
    code = "INVALID_STATE_TRANSITION"
    http_status = 409


def check_transition(from_status: str, to_status: str, order_type: str) -> None:
    allowed = ALLOWED_TRANSITIONS.get(from_status, set())
    if to_status not in allowed:
        raise InvalidStateTransitionError(
            f"Cannot transition order from {from_status} to {to_status}."
        )
    if to_status == "COMPLETED" and order_type != "PICKUP":
        raise InvalidStateTransitionError("Only PICKUP orders can transition to COMPLETED.")
    if to_status == "OUT_FOR_DELIVERY" and order_type != "DELIVERY":
        raise InvalidStateTransitionError(
            "Only DELIVERY orders can transition to OUT_FOR_DELIVERY."
        )
