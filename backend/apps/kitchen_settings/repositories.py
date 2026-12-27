from apps.kitchen_settings.models import KitchenSettings


def get_or_create_settings() -> KitchenSettings:
    settings, _ = KitchenSettings.objects.get_or_create(pk=1)
    return settings


def save_settings(settings: KitchenSettings, changes: dict) -> KitchenSettings:
    for field, value in changes.items():
        setattr(settings, field, value)
    settings.save()
    return settings
