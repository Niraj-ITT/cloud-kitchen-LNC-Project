from datetime import date
from decimal import Decimal

import pytest

from apps.inventory.domain.fefo import BatchStock, InsufficientStockError, allocate_fefo


def test_sc_23_fefo_uses_earliest_expiry_first():
    today = date(2026, 6, 1)
    batches = [
        BatchStock(batch_id=1, quantity_remaining=Decimal("5.0"), expiry_date=date(2026, 6, 10)),
        BatchStock(batch_id=2, quantity_remaining=Decimal("2.0"), expiry_date=date(2026, 6, 3)),
        BatchStock(batch_id=3, quantity_remaining=Decimal("3.0"), expiry_date=date(2026, 6, 5)),
    ]

    allocations = allocate_fefo(batches, Decimal("4.0"), today)

    assert [(a.batch_id, a.quantity) for a in allocations] == [
        (2, Decimal("2.0")),
        (3, Decimal("2.0")),
    ]


def test_fefo_ignores_expired_batches():
    today = date(2026, 6, 1)
    batches = [
        BatchStock(batch_id=1, quantity_remaining=Decimal("10.0"), expiry_date=date(2026, 5, 31)),
        BatchStock(batch_id=2, quantity_remaining=Decimal("3.0"), expiry_date=date(2026, 6, 5)),
    ]

    allocations = allocate_fefo(batches, Decimal("2.0"), today)

    assert [(a.batch_id, a.quantity) for a in allocations] == [(2, Decimal("2.0"))]


def test_fefo_raises_when_stock_is_insufficient():
    today = date(2026, 6, 1)
    batches = [
        BatchStock(batch_id=1, quantity_remaining=Decimal("1.0"), expiry_date=date(2026, 6, 5)),
    ]

    with pytest.raises(InsufficientStockError):
        allocate_fefo(batches, Decimal("2.0"), today)


def test_fefo_breaks_expiry_ties_by_lowest_id():
    today = date(2026, 6, 1)
    batches = [
        BatchStock(batch_id=5, quantity_remaining=Decimal("3.0"), expiry_date=date(2026, 6, 5)),
        BatchStock(batch_id=2, quantity_remaining=Decimal("2.0"), expiry_date=date(2026, 6, 5)),
    ]

    allocations = allocate_fefo(batches, Decimal("2.0"), today)

    assert [(a.batch_id, a.quantity) for a in allocations] == [(2, Decimal("2.0"))]
