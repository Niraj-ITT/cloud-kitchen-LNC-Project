from apps.audit import repositories
from apps.common.errors import KitchenError


class AuditImmutableError(KitchenError):
    code = "AUDIT_IMMUTABLE"
    http_status = 403


def record_audit(user, action: str, entity: str, old_value=None, new_value=None):
    return repositories.create_audit_log(user, action, entity, old_value, new_value)


def list_audit_logs():
    return repositories.list_audit_logs()


def update_audit_log(audit_id: int, **changes):
    raise AuditImmutableError(f"Audit log {audit_id} is append-only and cannot be updated.")


def delete_audit_log(audit_id: int):
    raise AuditImmutableError(f"Audit log {audit_id} is append-only and cannot be deleted.")
