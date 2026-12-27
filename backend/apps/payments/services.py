import uuid
from datetime import timedelta
from decimal import Decimal

from apps.audit.services import record_audit
from apps.common.clock import SystemClock
from apps.common.errors import NotFoundError, PermissionDeniedError, ValidationFailedError
from apps.inventory.domain.fefo import InsufficientStockError
from apps.kitchen_settings.services import get_settings
from apps.notifications.domain.events import PAYMENT_FAILED, DomainEvent
from apps.notifications.services import event_publisher
from apps.orders.models import Order
from apps.orders.services import confirm_order, get_order_for_user
from apps.payments import repositories
from apps.payments.gateways import GatewayResult, MockPaymentGateway
from apps.payments.models import Payment, Refund

FINAL_PAYMENT_STATUSES = {
    Payment.Status.PAID,
    Payment.Status.FAILED,
    Payment.Status.REFUND_PENDING,
    Payment.Status.REFUNDED,
}


def pay_for_order(
    customer,
    order_id: int,
    mode: str,
    gateway_token: str,
    gateway=None,
    clock=None,
) -> Payment:
    active_clock = clock or SystemClock()
    active_gateway = gateway or MockPaymentGateway()
    order = get_order_for_user(customer, order_id)
    if order.customer_id != customer.id:
        raise PermissionDeniedError("You may only pay for your own orders.")
    if order.status != Order.Status.PLACED:
        raise ValidationFailedError(f"Order #{order.id} is not awaiting payment.")
    if mode not in (Order.PaymentMode.UPI, Order.PaymentMode.CARD):
        raise ValidationFailedError(f"Payment mode '{mode}' cannot be paid online.")

    settings = get_settings()
    if active_clock.now() - order.created_at > timedelta(minutes=settings.payment_timeout_minutes):
        raise ValidationFailedError(f"Payment window for order #{order.id} has expired.")

    payment = repositories.create_payment(
        order=order,
        mode=mode,
        amount=order.total,
        idempotency_key=uuid.uuid4().hex,
    )
    result = active_gateway.charge(order.total, mode, gateway_token)
    return apply_payment_result(
        payment, result, actor=customer, gateway=active_gateway, clock=clock
    )


def apply_payment_result(
    payment: Payment,
    result: GatewayResult,
    actor=None,
    gateway=None,
    clock=None,
) -> Payment:
    if payment.status in FINAL_PAYMENT_STATUSES:
        return payment

    order = payment.order
    payment.gateway_ref = result.reference
    if not result.success:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status", "gateway_ref"])
        order.payment_status = Order.PaymentStatus.FAILED
        order.save(update_fields=["payment_status"])
        record_audit(actor, "PAYMENT_FAILED", f"payment:{payment.id}", None, {"order": order.id})
        event_publisher.publish(
            DomainEvent(
                event_type=PAYMENT_FAILED,
                recipient=f"customer:{order.customer_id}",
                message=f"Payment failed for order #{order.id}. You may retry before timeout.",
            )
        )
        return payment

    payment.status = Payment.Status.PAID
    payment.save(update_fields=["status", "gateway_ref"])
    order.payment_status = Order.PaymentStatus.PAID
    order.save(update_fields=["payment_status"])
    record_audit(actor, "PAYMENT_PAID", f"payment:{payment.id}", None, {"order": order.id})
    _confirm_or_refund_on_shortage(order, payment, actor, gateway, clock)
    return payment


def handle_callback(idempotency_key: str, success: bool, gateway_ref: str, clock=None) -> Payment:
    payment = repositories.find_payment_by_key(idempotency_key)
    if payment is None:
        raise NotFoundError(f"Payment with idempotency key '{idempotency_key}' not found.")
    result = GatewayResult(success=success, reference=gateway_ref)
    return apply_payment_result(payment, result, clock=clock)


def refund_order(
    actor,
    order_id: int,
    amount: Decimal | None = None,
    reason: str = "",
    gateway=None,
) -> Refund:
    order = get_order_for_user(actor, order_id)
    payment = repositories.find_paid_payment_for_order(order)
    if payment is None:
        raise ValidationFailedError(f"Order #{order.id} has no paid payment to refund.")
    refund_amount = payment.amount if amount is None else amount
    if refund_amount <= Decimal("0.00") or refund_amount > payment.amount:
        raise ValidationFailedError(
            f"Refund amount {refund_amount} must be between 0.01 and {payment.amount}."
        )
    return _issue_refund(actor, order, payment, refund_amount, reason, gateway)


def refund_paid_payment_if_present(order: Order, actor=None, reason: str = "") -> None:
    payment = repositories.find_paid_payment_for_order(order)
    if payment is None:
        return
    _issue_refund(actor, order, payment, payment.amount, reason, gateway=None)


def expire_unpaid_orders(now=None) -> int:
    current_time = now or SystemClock().now()
    timeout_minutes = get_settings().payment_timeout_minutes
    cutoff = current_time - timedelta(minutes=timeout_minutes)
    expired_orders = repositories.list_expired_unpaid_orders(cutoff)
    for order in expired_orders:
        order.status = Order.Status.CANCELLED
        order.save(update_fields=["status"])
        record_audit(
            user=None,
            action="ORDER_STATUS_CHANGED",
            entity=f"order:{order.id}",
            old_value={"status": Order.Status.PLACED},
            new_value={"status": Order.Status.CANCELLED, "reason": "payment_timeout"},
        )
    return len(expired_orders)


def _confirm_or_refund_on_shortage(order, payment, actor, gateway, clock) -> None:
    try:
        confirm_order(order, actor=actor, clock=clock)
    except InsufficientStockError:
        _issue_refund(actor, order, payment, payment.amount, "Insufficient stock", gateway)
        cancel_order_row_only(order, actor)


def cancel_order_row_only(order: Order, actor) -> None:
    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status"])
    record_audit(
        user=actor,
        action="ORDER_STATUS_CHANGED",
        entity=f"order:{order.id}",
        old_value={"status": Order.Status.PLACED},
        new_value={"status": Order.Status.CANCELLED, "reason": "out_of_stock"},
    )


def _issue_refund(actor, order, payment, amount: Decimal, reason: str, gateway) -> Refund:
    active_gateway = gateway or MockPaymentGateway()
    refund = repositories.create_refund(payment, amount, reason)
    active_gateway.refund(payment.gateway_ref, amount)
    refund.status = Refund.Status.REFUNDED
    refund.save(update_fields=["status"])
    payment.status = Payment.Status.REFUNDED
    payment.save(update_fields=["status"])
    order.payment_status = Order.PaymentStatus.REFUNDED
    order.save(update_fields=["payment_status"])
    record_audit(
        user=actor,
        action="REFUND_ISSUED",
        entity=f"order:{order.id}",
        old_value={"payment_status": Payment.Status.PAID},
        new_value={"payment_status": Payment.Status.REFUNDED, "amount": str(amount)},
    )
    return refund
