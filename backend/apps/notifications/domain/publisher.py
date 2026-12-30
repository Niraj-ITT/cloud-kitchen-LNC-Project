import logging
from collections import defaultdict

from apps.notifications.domain.events import DomainEvent

logger = logging.getLogger(__name__)


class EventPublisher:
    def __init__(self):
        self._subscribers: dict[str, list] = defaultdict(list)

    def subscribe(self, event_type: str, handler) -> None:
        self._subscribers[event_type].append(handler)

    def publish(self, event: DomainEvent) -> None:
        for handler in self._subscribers.get(event.event_type, ()):
            self._invoke_handler(handler, event)

    def _invoke_handler(self, handler, event: DomainEvent) -> None:
        try:
            handler(event)
        except Exception:
            logger.exception("Notification handler failed for event %s", event.event_type)
