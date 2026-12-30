from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerOrOwner, IsOwner
from apps.menu import services
from apps.menu.serializers import (
    ComboItemInputSerializer,
    ComboItemSerializer,
    MenuCategorySerializer,
    MenuItemSerializer,
)


class MenuCategoryListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(MenuCategorySerializer(services.list_categories(), many=True).data)


class MenuItemListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsOwner()]
        return [AllowAny()]

    def get(self, request):
        return Response(MenuItemSerializer(services.list_menu_items(), many=True).data)

    def post(self, request):
        serializer = MenuItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = services.create_menu_item(serializer.validated_data)
        return Response(MenuItemSerializer(item).data, status=status.HTTP_201_CREATED)


class MenuItemDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "PATCH":
            return [IsManagerOrOwner()]
        return [AllowAny()]

    def get(self, request, item_id: int):
        return Response(MenuItemSerializer(services.get_menu_item(item_id)).data)

    def patch(self, request, item_id: int):
        serializer = MenuItemSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        item = services.update_menu_item(request.user, item_id, serializer.validated_data)
        return Response(MenuItemSerializer(item).data)


class ComboItemListCreateView(APIView):
    permission_classes = [IsOwner]

    def get(self, request, combo_id: int):
        return Response(ComboItemSerializer(services.list_combo_items(combo_id), many=True).data)

    def post(self, request, combo_id: int):
        serializer = ComboItemInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = services.set_combo_item(
            combo_id=combo_id,
            component_id=serializer.validated_data["menu_item"],
            quantity=serializer.validated_data["quantity"],
        )
        return Response(ComboItemSerializer(entry).data, status=status.HTTP_201_CREATED)
