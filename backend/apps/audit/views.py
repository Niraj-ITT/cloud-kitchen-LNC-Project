from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsOwner
from apps.audit import services
from apps.audit.serializers import AuditLogSerializer


class AuditLogListView(APIView):
    permission_classes = [IsOwner]

    def get(self, request):
        logs = services.list_audit_logs()
        return Response(AuditLogSerializer(logs, many=True).data)
