import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class GatewayResult:
    success: bool
    reference: str


class PaymentGateway(ABC):
    @abstractmethod
    def charge(self, amount: Decimal, mode: str, token: str) -> GatewayResult:
        """Charge the customer via the payment provider."""

    @abstractmethod
    def refund(self, reference: str, amount: Decimal) -> GatewayResult:
        """Refund a previously completed charge."""


class MockPaymentGateway(PaymentGateway):
    def charge(self, amount: Decimal, mode: str, token: str) -> GatewayResult:
        if token == "fail":
            return GatewayResult(success=False, reference=f"MOCK-FAIL-{uuid.uuid4().hex[:8]}")
        return GatewayResult(success=True, reference=f"MOCK-{mode}-{uuid.uuid4().hex[:8]}")

    def refund(self, reference: str, amount: Decimal) -> GatewayResult:
        return GatewayResult(success=True, reference=f"MOCK-REF-{uuid.uuid4().hex[:8]}")
