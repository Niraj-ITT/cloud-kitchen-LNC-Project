from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from apps.common.errors import KitchenError

ZERO = Decimal("0.000")


class InsufficientStockError(KitchenError):
    code = "OUT_OF_STOCK"
    http_status = 409


@dataclass(frozen=True)
class BatchStock:
    batch_id: int
    quantity_remaining: Decimal
    expiry_date: date


@dataclass(frozen=True)
class Allocation:
    batch_id: int
    quantity: Decimal


def allocate_fefo(
    batches: list[BatchStock], required_qty: Decimal, today: date
) -> list[Allocation]:
    usable = [
        batch for batch in batches if batch.expiry_date >= today and batch.quantity_remaining > ZERO
    ]
    usable.sort(key=lambda batch: (batch.expiry_date, batch.batch_id))

    allocations = []
    remaining = required_qty
    for batch in usable:
        if remaining <= ZERO:
            break
        take = min(batch.quantity_remaining, remaining)
        allocations.append(Allocation(batch_id=batch.batch_id, quantity=take))
        remaining -= take

    if remaining > ZERO:
        raise InsufficientStockError(
            f"Insufficient stock: required {required_qty}, short by {remaining}."
        )
    return allocations
