import logging
from urllib.parse import quote

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.builders import DEFAULT_TEST_PASSWORD, create_user
from apps.notifications.domain.events import LOW_STOCK, ORDER_STATUS_CHANGED, DomainEvent
from apps.notifications.domain.publisher import EventPublisher
from apps.notifications.models import Notification
from apps.notifications.services import (
    WhatsAppLinkNotificationService,
    build_whatsapp_link,
    event_publisher,
)


def _auth_client(user):
    client = APIClient()
    response = client.post(
        "/api/auth/login",
        {"email": user.email, "password": DEFAULT_TEST_PASSWORD},
        format="json",
    )
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['token']}")
    return client


def test_whatsapp_link_is_url_encoded():
    message = "Order #12 is CONFIRMED & ready soon!"

    link = build_whatsapp_link(message)

    assert link == f"https://wa.me/?text={quote(message, safe='')}"


def test_event_publisher_calls_every_subscriber():
    publisher = EventPublisher()
    received = []
    publisher.subscribe(LOW_STOCK, lambda event: received.append(("first", event.event_type)))
    publisher.subscribe(LOW_STOCK, lambda event: received.append(("second", event.event_type)))

    publisher.publish(DomainEvent(event_type=LOW_STOCK, recipient="role:MANAGER", message="Low"))

    assert received == [("first", LOW_STOCK), ("second", LOW_STOCK)]


def test_event_publisher_logs_error_and_continues_calling_other_handlers(caplog):
    publisher = EventPublisher()
    called = []

    def failing_handler(event):
        raise RuntimeError("channel down")

    publisher.subscribe(LOW_STOCK, failing_handler)
    publisher.subscribe(LOW_STOCK, lambda event: called.append(event.message))

    with caplog.at_level(logging.ERROR):
        publisher.publish(DomainEvent(event_type=LOW_STOCK, recipient="role:MANAGER", message="OK"))

    assert called == ["OK"]
    assert "channel down" in caplog.text


@pytest.mark.django_db
def test_publishing_event_creates_rows_for_both_channels():
    event = DomainEvent(
        event_type=ORDER_STATUS_CHANGED,
        recipient="customer:1",
        message="Order 1 moved to CONFIRMED",
        dedupe_key="test-order-1-confirmed",
    )

    event_publisher.publish(event)

    channels = set(
        Notification.objects.filter(event_type=ORDER_STATUS_CHANGED).values_list(
            "channel", flat=True
        )
    )
    assert channels == {"CONSOLE", "WHATSAPP"}


@pytest.mark.django_db
def test_whatsapp_notification_service_stores_encoded_link():
    service = WhatsAppLinkNotificationService()
    event = DomainEvent(
        event_type=LOW_STOCK,
        recipient="role:MANAGER",
        message="Paneer low: 1.0 kg left",
    )

    notification = service.send(event)

    assert notification.channel == "WHATSAPP"
    assert notification.link.startswith("https://wa.me/?text=")
    assert "Paneer%20low" in notification.link


@pytest.mark.django_db
def test_manager_and_owner_can_list_notifications():
    manager = create_user(email="notif_mgr@example.com", role=User.Role.MANAGER)
    owner = create_user(email="notif_owner@example.com", role=User.Role.OWNER)
    event_publisher.publish(
        DomainEvent(event_type=LOW_STOCK, recipient="role:MANAGER", message="Stock low")
    )

    assert _auth_client(manager).get("/api/notifications").status_code == 200
    assert _auth_client(owner).get("/api/notifications").status_code == 200


@pytest.mark.django_db
def test_customer_cannot_list_notifications():
    customer = create_user(email="notif_cust@example.com", role=User.Role.CUSTOMER)

    response = _auth_client(customer).get("/api/notifications")

    assert response.status_code == 403
