from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.notifications"

    def ready(self):
        from apps.notifications.domain.events import ALL_EVENT_TYPES
        from apps.notifications.services import (
            ConsoleNotificationService,
            WhatsAppLinkNotificationService,
            event_publisher,
        )

        console_service = ConsoleNotificationService()
        whatsapp_service = WhatsAppLinkNotificationService()
        for event_type in ALL_EVENT_TYPES:
            event_publisher.subscribe(event_type, console_service.send)
            event_publisher.subscribe(event_type, whatsapp_service.send)
