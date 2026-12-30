import uuid
from datetime import timedelta
from decimal import Decimal

from django.db import transaction

from apps.audit.services import record_audit
from apps.common.clock import SystemClock
from apps.common.errors import (
    KitchenError,
    NotFoundError,
    PermissionDeniedError,
    ValidationFailedError,
)
from apps.inventory.domain.fefo import InsufficientStockError
from apps.kitchen_settings.services import get_settings
from apps.notifications.domain.events import PAYMENT_FAILED, DomainEvent
from apps.notifications.services import event_publisher
from apps.orders import repositories as order_repositories
from apps.orders.models import Order
from apps.orders.services import confirm_order, get_order_for_user, transition_order_status_system
from apps.payments import repositories
from apps.payments.gateways import GatewayResult, MockPaymentGateway
from apps.payments.models import Payment, Refund

FINAL_PAYMENT_STATUSES = {
    Payment.Status.PAID,
    Payment.Status.FAILED,
    Payment.Status.REFUND_PENDING,
    Payment.Status.REFUNDED,
}


class PaymentAlreadyPendingError(KitchenError):
    code = "PAYMENT_PENDING"
    http_status = 409


class RefundFailedError(KitchenError):
    code = "REFUND_FAILED"
    http_status = 502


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
    if mode not in (Order.PaymentMode.UPI, Order.PaymentMode.CARD):
        raise ValidationFailedError(f"Payment mode '{mode}' cannot be paid online.")

    settings = get_settings()
    with transaction.atomic():
        order = order_repositories.find_order_for_update(order_id)
        if order is None:
            raise NotFoundError(f"Order {order_id} not found.")
        if order.customer_id != customer.id:
            raise PermissionDeniedError("You may only pay for your own orders.")
        if order.status != Order.Status.PLACED:
            raise ValidationFailedError(f"Order #{order.id} is not awaiting payment.")
        if active_clock.now() - order.created_at > timedelta(
            minutes=settings.payment_timeout_minutes
        ):
            raise ValidationFailedError(f"Payment window for order #{order.id} has expired.")
        if repositories.has_pending_payment_for_order(order):
            raise PaymentAlreadyPendingError(f"Order #{order.id} already has a pending payment.")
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
    with transaction.atomic():
        locked_payment = repositories.find_payment_for_update(payment.id)
        if locked_payment is None or locked_payment.status in FINAL_PAYMENT_STATUSES:
            return locked_payment or payment

        order = order_repositories.find_order_for_update(locked_payment.order_id)
        locked_payment.gateway_ref = result.reference
        if not result.success:
            locked_payment.status = Payment.Status.FAILED
            locked_payment.save(update_fields=["status", "gateway_ref"])
            order.payment_status = Order.PaymentStatus.FAILED
            order.save(update_fields=["payment_status"])
            record_audit(
                actor, "PAYMENT_FAILED", f"payment:{locked_payment.id}", None, {"order": order.id}
            )
            event_publisher.publish(
                DomainEvent(
                    event_type=PAYMENT_FAILED,
                    recipient=f"customer:{order.customer_id}",
                    message=f"Payment failed for order #{order.id}. You may retry before timeout.",
                )
            )
            return locked_payment

        locked_payment.status = Payment.Status.PAID
        locked_payment.save(update_fields=["status", "gateway_ref"])
        order.payment_status = Order.PaymentStatus.PAID
        order.save(update_fields=["payment_status"])
        record_audit(
            actor, "PAYMENT_PAID", f"payment:{locked_payment.id}", None, {"order": order.id}
        )
        _confirm_or_refund_on_shortage(order, locked_payment, actor, gateway, clock)
        return locked_payment


def handle_callback(idempotency_key: str, success: bool, gateway_ref: str, clock=None) -> Payment:
    payment = repositories.find_payment_by_key(idempotency_key)
    if payment is None:
        raise NotFoundError(f"Payment with idempotency key '{idempotency_key}' not found.")
    result = GatewayResult(success=success, reference=gateway_ref)
    return apply_payment_result(payment, result, clock=clock)


def verify_callback_signature(raw_body: bytes, signature: str, gateway=None) -> bool:
    active_gateway = gateway or MockPaymentGateway()
    return active_gateway.verify_callback(raw_body, signature)


def refund_order(
    actor,
    order_id: int,
    amount: Decimal | None = None,
    reason: str = "",
    gateway=None,
) -> Refund:
    order = get_order_for_user(actor, order_id)
    with transaction.atomic():
        locked_order = order_repositories.find_order_for_update(order.id)
        payment = repositories.find_paid_payment_for_order(locked_order)
        if payment is None:
            raise ValidationFailedError(f"Order #{locked_order.id} has no paid payment to refund.")
        already_refunded = repositories.total_refunded_for_payment(payment)
        remaining = payment.amount - already_refunded
        refund_amount = remaining if amount is None else amount
        if refund_amount <= Decimal("0.00") or refund_amount > remaining:
            raise ValidationFailedError(
                f"Refund amount {refund_amount} must be between 0.01 and {remaining}."
            )
        return _issue_refund(actor, locked_order, payment, refund_amount, reason, gateway)


def refund_paid_payment_if_present(order: Order, actor=None, reason: str = "") -> None:
    payment = repositories.find_paid_payment_for_order(order)
    if payment is None:
        return
    remaining = payment.amount - repositories.total_refunded_for_payment(payment)
    if remaining <= Decimal("0.00"):
        return
    _issue_refund(actor, order, payment, remaining, reason, gateway=None)


def expire_unpaid_orders(now=None) -> int:
    current_time = now or SystemClock().now()
    timeout_minutes = get_settings().payment_timeout_minutes
    cutoff = current_time - timedelta(minutes=timeout_minutes)
    candidate_ids = repositories.list_expired_unpaid_order_ids(cutoff)
    cancelled_count = 0
    for order_id in candidate_ids:
        with transaction.atomic():
            order = order_repositories.find_order_for_update(order_id)
            if order is None or order.status != Order.Status.PLACED:
                continue
            if order.created_at >= cutoff:
                continue
            if repositories.find_paid_payment_for_order(order) is not None:
                continue
            transition_order_status_system(order, Order.Status.CANCELLED, actor=None)
            cancelled_count += 1
    return cancelled_count


def _confirm_or_refund_on_shortage(order, payment, actor, gateway, clock) -> None:
    try:
        confirm_order(order, actor=actor, clock=clock)
    except InsufficientStockError:
        _issue_refund(actor, order, payment, payment.amount, "Insufficient stock", gateway)
        cancel_order_row_only(order, actor)


def cancel_order_row_only(order: Order, actor) -> None:
    transition_order_status_system(order, Order.Status.CANCELLED, actor=actor)


def _issue_refund(actor, order, payment, amount: Decimal, reason: str, gateway) -> Refund:
    active_gateway = gateway or MockPaymentGateway()
    refund = repositories.create_refund(payment, amount, reason)
    result = active_gateway.refund(payment.gateway_ref, amount)
    if not result.success:
        record_audit(
            user=actor,
            action="REFUND_FAILED",
            entity=f"order:{order.id}",
            old_value={"payment_status": payment.status},
            new_value={"refund_id": refund.id, "amount": str(amount)},
        )
        raise RefundFailedError(f"Refund failed for order #{order.id}: provider rejected refund.")

    refund.status = Refund.Status.REFUNDED
    refund.save(update_fields=["status"])
    total_refunded = repositories.total_refunded_for_payment(payment)
    if total_refunded >= payment.amount:
        payment.status = Payment.Status.REFUNDED
        payment.save(update_fields=["status"])
        order.payment_status = Order.PaymentStatus.REFUNDED
        order.save(update_fields=["payment_status"])
    record_audit(
        user=actor,
        action="REFUND_ISSUED",
        entity=f"order:{order.id}",
        old_value={"payment_status": Payment.Status.PAID},
        new_value={
            "payment_status": payment.status,
            "amount": str(amount),
            "total_refunded": str(total_refunded),
        },
    )
    return refund
