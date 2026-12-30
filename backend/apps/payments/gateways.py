import hashlib
import hmac
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings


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

    @abstractmethod
    def verify_callback(self, raw_body: bytes, signature: str) -> bool:
        """Verify that a webhook callback originated from the payment provider."""


class MockPaymentGateway(PaymentGateway):
    def charge(self, amount: Decimal, mode: str, token: str) -> GatewayResult:
        if token == "fail":
            return GatewayResult(success=False, reference=f"MOCK-FAIL-{uuid.uuid4().hex[:8]}")
        return GatewayResult(success=True, reference=f"MOCK-{mode}-{uuid.uuid4().hex[:8]}")

    def refund(self, reference: str, amount: Decimal) -> GatewayResult:
        return GatewayResult(success=True, reference=f"MOCK-REF-{uuid.uuid4().hex[:8]}")

    def verify_callback(self, raw_body: bytes, signature: str) -> bool:
        secret = getattr(settings, "PAYMENT_WEBHOOK_SECRET", "")
        if not secret or not signature:
            return False
        expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)
