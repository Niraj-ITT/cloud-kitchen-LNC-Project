from datetime import datetime, timezone
from decimal import Decimal

from apps.orders.domain.priority import (
    FifoPriority,
    QueueCandidate,
    QueueWeights,
    WeightedScorePriority,
)


def _weights():
    return QueueWeights(
        waiting_weight=Decimal("2.00"),
        delayed_bonus=Decimal("20.00"),
        delivery_bonus=Decimal("5.00"),
        prep_time_weight=Decimal("0.50"),
    )


def test_weighted_priority_moves_delayed_order_ahead():
    delayed = QueueCandidate(
        order_id=1,
        order_type="PICKUP",
        confirmed_at=datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc),
        waiting_minutes=Decimal("20"),
        max_prep_time_min=15,
        is_delayed=True,
    )
    fresh = QueueCandidate(
        order_id=2,
        order_type="DELIVERY",
        confirmed_at=datetime(2026, 6, 1, 12, 10, tzinfo=timezone.utc),
        waiting_minutes=Decimal("5"),
        max_prep_time_min=15,
        is_delayed=False,
    )

    ordered = WeightedScorePriority(_weights()).sort([fresh, delayed])

    assert [c.order_id for c in ordered] == [1, 2]


def test_fifo_priority_orders_oldest_confirmed_first():
    older = QueueCandidate(
        order_id=10,
        order_type="PICKUP",
        confirmed_at=datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc),
        waiting_minutes=Decimal("10"),
        max_prep_time_min=30,
        is_delayed=False,
    )
    newer = QueueCandidate(
        order_id=20,
        order_type="DELIVERY",
        confirmed_at=datetime(2026, 6, 1, 12, 5, tzinfo=timezone.utc),
        waiting_minutes=Decimal("5"),
        max_prep_time_min=5,
        is_delayed=True,
    )

    ordered = FifoPriority().sort([newer, older])

    assert [c.order_id for c in ordered] == [10, 20]
