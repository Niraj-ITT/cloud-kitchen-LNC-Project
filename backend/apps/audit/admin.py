from django.contrib import admin

from apps.audit.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("id", "action", "entity", "user", "timestamp")
    list_filter = ("action",)
    search_fields = ("action", "entity")
    readonly_fields = ("user", "action", "entity", "old_value", "new_value", "timestamp")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
