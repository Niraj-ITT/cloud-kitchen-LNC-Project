import logging
from abc import ABC, abstractmethod
from urllib.parse import quote

from apps.notifications import repositories
from apps.notifications.domain.events import DomainEvent
from apps.notifications.domain.publisher import EventPublisher
from apps.notifications.models import Notification

logger = logging.getLogger(__name__)

event_publisher = EventPublisher()


def build_whatsapp_link(message: str) -> str:
    return f"https://wa.me/?text={quote(message, safe='')}"


class NotificationService(ABC):
    @abstractmethod
    def send(self, event: DomainEvent):
        """Deliver a domain event notification over this channel."""


class ConsoleNotificationService(NotificationService):
    def send(self, event: DomainEvent):
        channel_key = _channel_dedupe_key(event.dedupe_key, Notification.Channel.CONSOLE)
        if channel_key and repositories.notification_exists_with_key(channel_key):
            return None
        logger.info("Notification [%s] to %s", event.event_type, event.recipient)
        return repositories.create_notification(
            event_type=event.event_type,
            recipient=event.recipient,
            message=event.message,
            channel=Notification.Channel.CONSOLE,
            dedupe_key=channel_key,
        )


class WhatsAppLinkNotificationService(NotificationService):
    def send(self, event: DomainEvent):
        channel_key = _channel_dedupe_key(event.dedupe_key, Notification.Channel.WHATSAPP)
        if channel_key and repositories.notification_exists_with_key(channel_key):
            return None
        return repositories.create_notification(
            event_type=event.event_type,
            recipient=event.recipient,
            message=event.message,
            channel=Notification.Channel.WHATSAPP,
            link=build_whatsapp_link(event.message),
            dedupe_key=channel_key,
        )


def _channel_dedupe_key(base_key: str | None, channel: str) -> str | None:
    if base_key is None:
        return None
    return f"{base_key}:{channel}"


def list_notifications():
    return repositories.list_notifications()
