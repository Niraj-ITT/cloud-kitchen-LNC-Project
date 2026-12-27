from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsOwner
from apps.kitchen_settings import services
from apps.kitchen_settings.serializers import KitchenSettingsSerializer


class KitchenSettingsView(APIView):
    permission_classes = [IsOwner]

    def get(self, request):
        settings = services.get_settings()
        return Response(KitchenSettingsSerializer(settings).data)

    def patch(self, request):
        serializer = KitchenSettingsSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = services.update_settings(request.user, serializer.validated_data)
        return Response(KitchenSettingsSerializer(updated).data)
