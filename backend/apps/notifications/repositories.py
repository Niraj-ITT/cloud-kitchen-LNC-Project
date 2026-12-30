from apps.notifications.models import Notification


def create_notification(
    event_type: str,
    recipient: str,
    message: str,
    channel: str,
    link: str = "",
    dedupe_key: str | None = None,
) -> Notification:
    return Notification.objects.create(
        event_type=event_type,
        recipient=recipient,
        message=message,
        channel=channel,
        link=link,
        dedupe_key=dedupe_key,
    )


def notification_exists_with_key(dedupe_key: str) -> bool:
    return Notification.objects.filter(dedupe_key=dedupe_key).exists()


def list_notifications():
    return Notification.objects.all()
