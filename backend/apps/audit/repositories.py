from apps.audit.models import AuditLog


def create_audit_log(user, action: str, entity: str, old_value, new_value) -> AuditLog:
    return AuditLog.objects.create(
        user=user,
        action=action,
        entity=entity,
        old_value=old_value,
        new_value=new_value,
    )


def list_audit_logs():
    return AuditLog.objects.select_related("user").all()
