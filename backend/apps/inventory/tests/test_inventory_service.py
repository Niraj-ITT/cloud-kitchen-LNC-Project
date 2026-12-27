from datetime import date
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.inventory.domain.fefo import InsufficientStockError
from apps.inventory.models import StockDeduction
from apps.inventory.services import get_ingredient_total_stock, is_menu_item_orderable
from apps.inventory.tests.builders import create_batch, create_ingredient, create_recipe
from apps.menu.models import ComboItem
from apps.menu.tests.builders import create_menu_item
from apps.notifications.domain.events import LOW_STOCK
from apps.notifications.models import Notification
from apps.orders.models import Order
from apps.orders.services import cancel_order, place_order, transition_order_status
from apps.orders.tests.builders import OPEN_CLOCK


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
def test_sc_08_second_cod_order_for_last_portion_is_rejected():
    customer = create_user(email="sc08@example.com", role=User.Role.CUSTOMER)
    paneer = create_ingredient(name="Paneer", reorder_level=Decimal("0.000"))
    batch = create_batch(paneer, quantity=Decimal("1.000"), expiry_date=date(2026, 6, 10))
    dish = create_menu_item(name="Kadai Paneer", price=Decimal("250.00"))
    create_recipe(dish, paneer, Decimal("1.000"))

    first = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )
    assert first.status == Order.Status.CONFIRMED

    with pytest.raises(InsufficientStockError):
        place_order(
            customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
        )

    batch.refresh_from_db()
    assert batch.quantity_remaining == Decimal("0.000")
    assert Order.objects.count() == 1


@pytest.mark.django_db
def test_sc_09_cancel_confirmed_order_restores_exact_batches():
    customer = create_user(email="sc09@example.com", role=User.Role.CUSTOMER)
    paneer = create_ingredient(name="PaneerRestore", reorder_level=Decimal("0.000"))
    early = create_batch(paneer, quantity=Decimal("1.000"), expiry_date=date(2026, 6, 5))
    late = create_batch(paneer, quantity=Decimal("2.000"), expiry_date=date(2026, 6, 15))
    dish = create_menu_item(name="Paneer Dish")
    create_recipe(dish, paneer, Decimal("1.500"))

    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )
    early.refresh_from_db()
    late.refresh_from_db()
    assert early.quantity_remaining == Decimal("0.000")
    assert late.quantity_remaining == Decimal("1.500")

    cancelled = cancel_order(customer, order.id, clock=OPEN_CLOCK)
    early.refresh_from_db()
    late.refresh_from_db()
    assert cancelled.status == Order.Status.CANCELLED
    assert early.quantity_remaining == Decimal("1.000")
    assert late.quantity_remaining == Decimal("2.000")
    assert StockDeduction.objects.filter(order=order).count() == 0


@pytest.mark.django_db
def test_sc_10_cancel_in_preparing_is_refused():
    customer = create_user(email="sc10_c@example.com", role=User.Role.CUSTOMER)
    chef = create_user(email="sc10_k@example.com", role=User.Role.KITCHEN_STAFF)
    dish = create_menu_item(name="Dal Fry")
    order = place_order(
        customer, "PICKUP", [{"menu_item_id": dish.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )
    transition_order_status(chef, order.id, Order.Status.PREPARING, clock=OPEN_CLOCK)

    response = _auth_client(customer).post(f"/api/orders/{order.id}/cancel")

    assert response.status_code == 409
    assert response.data["error"] == "INVALID_STATE_TRANSITION"


@pytest.mark.django_db
def test_sc_21_combo_deducts_ingredients_of_both_dishes():
    customer = create_user(email="sc21@example.com", role=User.Role.CUSTOMER)
    rice = create_ingredient(name="Rice", reorder_level=Decimal("0.000"))
    dal = create_ingredient(name="Dal", reorder_level=Decimal("0.000"))
    create_batch(rice, quantity=Decimal("5.000"), expiry_date=date(2026, 6, 20))
    create_batch(dal, quantity=Decimal("5.000"), expiry_date=date(2026, 6, 20))
    rice_dish = create_menu_item(name="Jeera Rice")
    dal_dish = create_menu_item(name="Dal Tadka")
    create_recipe(rice_dish, rice, Decimal("0.500"))
    create_recipe(dal_dish, dal, Decimal("0.300"))
    combo = create_menu_item(name="Dal Rice Combo", price=Decimal("300.00"), is_combo=True)
    ComboItem.objects.create(combo=combo, menu_item=rice_dish, quantity=1)
    ComboItem.objects.create(combo=combo, menu_item=dal_dish, quantity=2)

    place_order(
        customer, "PICKUP", [{"menu_item_id": combo.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )

    assert get_ingredient_total_stock(rice, today=date(2026, 6, 1)) == Decimal("4.500")
    assert get_ingredient_total_stock(dal, today=date(2026, 6, 1)) == Decimal("4.400")


@pytest.mark.django_db
def test_sc_22_low_stock_alert_raised_once_per_crossing():
    customer = create_user(email="sc22@example.com", role=User.Role.CUSTOMER)
    cheese = create_ingredient(name="Cheese", reorder_level=Decimal("2.000"))
    create_batch(cheese, quantity=Decimal("3.000"), expiry_date=date(2026, 6, 20))
    pizza = create_menu_item(name="Pizza")
    create_recipe(pizza, cheese, Decimal("1.000"))

    # 3 -> 2 crosses reorder level (alert raised)
    place_order(
        customer, "PICKUP", [{"menu_item_id": pizza.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )
    # 2 -> 1 stays at/below reorder level (no new alert)
    place_order(
        customer, "PICKUP", [{"menu_item_id": pizza.id, "quantity": 1}], "COD", clock=OPEN_CLOCK
    )

    console_alerts = Notification.objects.filter(
        event_type=LOW_STOCK, channel="CONSOLE", message__contains="Cheese"
    )
    assert console_alerts.count() == 1


@pytest.mark.django_db
def test_menu_item_is_not_orderable_when_stock_is_insufficient():
    flour = create_ingredient(name="Flour", reorder_level=Decimal("0.000"))
    create_batch(flour, quantity=Decimal("0.100"), expiry_date=date(2026, 6, 20))
    naan = create_menu_item(name="Naan", is_available=True)
    create_recipe(naan, flour, Decimal("0.200"))

    assert is_menu_item_orderable(naan, today=date(2026, 6, 1)) is False
