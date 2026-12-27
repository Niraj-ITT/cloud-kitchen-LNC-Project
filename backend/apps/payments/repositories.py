from apps.orders.models import Order
from apps.payments.models import Payment, Refund


def create_payment(order: Order, mode: str, amount, idempotency_key: str) -> Payment:
    return Payment.objects.create(
        order=order,
        mode=mode,
        amount=amount,
        status=Payment.Status.PENDING,
        idempotency_key=idempotency_key,
    )


def find_payment_by_key(idempotency_key: str):
    return Payment.objects.select_related("order").filter(idempotency_key=idempotency_key).first()


def find_paid_payment_for_order(order: Order):
    return Payment.objects.filter(order=order, status=Payment.Status.PAID).first()


def create_refund(payment: Payment, amount, reason: str) -> Refund:
    return Refund.objects.create(
        payment=payment,
        amount=amount,
        reason=reason,
        status=Refund.Status.REFUND_PENDING,
    )


def list_expired_unpaid_orders(cutoff):
    return list(
        Order.objects.filter(
            status=Order.Status.PLACED,
            payment_mode__in=[Order.PaymentMode.UPI, Order.PaymentMode.CARD],
            created_at__lt=cutoff,
        )
    )
