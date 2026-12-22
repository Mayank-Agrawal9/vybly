from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.saved_items.models import SavedItem
from apps.saved_items.serializers import SavedItemCreateSerializer, SavedItemSerializer
from apps.saved_items.services import save_item_by_id


class SavedItemListCreateAPIView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = SavedItemSerializer
    filterset_fields = ["item_type"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return SavedItem.objects.none()
        return SavedItem.objects.select_related(
            "place",
            "place__category",
            "place__city",
            "business",
            "business__category",
            "business__city",
            "creator",
            "creator__city",
            "creator__user__personal_profile",
            "post",
            "post__city",
            "post__author__personal_profile",
            "event",
            "event__category",
            "event__city",
            "plan",
            "plan__city",
            "plan__host__personal_profile",
        ).filter(user=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = SavedItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        saved = save_item_by_id(
            request.user,
            item_type=serializer.validated_data["item_type"],
            item_id=serializer.validated_data["item_id"],
        )
        return success_response(
            data=SavedItemSerializer(saved, context={"request": request}).data,
            message="Item saved successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class SavedItemDeleteAPIView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    def destroy(self, request, *args, **kwargs):
        item = get_object_or_404(SavedItem, id=kwargs["id"], user=request.user)
        item.delete()
        return success_response(data={}, message="Saved item removed successfully.")
