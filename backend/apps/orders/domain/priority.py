from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class QueueWeights:
    waiting_weight: Decimal
    delayed_bonus: Decimal
    delivery_bonus: Decimal
    prep_time_weight: Decimal


@dataclass(frozen=True)
class QueueCandidate:
    order_id: int
    order_type: str
    confirmed_at: datetime
    waiting_minutes: Decimal
    max_prep_time_min: int
    is_delayed: bool


class QueuePriorityStrategy(ABC):
    @abstractmethod
    def sort(self, candidates: list[QueueCandidate]) -> list[QueueCandidate]:
        """Return candidates sorted from highest to lowest cooking priority."""


class FifoPriority(QueuePriorityStrategy):
    def sort(self, candidates: list[QueueCandidate]) -> list[QueueCandidate]:
        return sorted(candidates, key=lambda c: (c.confirmed_at, c.order_id))


class WeightedScorePriority(QueuePriorityStrategy):
    def __init__(self, weights: QueueWeights):
        self._weights = weights

    def score(self, candidate: QueueCandidate) -> Decimal:
        delayed = self._weights.delayed_bonus if candidate.is_delayed else ZERO
        delivery = self._weights.delivery_bonus if candidate.order_type == "DELIVERY" else ZERO
        return (
            candidate.waiting_minutes * self._weights.waiting_weight
            + delayed
            + delivery
            - Decimal(candidate.max_prep_time_min) * self._weights.prep_time_weight
        )

    def sort(self, candidates: list[QueueCandidate]) -> list[QueueCandidate]:
        return sorted(candidates, key=lambda c: (-self.score(c), c.confirmed_at, c.order_id))


def build_priority_strategy(strategy_name: str, weights: QueueWeights) -> QueuePriorityStrategy:
    if strategy_name == "FIFO":
        return FifoPriority()
    return WeightedScorePriority(weights)
