from apps.audit.services import record_audit
from apps.kitchen_settings import repositories


def get_settings():
    return repositories.get_or_create_settings()


def update_settings(actor, changes: dict):
    settings = repositories.get_or_create_settings()
    old_values = {field: str(getattr(settings, field)) for field in changes}
    updated = repositories.save_settings(settings, changes)
    new_values = {field: str(getattr(updated, field)) for field in changes}
    record_audit(
        user=actor,
        action="SETTINGS_UPDATED",
        entity="kitchen_settings:1",
        old_value=old_values,
        new_value=new_values,
    )
    return updated
