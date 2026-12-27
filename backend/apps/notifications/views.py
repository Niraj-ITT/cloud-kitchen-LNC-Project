from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerOrOwner
from apps.notifications import services
from apps.notifications.serializers import NotificationSerializer


class NotificationListView(APIView):
    permission_classes = [IsManagerOrOwner]

    def get(self, request):
        notifications = services.list_notifications()
        return Response(NotificationSerializer(notifications, many=True).data)
