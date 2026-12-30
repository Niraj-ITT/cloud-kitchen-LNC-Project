from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerOrOwner, IsOwner
from apps.inventory import services
from apps.inventory.serializers import (
    IngredientBatchSerializer,
    IngredientSerializer,
    RecipeInputSerializer,
    RecipeSerializer,
    WastageInputSerializer,
    WastageLogSerializer,
)
from apps.menu.services import get_menu_item


class IngredientListCreateView(APIView):
    permission_classes = [IsManagerOrOwner]

    def get(self, request):
        return Response(services.list_ingredients_with_totals())

    def post(self, request):
        serializer = IngredientSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ingredient = services.create_ingredient(serializer.validated_data)
        return Response(IngredientSerializer(ingredient).data, status=status.HTTP_201_CREATED)


class BatchListCreateView(APIView):
    permission_classes = [IsManagerOrOwner]

    def get(self, request):
        return Response(IngredientBatchSerializer(services.list_batches(), many=True).data)

    def post(self, request):
        serializer = IngredientBatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        batch = services.create_batch(serializer.validated_data)
        return Response(IngredientBatchSerializer(batch).data, status=status.HTTP_201_CREATED)


class RecipeListCreateView(APIView):
    permission_classes = [IsOwner]

    def get(self, request, item_id: int):
        item = get_menu_item(item_id)
        return Response(RecipeSerializer(services.list_recipes_for_item(item), many=True).data)

    def post(self, request, item_id: int):
        item = get_menu_item(item_id)
        serializer = RecipeInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        recipe = services.set_recipe(item, **serializer.validated_data)
        return Response(RecipeSerializer(recipe).data, status=status.HTTP_201_CREATED)


class WastageCreateView(APIView):
    permission_classes = [IsManagerOrOwner]

    def post(self, request):
        serializer = WastageInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        log = services.log_wastage(
            actor=request.user,
            batch_id=serializer.validated_data["batch_id"],
            quantity=serializer.validated_data["quantity"],
            reason=serializer.validated_data["reason"],
        )
        return Response(WastageLogSerializer(log).data, status=status.HTTP_201_CREATED)
