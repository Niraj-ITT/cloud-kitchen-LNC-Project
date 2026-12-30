from datetime import date, timedelta
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.audit.models import AuditLog
from apps.common.clock import FixedClock
from apps.inventory.services import get_ingredient_total_stock
from apps.inventory.tests.builders import create_batch, create_ingredient, create_recipe
from apps.menu.tests.builders import create_menu_item
from apps.notifications.domain.events import PAYMENT_FAILED
from apps.notifications.models import Notification
from apps.orders.models import Order
from apps.orders.services import cancel_order, place_order
from apps.orders.tests.builders import OPEN_CLOCK
from apps.payments.models import Payment, Refund
from apps.payments.services import (
    expire_unpaid_orders,
    handle_callback,
    pay_for_order,
    refund_order,
)


def _auth_client(user):
    client = APIClient()
    res = client.post(
        "/api/auth/login",
        {"email": user.email, "password": DEFAULT_TEST_PASSWORD},
        format="json",
    )
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['token']}")
    return client


@pytest.mark.django_db
def test_sc_02_successful_payment_confirms_order_and_deducts_stock_once():
    customer = create_user(email="sc02@example.com", role=User.Role.CUSTOMER)
    paneer = create_ingredient(name="P02", reorder_level=Decimal("0.000"))
    create_batch(paneer, quantity=Decimal("3.000"), expiry_date=date(2026, 6, 15))
    dish = create_menu_item(name="Paneer 02", price=Decimal("200.00"))
    create_recipe(dish, paneer, Decimal("1.000"))
    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )

    payment = pay_for_order(customer, order.id, "UPI", "ok-token", clock=OPEN_CLOCK)

    order.refresh_from_db()
    assert payment.status == Payment.Status.PAID
    assert order.status == Order.Status.CONFIRMED
    assert order.payment_status == Order.PaymentStatus.PAID
    assert get_ingredient_total_stock(paneer, today=date(2026, 6, 1)) == Decimal("2.000")


@pytest.mark.django_db
def test_sc_03_duplicate_callback_does_not_deduct_stock_twice():
    customer = create_user(email="sc03@example.com", role=User.Role.CUSTOMER)
    paneer = create_ingredient(name="P03", reorder_level=Decimal("0.000"))
    create_batch(paneer, quantity=Decimal("3.000"), expiry_date=date(2026, 6, 15))
    dish = create_menu_item(name="Paneer 03", price=Decimal("200.00"))
    create_recipe(dish, paneer, Decimal("1.000"))
    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    payment = pay_for_order(customer, order.id, "UPI", "ok-token", clock=OPEN_CLOCK)

    handle_callback(payment.idempotency_key, success=True, gateway_ref="DUP-REF", clock=OPEN_CLOCK)

    assert get_ingredient_total_stock(paneer, today=date(2026, 6, 1)) == Decimal("2.000")


@pytest.mark.django_db
def test_sc_04_failed_upi_payment_emits_event_and_retry_confirms():
    customer = create_user(email="sc04@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Dosa 04", price=Decimal("150.00"))
    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )

    failed = pay_for_order(customer, order.id, "UPI", "fail", clock=OPEN_CLOCK)
    order.refresh_from_db()
    assert failed.status == Payment.Status.FAILED
    assert order.status == Order.Status.PLACED
    assert Notification.objects.filter(event_type=PAYMENT_FAILED).exists()

    retry_clock = FixedClock(OPEN_CLOCK.now() + timedelta(minutes=5))
    succeeded = pay_for_order(customer, order.id, "UPI", "good-token", clock=retry_clock)
    order.refresh_from_db()
    assert succeeded.status == Payment.Status.PAID
    assert order.status == Order.Status.CONFIRMED


@pytest.mark.django_db
def test_sc_05_unpaid_online_order_expires_after_timeout():
    customer = create_user(email="sc05@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Idli 05", price=Decimal("100.00"))
    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    Order.objects.filter(pk=order.id).update(created_at=OPEN_CLOCK.now())

    cancelled_count = expire_unpaid_orders(now=OPEN_CLOCK.now() + timedelta(minutes=16))

    order.refresh_from_db()
    assert cancelled_count == 1
    assert order.status == Order.Status.CANCELLED


@pytest.mark.django_db
def test_sc_08_paid_order_with_short_stock_is_cancelled_and_refunded():
    c1 = create_user(email="sc08p_1@example.com", role=User.Role.CUSTOMER)
    c2 = create_user(email="sc08p_2@example.com", role=User.Role.CUSTOMER)
    paneer = create_ingredient(name="P08", reorder_level=Decimal("0.000"))
    create_batch(paneer, quantity=Decimal("1.000"), expiry_date=date(2026, 6, 15))
    dish = create_menu_item(name="Paneer 08", price=Decimal("200.00"))
    create_recipe(dish, paneer, Decimal("1.000"))

    o1 = place_order(
        c1, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    o2 = place_order(
        c2, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )

    pay_for_order(c1, o1.id, "UPI", "ok", clock=OPEN_CLOCK)
    pay_for_order(c2, o2.id, "UPI", "ok", clock=OPEN_CLOCK)

    o1.refresh_from_db()
    o2.refresh_from_db()
    assert o1.status == Order.Status.CONFIRMED
    assert o2.status == Order.Status.CANCELLED
    assert o2.payment_status == Order.PaymentStatus.REFUNDED
    assert Refund.objects.filter(payment__order=o2, status=Refund.Status.REFUNDED).exists()


@pytest.mark.django_db
def test_sc_09_cancelling_paid_order_raises_full_refund():
    customer = create_user(email="sc09p@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Curry 09", price=Decimal("200.00"))
    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    pay_for_order(customer, order.id, "UPI", "ok", clock=OPEN_CLOCK)

    cancelled = cancel_order(customer, order.id, clock=OPEN_CLOCK)

    assert cancelled.status == Order.Status.CANCELLED
    assert cancelled.payment_status == Order.PaymentStatus.REFUNDED
    refund = Refund.objects.get(payment__order=order)
    assert refund.amount == order.total
    assert refund.status == Refund.Status.REFUNDED


@pytest.mark.django_db
def test_sc_35_refund_writes_audit_log_and_rejects_over_refund_or_unpaid():
    customer = create_user(email="ref_c@example.com", role=User.Role.CUSTOMER)
    manager = create_user(email="ref_m@example.com", role=User.Role.MANAGER)
    dish = create_menu_item(name="Wrap", price=Decimal("200.00"))
    unpaid = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    paid = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    pay_for_order(customer, paid.id, "UPI", "ok", clock=OPEN_CLOCK)

    assert (
        _auth_client(manager).post(f"/api/orders/{unpaid.id}/refund", {}, format="json").status_code
        == 400
    )
    assert (
        _auth_client(manager)
        .post(f"/api/orders/{paid.id}/refund", {"amount": "9999.00"}, format="json")
        .status_code
        == 400
    )

    refund = refund_order(manager, paid.id, amount=Decimal("100.00"), reason="Partial")
    assert refund.status == Refund.Status.REFUNDED
    assert AuditLog.objects.filter(action="REFUND_ISSUED", entity=f"order:{paid.id}").exists()


@pytest.mark.django_db
def test_second_payment_rejected_while_one_is_pending():
    customer = create_user(email="pend_c@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Pend Dish", price=Decimal("200.00"))
    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    Payment.objects.create(
        order=order,
        mode="UPI",
        amount=order.total,
        status=Payment.Status.PENDING,
        idempotency_key="already-pending-key",
    )

    from apps.payments.services import PaymentAlreadyPendingError

    with pytest.raises(PaymentAlreadyPendingError):
        pay_for_order(customer, order.id, "UPI", "ok", clock=OPEN_CLOCK)


@pytest.mark.django_db
def test_partial_refund_keeps_payment_paid_and_allows_refunding_remainder():
    customer = create_user(email="part_ref_c@example.com", role=User.Role.CUSTOMER)
    manager = create_user(email="part_ref_m@example.com", role=User.Role.MANAGER)
    dish = create_menu_item(name="Part Refund Dish", price=Decimal("200.00"))
    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    payment = pay_for_order(customer, order.id, "UPI", "ok", clock=OPEN_CLOCK)
    remainder = order.total - Decimal("100.00")

    refund_order(manager, order.id, amount=Decimal("100.00"), reason="First partial")
    payment.refresh_from_db()
    order.refresh_from_db()
    assert payment.status == Payment.Status.PAID
    assert order.payment_status == Order.PaymentStatus.PAID

    refund_order(manager, order.id, amount=remainder, reason="Second partial")
    payment.refresh_from_db()
    order.refresh_from_db()
    assert payment.status == Payment.Status.REFUNDED
    assert order.payment_status == Order.PaymentStatus.REFUNDED


@pytest.mark.django_db
def test_failed_gateway_refund_does_not_mark_payment_refunded():
    from apps.payments.gateways import GatewayResult, PaymentGateway
    from apps.payments.services import RefundFailedError

    class FailingRefundGateway(PaymentGateway):
        def charge(self, amount, mode, token):
            return GatewayResult(success=True, reference="OK")

        def refund(self, reference, amount):
            return GatewayResult(success=False, reference="REF-FAIL")

        def verify_callback(self, raw_body, signature):
            return False

    customer = create_user(email="fail_ref_c@example.com", role=User.Role.CUSTOMER)
    manager = create_user(email="fail_ref_m@example.com", role=User.Role.MANAGER)
    dish = create_menu_item(name="Fail Refund Dish", price=Decimal("200.00"))
    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    payment = pay_for_order(customer, order.id, "UPI", "ok", clock=OPEN_CLOCK)

    with pytest.raises(RefundFailedError):
        refund_order(
            manager, order.id, amount=Decimal("50.00"), reason="Try", gateway=FailingRefundGateway()
        )

    payment.refresh_from_db()
    order.refresh_from_db()
    assert payment.status == Payment.Status.PAID
    assert order.payment_status == Order.PaymentStatus.PAID


@pytest.mark.django_db
def test_callback_requires_valid_hmac_signature_and_hides_idempotency_key():
    import hashlib
    import hmac
    import json

    from django.conf import settings

    customer = create_user(email="cb_sig_c@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="CB Dish", price=Decimal("200.00"))
    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    client = _auth_client(customer)
    pay_res = client.post(
        f"/api/orders/{order.id}/payments",
        {"mode": "UPI", "gateway_token": "ok"},
        format="json",
    )
    assert pay_res.status_code == 201
    assert "idempotency_key" not in pay_res.data

    payment = Payment.objects.get(pk=pay_res.data["id"])
    payload = json.dumps(
        {
            "idempotency_key": payment.idempotency_key,
            "success": True,
            "gateway_ref": "SIGNED-REF",
        }
    ).encode("utf-8")
    anon = APIClient()

    missing_sig = anon.post("/api/payments/callback", data=payload, content_type="application/json")
    assert missing_sig.status_code == 403

    wrong_sig = anon.post(
        "/api/payments/callback",
        data=payload,
        content_type="application/json",
        HTTP_X_PAYMENT_SIGNATURE="bad-signature",
    )
    assert wrong_sig.status_code == 403

    valid_sig = hmac.new(
        settings.PAYMENT_WEBHOOK_SECRET.encode("utf-8"), payload, hashlib.sha256
    ).hexdigest()
    ok_res = anon.post(
        "/api/payments/callback",
        data=payload,
        content_type="application/json",
        HTTP_X_PAYMENT_SIGNATURE=valid_sig,
    )
    assert ok_res.status_code == 200


@pytest.mark.django_db
def test_expire_unpaid_orders_skips_paid_order_and_records_history():
    from apps.orders.models import OrderStatusHistory

    customer = create_user(email="exp_hist@example.com", role=User.Role.CUSTOMER)
    dish = create_menu_item(name="Exp Dish", price=Decimal("100.00"))
    unpaid = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    paid = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "UPI", clock=OPEN_CLOCK
    )
    Order.objects.filter(pk__in=[unpaid.id, paid.id]).update(created_at=OPEN_CLOCK.now())
    pay_for_order(customer, paid.id, "UPI", "ok", clock=OPEN_CLOCK)

    cancelled = expire_unpaid_orders(now=OPEN_CLOCK.now() + timedelta(minutes=20))

    assert cancelled == 1
    unpaid.refresh_from_db()
    paid.refresh_from_db()
    assert unpaid.status == Order.Status.CANCELLED
    assert paid.status == Order.Status.CONFIRMED
    assert OrderStatusHistory.objects.filter(
        order=unpaid, from_status="PLACED", to_status="CANCELLED"
    ).exists()
